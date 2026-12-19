import os, sys, tempfile, threading, json, subprocess
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.downloader import MajraEngine
import yt_dlp
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright

with tempfile.TemporaryDirectory() as tmp:
    os.environ['MAJRA_DATA_DIR']=tmp
    import server
    engine=MajraEngine(tmp, start_worker=False)
    server.engine=engine
    source=str(Path(tmp)/'source.mp4')
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=blue:s=160x120:r=25:d=3','-f','lavfi','-i','sine=frequency=440:duration=3','-c:v','libx264','-c:a','aac','-shortest',source],check=True)
    media=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=tmp))
    threading.Thread(target=media.serve_forever,daemon=True).start()
    original=yt_dlp.YoutubeDL.extract_info
    def extract(self,url,*args,**kwargs):
        if url=='https://youtu.be/localtest':url=f'http://127.0.0.1:{media.server_port}/source.mp4'
        return original(self,url,*args,**kwargs)
    with patch.object(yt_dlp.YoutubeDL,'extract_info',extract):
        for mode,container,audio,trim in [('av','mp4','mp3',False),('av','mkv','mp3',True),('av','webm','mp3',False),('v','mp4','mp3',False),('a','mp4','mp3',False),('a','mp4','m4a',False),('a','mp4','opus',False),('a','mp4','flac',False)]:
            job=engine.add_job({'url':'https://youtu.be/localtest','mode':mode,'container':container,'a':{'ext':audio},'thumbOn':False,'metaOn':True,'filename':f'{mode}-{container}-{audio}.x','output_dir':str(Path(tmp)/'downloads'),'trim':trim,'from':0.5,'to':1.5})
            engine._execute_job(job)
            assert job.status=='done', (mode,container,audio,job.error_msg)
            probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',job.final_filepath]))
            kinds=[s['codec_type'] for s in probe['streams']]
            if mode=='v':assert kinds==['video'],kinds
            if mode=='a':assert kinds==['audio'],kinds
            if trim:assert abs(float(probe['format']['duration'])-1)<0.2
            print('MEDIA PASS',mode,container,audio,Path(job.final_filepath).suffix,kinds)
    http=make_server('127.0.0.1',0,server.app,threaded=True)
    threading.Thread(target=http.serve_forever,daemon=True).start()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1280,'height':900})
        errors=[]
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.goto(f'http://127.0.0.1:{http.server_port}')
        page.wait_for_timeout(800)
        assert page.locator('.hrow').count()==8
        page.click('#btnSettings')
        page.fill('#setPath',str(Path(tmp)/'newdownloads'))
        page.locator('#setPath').dispatch_event('change')
        page.wait_for_timeout(400)
        assert engine.default_output_dir==str(Path(tmp)/'newdownloads')
        page.locator('#btnClearHist').scroll_into_view_if_needed()
        page.wait_for_timeout(500)
        page.locator('#btnClearHist').focus()
        page.keyboard.press('Enter')
        assert page.locator('#btnClearHist').evaluate("el => el.classList.contains('arm')")
        page.keyboard.press('Enter')
        page.wait_for_timeout(500)
        assert engine.history==[], (errors, page.locator('#btnClearHist').inner_text())
        page.click('#btnCloseDrawer')
        for url in ['https://www.tiktok.com/@test/video/123','https://www.instagram.com/reel/abc/']:
            meta={'id':'test','url':url,'title':'Test video','channel':'Test','thumb':'','duration':3,'views':1,'age':'today','video_qualities':[{'id':'160p25','res':120,'label':'120p','name':'SD','fps':25,'codec':'H.264','mbps':1}]}
            with patch.object(engine,'analyze_url',return_value=meta):
                page.fill('#urlInput',url)
                page.click('#btnAnalyze')
                page.wait_for_selector('#secVideo',state='visible')
                assert page.locator('#vOpen').get_attribute('href')==url
                page.click('#btnCloseCard')
        assert page.evaluate("parseMediaUrl('https://vm.tiktok.com/x/')")
        assert not errors,errors
        print('UI PASS settings/history/platform analysis; no JavaScript errors')
        browser.close()
    http.shutdown()
    media.shutdown()
