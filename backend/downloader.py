import os
import re
import time
import shutil
import threading
import subprocess
from typing import Dict, Any, List, Optional
import yt_dlp

class DownloadJob:
    def __init__(self, job_id: str, opts: Dict[str, Any]):
        self.id = job_id
        self.url = opts.get('url', '')
        self.video_id = opts.get('videoId', '')
        self.title = opts.get('title', 'Video')
        self.channel = opts.get('channel', 'YouTube')
        self.thumb = opts.get('thumb', '')
        self.duration = opts.get('duration', 0)
        
        self.mode = opts.get('mode', 'av') # 'av', 'v', 'a'
        self.q = opts.get('q', {})         # quality dict (id, label, mbps, etc.)
        self.a = opts.get('a', {})         # audio dict (id, ext, kbps, etc.)
        self.container = opts.get('container', 'mp4') # 'mp4', 'mkv', 'webm'
        self.subs = opts.get('subs', 'none') # 'none', 'ar-e', 'ar-s', 'en-s'
        self.thumb_on = opts.get('thumb', True)
        self.meta_on = opts.get('meta', True)
        self.trim = opts.get('trim', False)
        self.from_s = opts.get('from', 0)
        self.to_s = opts.get('to', 0)
        self.filename = opts.get('filename', '')
        self.output_dir = opts.get('output_dir', os.path.join(os.path.expanduser('~'), 'Downloads', 'Majra'))

        self.status = 'queued' # 'queued', 'meta', 'downloading', 'merging', 'done', 'cancelled', 'error'
        self.error_msg = ''
        self.downloaded_bytes = 0
        self.total_bytes = opts.get('total_bytes', 0)
        self.speed = 0.0 # bytes/sec
        self.eta = 0     # seconds
        self.percent = 0.0
        self.stage_text = 'في الانتظار'
        self.final_filepath = ''
        self.speed_hist: List[float] = [] # in MB/s for sparkline

        self.created_at = time.time()
        self.cancel_event = threading.Event()

    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'videoId': self.video_id,
            'url': self.url,
            'title': self.title,
            'channel': self.channel,
            'thumb': self.thumb,
            'duration': self.duration,
            'mode': self.mode,
            'q': self.q,
            'a': self.a,
            'container': self.container,
            'subs': self.subs,
            'thumbOn': self.thumb_on,
            'metaOn': self.meta_on,
            'trim': self.trim,
            'from': self.from_s,
            'to': self.to_s,
            'filename': self.filename,
            'status': self.status,
            'error': self.error_msg,
            'downloaded': self.downloaded_bytes,
            'total': self.total_bytes,
            'speed': self.speed,
            'speedMB': round(self.speed / (1024 * 1024), 2),
            'eta': self.eta,
            'percent': round(self.percent, 1),
            'stage': self.stage_text,
            'finalPath': self.final_filepath,
            'speedHist': self.speed_hist[-30:] if self.speed_hist else [],
            'ts': int(self.created_at * 1000)
        }

class SilentLogger:
    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass

