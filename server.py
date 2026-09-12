
import os
import sys
import json
import urllib.request
import urllib.error
import ctypes
import threading
import subprocess
import time

def get_visible_windows():
    user32 = ctypes.windll.user32
    windows = set()
    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def enum_cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            windows.add(hwnd)
        return True
    user32.EnumWindows(enum_cb, 0)
    return windows

def force_foreground(hwnd):
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    SW_RESTORE = 9
    user32.ShowWindow(hwnd, SW_RESTORE)

    current_thread = kernel32.GetCurrentThreadId()
    fg_hwnd = user32.GetForegroundWindow()
    fg_thread = user32.GetWindowThreadProcessId(fg_hwnd, None)

    if fg_thread != current_thread:
        user32.AttachThreadInput(current_thread, fg_thread, True)

    HWND_TOPMOST = -1
    HWND_NOTOPMOST = -2
    SWP_NOSIZE = 0x0001
    SWP_NOMOVE = 0x0002
    SWP_SHOWWINDOW = 0x0040

    user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
    user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
    user32.SetForegroundWindow(hwnd)
    user32.BringWindowToTop(hwnd)

    if fg_thread != current_thread:
        user32.AttachThreadInput(current_thread, fg_thread, False)

def _bring_to_front_worker(target_path):
    target_path = os.path.normpath(target_path)
    before_windows = get_visible_windows()

    if os.path.isfile(target_path):
        subprocess.Popen(f'explorer.exe /select,"{target_path}"')
        folder_name = os.path.basename(os.path.dirname(target_path)).lower()
    else:
        subprocess.Popen(f'explorer.exe "{target_path}"')
        folder_name = os.path.basename(target_path).lower()

    user32 = ctypes.windll.user32
    for _ in range(30):
        time.sleep(0.1)
        now_windows = get_visible_windows()
        diff = now_windows - before_windows
        found = []
        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def enum_cb(hwnd, lparam):
            if user32.IsWindowVisible(hwnd):
                class_buff = ctypes.create_unicode_buffer(256)
                user32.GetClassNameW(hwnd, class_buff, 256)
                if class_buff.value in ('CabinetWClass', 'ExploreWClass'):
                    length = user32.GetWindowTextLengthW(hwnd)
                    buff = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buff, length + 1)
                    title = buff.value.lower()
                    if hwnd in diff or folder_name in title or 'majra' in title:
                        found.append(hwnd)
            return True
        user32.EnumWindows(enum_cb, 0)
        if found:
            for h in found:
                force_foreground(h)
            break

def open_folder_topmost(folder_path):
    threading.Thread(target=_bring_to_front_worker, args=(folder_path,), daemon=True).start()

import os
import sys

os.environ["PYTHONUTF8"] = "1"
os.environ["PYTHONIOENCODING"] = "utf-8"

import subprocess
import webbrowser
import threading
from flask import Flask, render_template, request, jsonify

# Add backend directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from backend.downloader import MajraEngine

if getattr(sys, 'frozen', False):
    _base_app_dir = sys._MEIPASS
else:
    _base_app_dir = os.path.dirname(os.path.abspath(__file__))

template_dir = os.path.join(_base_app_dir, 'templates')
static_dir = os.path.join(_base_app_dir, 'static')
app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)

import time
last_heartbeat = time.time()

@app.route('/api/heartbeat', methods=['POST'])
def heartbeat():
    global last_heartbeat
    last_heartbeat = time.time()
    return jsonify({"status": "ok"})

app.config['JSON_AS_ASCII'] = False
app.json.ensure_ascii = False
engine = MajraEngine()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/analyze', methods=['POST'])
def api_analyze():
    data = request.get_json() or {}
    url = data.get('url', '').strip()
    if not url:
        return jsonify({'error': 'يرجى تقديم رابط صالح'}), 400
    try:
        meta = engine.analyze_url(url)
        return jsonify(meta)
    except Exception as e:
        with open("error.log", "a", encoding="utf-8") as f:
            import traceback
            f.write(traceback.format_exc() + "\n")
        return jsonify({'error': str(e)}), 500

@app.route('/api/download', methods=['POST'])
def api_download():
    data = request.get_json() or {}
    if not data.get('url'):
        return jsonify({'error': 'رابط الفيديو مفقود'}), 400
    try:
        job = engine.add_job(data)
        return jsonify(job.to_dict())
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/progress', methods=['GET'])
def api_progress():
    active_jobs = [j.to_dict() for j in engine.jobs.values() if j.status in ('queued', 'meta', 'downloading', 'merging')]
    
    # Calculate totals
    total_speed = sum(j['speed'] for j in active_jobs if j['status'] == 'downloading')
    active_count = sum(1 for j in active_jobs if j['status'] in ('meta', 'downloading', 'merging'))
    queued_count = sum(1 for j in active_jobs if j['status'] == 'queued')
    done_count = sum(1 for h in engine.history if h.get('status') == 'done')
    session_bytes = sum(h.get('bytes', 0) for h in engine.history if h.get('status') == 'done') + sum(j.get('downloaded', 0) for j in active_jobs)

    return jsonify({
        'jobs': active_jobs,
        'history': engine.history[:50],
        'stats': {
            'active': active_count,
            'queued': queued_count,
            'done': done_count,
            'total_speed': total_speed,
            'total_speed_mb': round(total_speed / (1024 * 1024), 2),
            'session_bytes': session_bytes
        }
    })

