"""Telefondan kirish sinovi (soxta server bilan): python3 tools/sinov_kirish.py [index.html joylashgan papka]
1) bot tasdiqlagach javob yo'lda yo'qolsa ham (telefon sahifani muzlatib qo'yganda) kiradi; 2) bot tugmasidagi #kir= havolasi boshqa brauzerda ham kiritadi;
3) eskirgan havolada sahifa qotib qolmaydi; 4) saytga ochiq turgan oynada #kir= ham ishlaydi."""
import functools,http.server,json,os,sys,threading,urllib.parse
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(sys.argv[1] if len(sys.argv)>1 else os.path.join(os.path.dirname(__file__),'..'))
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(s,*a):pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=ROOT));threading.Thread(target=srv.serve_forever,daemon=True).start()
BASE=f'http://127.0.0.1:{srv.server_port}/index.html';K='ab'*32;ID='c'*32
def page(b,st):
    c=b.new_context(viewport={'width':390,'height':780},has_touch=True,is_mobile=True,service_workers='block',bypass_csp=True);p=c.new_page();st['err']=[]
    p.on('pageerror',lambda e:st['err'].append(str(e)[:200]))
    def server(r):
        q=r.request;path=urllib.parse.urlparse(q.url).path;h={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*'}
        J=lambda x,s=200:r.fulfill(status=s,headers=h,json=x);U={'name':'Yangi odam','uid':'u1','owner':False,'cat':True,'bot':'b_bot'}
        if q.method=='OPTIONS':return r.fulfill(status=204,headers=h)
        if path=='/auth/start':return J({'link':'https://t.me/b_bot?start='+ID,'poll':K,'code':'42'})
        if path=='/auth/check':
            k=q.post_data_json['poll'];st['checks']=st.get('checks',0)+1
            if k!=K or st.get('dead'):return J({'error':'Kirish vaqti o‘tdi'},410)
            if not st.get('ok'):return J({'wait':1})
            if st.get('lose'):
                st['lose']-=1
                if st.get('once'):st['dead']=1 # eski server: havola bir marta beriladi
                return r.abort()
            return J({'token':'d'*64,'user':U,'literary':True,'own':False})
        if path=='/me':return J({'user':U,'literary':True,'own':False})
        return J([] if path!='/books' else {'books':[]})
    c.route('https://kitobxon.alizairov23.workers.dev/**',server);c.route('https://t.me/**',lambda r:r.fulfill(body='tg'))
    return c,p
def inside(p,ms=9000):
    try:p.wait_for_function("localStorage.kitobxonMe&&!document.querySelector('#who').hidden",timeout=ms);return True
    except Exception:return False
bad=0
def done(n,ok,more=''):
    global bad;bad+=not ok;print('PASS' if ok else 'FAIL',n,more)
with sync_playwright() as pw:
    b=pw.chromium.launch(channel='chrome')
    for n,once in (('javob yo‘qoldi, server qayta beradi',0),)+((('javob yo‘qoldi, ESKI server',1),) if '--eski' in sys.argv else ()):
        st={'lose':1,'once':once};c,p=page(b,st);p.goto(BASE);p.wait_for_selector('a.tg[href]');p.tap('a.tg');st['ok']=1
        ok=inside(p);done(n,ok and not st['err'],'' if ok else p.inner_text('.err')+str(st['err']));c.close()
    st={'ok':1};c,p=page(b,st);p.goto(BASE+'#kir='+K);ok=inside(p);done('bot tugmasi, toza brauzer',ok and '#kir' not in p.url and not st['err'],p.url+str(st['err']));c.close()
    st={'dead':1};c,p=page(b,st);p.goto(BASE+'#kir='+K)
    try:p.wait_for_function("/Tugmani qayta bosing/.test(document.querySelector('.err')?.textContent)&&document.querySelector('a.tg[href]')",timeout=9000);ok=True
    except Exception:ok=False
    done('eskirgan bot tugmasi',ok and not st['err'],str(st['err']));c.close()
    st={'ok':1};c,p=page(b,st);p.goto(BASE);p.wait_for_selector('a.tg[href]');p.evaluate("location.hash='#kir="+K+"'");ok=inside(p);done('ochiq oynada bot tugmasi',ok and not st['err'],str(st['err']));c.close()
    b.close()
sys.exit(bad>0)