class MajraEngine:
    def __init__(self):
        self.jobs: Dict[str, DownloadJob] = {}
        self.job_queue: List[str] = []
        self.history: List[Dict[str, Any]] = []
        self.max_concurrent = 3
        self.speed_limit_mb = 0 # 0 = unlimited
        self.default_output_dir = os.path.join(os.path.expanduser('~'), 'Downloads', 'Majra')
        os.makedirs(self.default_output_dir, exist_ok=True)

        self._lock = threading.Lock()
        self._worker_thread = threading.Thread(target=self._queue_loop, daemon=True)
        self._worker_thread.start()

    @staticmethod
    def _base_ydl_opts() -> Dict[str, Any]:
        opts: Dict[str, Any] = {
            'quiet': True,
            'no_warnings': True,
            'logger': SilentLogger(),
            'encoding': 'utf-8',
        }
        # Locate node.exe explicitly to solve YouTube bot check challenges
        node_candidates = [
            shutil.which('node'),
            shutil.which('node.exe'),
            "C:/Program Files/nodejs/node.exe",
            "C:/Program Files (x86)/nodejs/node.exe",
            os.path.expandvars("%APPDATA%/npm/node.exe"),
        ]
        for p in node_candidates:
            if p and os.path.exists(p):
                opts['js_runtimes'] = {'node': {'path': p}}
                break

        # Check for cookies.txt in project root or current working dir
        candidates_cookies = [
            'cookies.txt',
            os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cookies.txt')
        ]
        for cpath in candidates_cookies:
            if os.path.exists(cpath):
                opts['cookiefile'] = cpath
                break

        return opts

    def analyze_url(self, url: str) -> Dict[str, Any]:
        """
        Extracts video metadata and real available qualities from YouTube.
        """
        ydl_opts = self._base_ydl_opts()
        ydl_opts.update({
            'skip_download': True,
        })

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if not info:
                raise ValueError("لم نتمكن من جلب معلومات هذا الرابط")

            # Check if playlist
            if 'entries' in info and info.get('_type') == 'playlist':
                first_entry = next((e for e in info['entries'] if e), None)
                if first_entry:
                    info = ydl.extract_info(first_entry.get('url') or f"https://www.youtube.com/watch?v={first_entry.get('id')}", download=False)

            video_id = info.get('id', '')
            title = info.get('title', 'Unknown Title')
            channel = info.get('uploader') or info.get('channel', 'YouTube Channel')
            duration = int(info.get('duration') or 0)
            views = int(info.get('view_count') or 0)
            
            # Age/Date calculation
            upload_date = info.get('upload_date') # YYYYMMDD
            age_str = "حديثًا"
            if upload_date and len(upload_date) == 8:
                try:
                    import datetime
                    dt = datetime.datetime.strptime(upload_date, "%Y%m%d")
                    days = (datetime.datetime.now() - dt).days
                    if days < 7:
                        age_str = "هذا الأسبوع"
                    elif days < 30:
                        age_str = f"قبل {days // 7} أسابيع"
                    elif days < 365:
                        age_str = f"قبل {days // 30} أشهر"
                    else:
                        age_str = f"قبل {days // 365} سنوات"
                except Exception:
                    pass

            # Best thumbnail
            thumbs = info.get('thumbnails', [])
            thumb_url = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
            if thumbs:
                sorted_thumbs = sorted(thumbs, key=lambda t: t.get('width', 0) or 0, reverse=True)
                thumb_url = sorted_thumbs[0].get('url', thumb_url)

            # Analyze video qualities
            raw_formats = info.get('formats', [])
            valid_by_h: Dict[int, List[Dict[str, Any]]] = {}
            for f in raw_formats:
                h = f.get('height')
                if not h or h < 144 or f.get('vcodec') == 'none':
                    continue
                if h not in valid_by_h:
                    valid_by_h[h] = []
                valid_by_h[h].append(f)

            available_video_q = []
            for h in sorted(valid_by_h.keys(), reverse=True):
                formats = valid_by_h[h]
                best_f = sorted(formats, key=lambda x: (x.get('fps') or 0, x.get('tbr') or 0), reverse=True)[0]
                fps = int(round(best_f.get('fps') or 30))
                codec_raw = best_f.get('vcodec', '')
                codec = 'AV1' if 'av01' in codec_raw else ('VP9' if 'vp9' in codec_raw else 'H.264')
                
                # Name mapping
                if h >= 4320:
                    name = '8K فائقة الوضوح'
                    qid = '4320p'
                elif h >= 2160:
                    name = '4K فائقة الوضوح'
                    qid = '2160p'
                elif h >= 1440:
                    name = 'QHD'
                    qid = '1440p'
                elif h >= 1080:
                    name = 'Full HD'
                    qid = f'1080p{fps}' if fps > 30 else '1080p'
                elif h >= 720:
                    name = 'HD'
                    qid = f'720p{fps}' if fps > 30 else '720p'
                elif h >= 480:
                    name = 'SD'
                    qid = '480p'
                else:
                    name = 'SD'
                    qid = f'{h}p'

                # Calculate bitrate/size
                v_size = best_f.get('filesize') or best_f.get('filesize_approx')
                mbps = 0.0
                if duration and duration > 0:
                    if v_size:
                        mbps = round((v_size * 8) / (duration * 1e6), 2)
                    elif best_f.get('tbr'):
                        mbps = round(best_f.get('tbr') / 1000.0, 2)
                
                if mbps <= 0:
                    mbps = 20.0 if h >= 2160 else (8.0 if h >= 1080 else (2.5 if h >= 720 else 1.0))

                available_video_q.append({
                    'id': qid,
                    'res': h,
                    'label': f'{h}p',
                    'name': name,
                    'fps': fps,
                    'codec': codec,
                    'mbps': mbps,
                    'hdr': ('hdr' in str(best_f.get('format_note', '')).lower()),
                    'best': (h >= 2160),
                    'compat': (h == 1080 and fps <= 30) or (h == 720 and fps <= 30)
                })

            if not available_video_q:
                available_video_q.append({
                    'id': '1080p',
                    'res': 1080,
                    'label': '1080p',
                    'name': 'Full HD',
                    'fps': 30,
                    'codec': 'H.264',
                    'mbps': 4.0,
                    'compat': True
                })

            return {
                'id': video_id,
                'url': f"https://www.youtube.com/watch?v={video_id}",
                'kind': 'video',
                'title': title,
                'channel': channel,
                'duration': duration,
                'views': views,
                'age': age_str,
                'thumb': thumb_url,
                'real': True,
                'video_qualities': available_video_q
            }

    def add_job(self, opts: Dict[str, Any]) -> DownloadJob:
        with self._lock:
            import uuid
            job_id = f"j-{int(time.time())}-{uuid.uuid4().hex[:6]}"
            
            # Ensure output dir exists
            output_dir = opts.get('output_dir') or self.default_output_dir
            opts['output_dir'] = output_dir
            os.makedirs(output_dir, exist_ok=True)

            job = DownloadJob(job_id, opts)
            self.jobs[job_id] = job
            self.job_queue.append(job_id)
            return job

    def cancel_job(self, job_id: str):
        with self._lock:
            if job_id in self.jobs:
                job = self.jobs[job_id]
                job.cancel_event.set()
                job.status = 'cancelled'
                job.stage_text = 'أُلغي التحميل'
                if job_id in self.job_queue:
                    self.job_queue.remove(job_id)
                self.history.insert(0, job.to_dict())

    def _queue_loop(self):
        while True:
            time.sleep(0.4)
            with self._lock:
                active_count = sum(1 for j in self.jobs.values() if j.status in ('meta', 'downloading', 'merging'))
                if active_count < self.max_concurrent and self.job_queue:
                    next_id = self.job_queue.pop(0)
                    job = self.jobs.get(next_id)
                    if job and job.status == 'queued':
                        job.status = 'meta'
                        job.stage_text = 'جلب معلومات الفيديو…'
                        t = threading.Thread(target=self._execute_job, args=(job,), daemon=True)
                        t.start()

    def _execute_job(self, job: DownloadJob):
        try:
            job.status = 'downloading'
            job.stage_text = 'بدء التحميل…'

            # Progress hook
            def ydl_hook(d: Dict[str, Any]):
                if job.cancel_event.is_set():
                    raise Exception("تم إلغاء التحميل من قبل المستخدم")

                status = d.get('status')
                if status == 'downloading':
                    downloaded = d.get('downloaded_bytes') or 0
                    total = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
                    job.downloaded_bytes = downloaded
                    if total > 0:
                        job.total_bytes = total
                        job.percent = min(99.0, (downloaded / total) * 100.0)

                    speed = d.get('speed') or 0.0
                    job.speed = speed
                    mb_speed = speed / (1024 * 1024)
                    job.speed_hist.append(round(mb_speed, 2))
                    if len(job.speed_hist) > 40:
                        job.speed_hist.pop(0)

                    job.eta = int(d.get('eta') or 0)
                    job.stage_text = f"جاري التحميل · {job.percent:.1f}%"
                elif status == 'finished':
                    job.status = 'merging'
                    job.stage_text = 'دمج المسارات ومعالجة الوسائط (FFmpeg)…'
                    job.percent = 100.0

            ydl_opts = self._base_ydl_opts()
            
            # Filename template
            clean_name = re.sub(r'[\\/:*?"<>|]', '-', job.filename)
            if not clean_name:
                clean_name = '%(title).150B.%(ext)s'
            else:
                base_name, _ = os.path.splitext(clean_name)
                clean_name = f"{base_name}.%(ext)s"

            outtmpl = os.path.join(job.output_dir, clean_name)
            ydl_opts.update({
                'outtmpl': outtmpl,
                'windowsfilenames': True,
                'restrictfilenames': False,
                'progress_hooks': [ydl_hook],
                'continuedl': True,
            })

            # Speed limit
            if self.speed_limit_mb > 0:
                ydl_opts['ratelimit'] = int(self.speed_limit_mb * 1024 * 1024 / max(1, self.max_concurrent))

            # Mode & Format Setup
            if job.mode == 'a':
                # Audio extraction
                codec = job.a.get('ext', 'mp3')
                if codec not in ['mp3', 'm4a', 'opus', 'flac', 'wav']:
                    codec = 'mp3'
                
                ydl_opts['format'] = 'bestaudio/best'
                postprocessors = [
                    {
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': codec,
                        'preferredquality': str(job.a.get('kbps', 320)),
                    }
                ]
                if job.meta_on:
                    postprocessors.append({'key': 'FFmpegMetadata', 'add_metadata': True})
                if job.thumb_on and codec in ['mp3', 'm4a', 'flac']:
                    postprocessors.append({'key': 'EmbedThumbnail'})
                    ydl_opts['writethumbnail'] = True

                ydl_opts['postprocessors'] = postprocessors

            else:
                # Video (av or v)
                res = job.q.get('res') or 1080
                target_container = job.container if job.container in ['mp4', 'mkv', 'webm'] else 'mp4'

                if job.mode == 'v':
                    ydl_opts['format'] = f"bestvideo[height<={res}]/best[height<={res}]"
                else:
                    ydl_opts['format'] = f"bestvideo[height<={res}]+bestaudio/best[height<={res}]/best"
                
                ydl_opts['merge_output_format'] = target_container

                postprocessors = []
                if job.meta_on:
                    postprocessors.append({'key': 'FFmpegMetadata', 'add_metadata': True})
                if job.thumb_on and target_container in ['mp4', 'mkv']:
                    postprocessors.append({'key': 'EmbedThumbnail'})
                    ydl_opts['writethumbnail'] = True

                # Subtitles
                if job.subs != 'none':
                    lang = 'ar' if 'ar' in job.subs else 'en'
                    ydl_opts['writesubtitles'] = True
                    ydl_opts['subtitleslangs'] = [lang]
                    if job.subs == 'ar-e':
                        postprocessors.append({'key': 'FFmpegEmbedSubtitle'})

                ydl_opts['postprocessors'] = postprocessors

            # Execute yt-dlp
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(job.url, download=True)
                final_path = ""
                if info and 'requested_downloads' in info and info['requested_downloads']:
                    final_path = info['requested_downloads'][0].get('filepath') or ""
                if not final_path or not os.path.exists(final_path):
                    prep = ydl.prepare_filename(info)
                    base, _ = os.path.splitext(prep)
                    ext = job.a.get('ext', 'mp3') if job.mode == 'a' else job.container
                    cand = f"{base}.{ext}"
                    if os.path.exists(cand):
                        final_path = cand
                    elif os.path.exists(prep):
                        final_path = prep

                # Check if trimming was requested
                if job.trim and final_path and os.path.exists(final_path):
                    job.stage_text = 'قص المقطع المحدد (FFmpeg)…'
                    final_path = self._apply_trim(final_path, job.from_s, job.to_s)

                job.final_filepath = final_path
                job.status = 'done'
                job.stage_text = 'اكتمل التحميل'
                job.percent = 100.0
                job.speed = 0
                if final_path and os.path.exists(final_path):
                    job.total_bytes = os.path.getsize(final_path)
                    job.downloaded_bytes = job.total_bytes

                # Add to history
                with self._lock:
                    self.history.insert(0, job.to_dict())

        except Exception as e:
            if not job.cancel_event.is_set():
                job.status = 'error'
                job.error_msg = str(e)
                job.stage_text = f"خطأ: {str(e)[:50]}"
                with self._lock:
                    self.history.insert(0, job.to_dict())

    def _apply_trim(self, filepath: str, from_s: int, to_s: int) -> str:
        """Trims the media file using FFmpeg fast stream copy"""
        try:
            dur = to_s - from_s
            if dur <= 0:
                return filepath
            base, ext = os.path.splitext(filepath)
            trimmed_path = f"{base}_trimmed{ext}"
            cmd = [
                'ffmpeg', '-y',
                '-ss', str(from_s),
                '-i', filepath,
                '-t', str(dur),
                '-c', 'copy',
                trimmed_path
            ]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            if os.path.exists(trimmed_path):
                try:
                    os.remove(filepath)
                    os.rename(trimmed_path, filepath)
                    return filepath
                except Exception:
                    return trimmed_path
        except Exception:
            pass
        return filepath