@app.route('/api/jobs/<job_id>/cancel', methods=['POST'])
def api_cancel_job(job_id):
    engine.cancel_job(job_id)
    return jsonify({'ok': True})

@app.route('/api/jobs/<job_id>/open-file', methods=['POST'])
def api_open_file(job_id):
    job = engine.jobs.get(job_id)
    target = None
    if job and job.final_filepath and os.path.exists(job.final_filepath):
        target = job.final_filepath
    else:
        for h in engine.history:
            if h.get('id') == job_id or h.get('videoId') == job_id:
                if h.get('finalPath') and os.path.exists(h['finalPath']):
                    target = h['finalPath']
                    break

    if target and os.path.exists(target):
        try:
            os.startfile(os.path.normpath(target))
            return jsonify({'ok': True})
        except Exception:
            subprocess.Popen(['explorer', os.path.normpath(target)])
            return jsonify({'ok': True})

    return jsonify({'error': 'الملف غير موجود'}), 404

@app.route('/api/jobs/<job_id>/open-folder', methods=['POST'])
def api_open_folder(job_id):
    job = engine.jobs.get(job_id)
    target = None
    if job and job.final_filepath and os.path.exists(job.final_filepath):
        target = job.final_filepath
    else:
        for h in engine.history:
            if h.get('id') == job_id or h.get('videoId') == job_id:
                if h.get('finalPath') and os.path.exists(h['finalPath']):
                    target = h['finalPath']
                    break

    if target and os.path.exists(target):
        open_folder_topmost(target)
        return jsonify({'ok': True})

    folder = os.path.normpath(engine.default_output_dir)
    if os.path.exists(folder):
        open_folder_topmost(folder)
        return jsonify({'ok': True})

    return jsonify({'error': 'المجلد غير موجود'}), 404

