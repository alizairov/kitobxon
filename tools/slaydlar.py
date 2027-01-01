# "Bu sayt qanday ishlaydi?" slaydlarini Instagram uchun 1080×1350 PNG qilib chiqaradi (01.png, 02.png, ...).
# Ishlatish: npm run build && python3 tools/slaydlar.py papka     (kerak: pip install playwright va Chrome/Chromium)
import os,sys,threading,functools,shutil
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out=sys.argv[1] if len(sys.argv)>1 else 'slaydlar';os.makedirs(out,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=root))
threading.Thread(target=srv.serve_forever,daemon=True).start()
with sync_playwright() as p:
    exe=shutil.which('google-chrome') or shutil.which('chromium')
    b=p.chromium.launch(**({'executable_path':exe} if exe else {}),args=['--no-sandbox'])
    pg=b.new_page(viewport={'width':1080,'height':1350},device_scale_factor=1)
    pg.route('**/*',lambda r:r.continue_() if r.request.url.startswith('http://127.0.0.1') else r.abort()) # server va tashqi manzillar kerak emas
    pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html#qanday');pg.wait_for_selector('#hw li .hc')
    n=pg.evaluate('''()=>{window.slides=[...document.querySelectorAll('#hw li .hc')].map(x=>x.cloneNode(true));
      const d=document.querySelector('#hw'),box=document.createElement('div');d.close();document.documentElement.dataset.theme='oq';
      box.id='hwx';box.style.cssText='position:fixed;left:0;top:0;width:1080px;height:1350px;z-index:2147483647';
      document.body.append(d.querySelector('#hwm').closest('svg'),box);return window.slides.length}''') # belgi (wordmark) chizmasi yashirin dialogdan tashqariga olinadi
    for i in range(n):
        pg.evaluate('i=>document.querySelector("#hwx").replaceChildren(window.slides[i])',i)
        pg.evaluate('()=>document.fonts.ready.then(()=>1)');pg.wait_for_timeout(350)
        pg.screenshot(path=f'{out}/{i+1:02d}.png')
    b.close()
srv.shutdown()
print(n,'ta slayd:',out)