@app.route('/api/open-downloads', methods=['POST'])
def api_open_downloads():
    try:
        downloads_dir = os.path.normpath(engine.default_output_dir)
        if os.path.exists(downloads_dir):
            open_folder_topmost(downloads_dir)
            return jsonify({'ok': True})
        return jsonify({'error': 'المجلد غير موجود'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/settings', methods=['GET', 'POST'])
def api_settings():
    if request.method == 'POST':
        data = request.get_json() or {}
        if 'path' in data and data['path'].strip():
            new_path = os.path.expanduser(data['path'].strip())
            os.makedirs(new_path, exist_ok=True)
            engine.default_output_dir = new_path
        if 'maxConcurrent' in data:
            engine.max_concurrent = max(1, min(6, int(data['maxConcurrent'])))
        if 'speedLimit' in data:
            engine.speed_limit_mb = max(0, int(data['speedLimit']))
        return jsonify({'ok': True})

    return jsonify({
        'path': engine.default_output_dir,
        'maxConcurrent': engine.max_concurrent,
        'speedLimit': engine.speed_limit_mb
    })

# ==========================================
# GitHub Auto-Updater System
# ==========================================
CURRENT_VERSION = "2.4.0"
DEFAULT_GITHUB_REPO = "b7be/Majra"

def parse_semver(v: str):
    v = str(v).strip().lstrip('v').split('-')[0]
    parts = []
    for p in v.split('.'):
        try:
            parts.append(int(p))
        except ValueError:
            parts.append(0)
    while len(parts) < 3:
        parts.append(0)
    return parts

def is_newer_version(latest: str, current: str) -> bool:
    return parse_semver(latest) > parse_semver(current)

update_progress = {
    'status': 'idle',
    'percent': 0,
    'downloaded': 0,
    'total': 0,
    'error': '',
    'new_version': ''
}

@app.route('/api/update/check', methods=['POST'])
def api_update_check():
    data = request.get_json() or {}
    repo = (data.get('repo') or DEFAULT_GITHUB_REPO).strip()
    repo = repo.replace('https://github.com/', '').replace('http://github.com/', '').strip().strip('/')
    if '/' not in repo:
        return jsonify({'ok': False, 'error': 'صيغة المستودع غير صحيحة. يجب أن تكون username/repo'}), 400
    
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(api_url, headers={
        'User-Agent': f'Majra-App/{CURRENT_VERSION}',
        'Accept': 'application/vnd.github.v3+json'
    })
    
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status == 200:
                rel = json.loads(resp.read().decode('utf-8'))
                tag = (rel.get('tag_name') or '').strip()
                has_update = is_newer_version(tag, CURRENT_VERSION)
                
                download_url = None
                asset_name = None
                asset_size = 0
                for a in rel.get('assets', []):
                    name = a.get('name', '')
                    if name.lower().endswith('.exe'):
                        download_url = a.get('browser_download_url')
                        asset_name = name
                        asset_size = a.get('size', 0)
                        break
                
                return jsonify({
                    'ok': True,
                    'has_update': has_update,
                    'current_version': 'v' + CURRENT_VERSION.lstrip('v'),
                    'latest_version': tag if tag else ('v' + CURRENT_VERSION.lstrip('v')),
                    'title': rel.get('name') or tag,
                    'notes': rel.get('body') or '',
                    'html_url': rel.get('html_url') or f"https://github.com/{repo}/releases",
                    'download_url': download_url,
                    'asset_name': asset_name,
                    'asset_size': asset_size,
                    'repo': repo
                })
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return jsonify({
                'ok': True,
                'has_update': False,
                'current_version': 'v' + CURRENT_VERSION.lstrip('v'),
                'latest_version': 'v' + CURRENT_VERSION.lstrip('v'),
                'repo': repo,
                'message': 'لم يتم العثور على Releases في هذا المستودع بعد. (أنت على أحدث إصدار)'
            })
        elif e.code == 403:
            return jsonify({'ok': False, 'error': 'تجاوزت حد طلبات GitHub المؤقت، يرجى المحاولة لاحقاً.'}), 403
        return jsonify({'ok': False, 'error': f'خطأ من GitHub ({e.code})'}), 500
    except Exception as e:
        return jsonify({'ok': False, 'error': f'تعذر الاتصال بـ GitHub: {str(e)}'}), 500

def _run_download_update(download_url, new_ver):
    global update_progress
    update_progress['status'] = 'downloading'
    update_progress['percent'] = 0
    update_progress['downloaded'] = 0
    update_progress['total'] = 0
    update_progress['error'] = ''
    update_progress['new_version'] = new_ver
    
    try:
        temp_dir = os.environ.get('TEMP', os.path.dirname(os.path.abspath(__file__)))
        new_exe_path = os.path.join(temp_dir, f"Majra_{new_ver}_{int(time.time())}.exe")
        
        req = urllib.request.Request(download_url, headers={'User-Agent': f'Majra-App/{CURRENT_VERSION}'})
        with urllib.request.urlopen(req, timeout=60) as resp, open(new_exe_path, 'wb') as out_f:
            total_len = int(resp.headers.get('content-length', 0))
            update_progress['total'] = total_len
            downloaded = 0
            block_size = 64 * 1024
            while True:
                chunk = resp.read(block_size)
                if not chunk:
                    break
                out_f.write(chunk)
                downloaded += len(chunk)
                update_progress['downloaded'] = downloaded
                if total_len > 0:
                    update_progress['percent'] = round((downloaded / total_len) * 100, 1)
        
        update_progress['status'] = 'ready'
        update_progress['percent'] = 100
        _apply_and_restart(new_exe_path)
    except Exception as e:
        update_progress['status'] = 'error'
        update_progress['error'] = str(e)

def _apply_and_restart(new_exe_path):
    if not getattr(sys, 'frozen', False):
        return

    current_exe = os.path.abspath(sys.executable)
    current_pid = os.getpid()
    temp_dir = os.environ.get('TEMP', os.path.dirname(current_exe))
    bat_file = os.path.join(temp_dir, f"majra_updater_{current_pid}.bat")
    
    bat_content = f"""@echo off
chcp 65001 >nul
timeout /t 2 /nobreak >nul
:waitloop
tasklist /FI "PID eq {current_pid}" 2>NUL | find /I /N "{current_pid}">NUL
if "%ERRORLEVEL%"=="0" (
    timeout /t 1 /nobreak >nul
    goto waitloop
)
timeout /t 1 /nobreak >nul
copy /y "{new_exe_path}" "{current_exe}" >nul
if "%ERRORLEVEL%"=="0" (
    del /f /q "{new_exe_path}" >nul 2>nul
    start "" "{current_exe}"
)
del /f /q "%~f0" >nul 2>nul
"""
    with open(bat_file, 'w', encoding='utf-8') as f:
        f.write(bat_content)
    
    subprocess.Popen(['cmd.exe', '/c', bat_file], creationflags=0x08000000 if os.name == 'nt' else 0)
    
    def _kill():
        time.sleep(1.2)
        os._exit(0)
    threading.Thread(target=_kill, daemon=True).start()

@app.route('/api/update/install', methods=['POST'])
def api_update_install():
    data = request.get_json() or {}
    download_url = data.get('download_url')
    new_version = data.get('version', 'latest')
    if not download_url:
        return jsonify({'ok': False, 'error': 'رابط التحميل غير متوفر'}), 400
    
    t = threading.Thread(target=_run_download_update, args=(download_url, new_version), daemon=True)
    t.start()
    return jsonify({'ok': True})

@app.route('/api/update/status', methods=['GET'])
def api_update_status():
    return jsonify(update_progress)

if __name__ == '__main__':
    print("==================================================")
    print(" مَجْرَى — استوديو تحميل يوتيوب قيد التشغيل الآن")
    print(" http://127.0.0.1:5000")
    print("==================================================")
    app.run(host='127.0.0.1', port=5000, debug=False)
