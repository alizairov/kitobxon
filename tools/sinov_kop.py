"""Ko'plab kitob yuklashni (bulkRun) Chrome'da tekshiradi: brauzer xotirasiga yozilmasligi, uzilishda qayta urinish, takrorlar, rasmlar yengillashishi,
javonda qolib ketgan ko'p kitobning o'zi ketishi, joy tugaganda to'xtash. Tarmoqsiz. Ishga tushirish: npm run build && python3 tools/sinov_kop.py"""
import functools,http.server,io,json,os,random,struct,sys,tempfile,threading,urllib.parse,zipfile
from playwright.sync_api import sync_playwright
from sinov_kitob import ROOT,H,epub,K
from sinov_javon import until
from PIL import Image
bad=[]
def need(ok,what):
    print('ok  ' if ok else 'XATO',what,flush=True)
    if not ok:bad.append(what)
def heavy():
    im=Image.frombytes('RGB',(2400,1800),random.Random(1).randbytes(2400*1800*3)).resize((2400,1800));z=io.BytesIO();im.save(z,'JPEG',quality=92)
    o=('<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Rasmli</dc:title><dc:language>en</dc:language></metadata><manifest>@M<item id="p" href="p.jpg" media-type="image/jpeg" properties="cover-image"/></manifest><spine>@S</spine></package>')
    d=io.BytesIO(epub(K('en'),opf=o))
    with zipfile.ZipFile(d,'a') as f:f.writestr('OEBPS/p.jpg',z.getvalue());f.writestr('OEBPS/f.ttf',random.Random(2).randbytes(300000))
    return d.getvalue()
class Server:
    def __init__(s):s.lib={};s.hash={};s.files={};s.fail=0;s.full=0;s.old=0;s.done=[];s.log=[]
    def __call__(s,r):
        q=r.request;path=urllib.parse.unquote(urllib.parse.urlparse(q.url).path);h={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*'}
        J=lambda x,c=200:r.fulfill(headers=h,json=x,status=c)
        if q.method=='OPTIONS':return r.fulfill(status=204,headers=h)
        if path=='/me':return J({'user':{'name':'A','uid':'u1','owner':True,'cat':True},'literary':True,'own':False})
        if path=='/log':s.log.append(q.post_data_json['why']);return J({'ok':1})
        if path.startswith('/admin'):return J({'error':'yo‘q'},404)
        if path=='/books':return J({'books':[]})
        if path=='/library':return J({'books':[{'id':k,'title':v['title'],'author':v['author'],'lang':v['lang'],'cover':0,'size':1,'can':1,'mine':1,'priv':1} for k,v in s.lib.items()]})
        if path=='/bulk':
            if q.method=='GET':return J({'t':'\n'.join(v['hash'][:16]+k for k,v in s.lib.items())})
            d=q.post_data_json
            if 'done' in d:s.done.append(d['done']);return J({'ok':1})
            return J({'have':[i for i,x in enumerate(d['list']) if x['id'] in s.lib or x['hash'] in s.hash]})
        if path.startswith('/bulk/'):
            if s.fail:s.fail-=1;return J({'error':'Serverda xatolik'},500)
            if s.full and len(s.lib)>=s.full:return J({'error':'Saytdagi joy to‘ldi'},507)
            b=q.post_data_buffer;n=struct.unpack('<I',b[:4])[0];m=json.loads(b[4:4+n]);i=path[6:];s.lib[i]=m;s.hash[m['hash']]=i;s.files[i]=b[4+n+m['cover']:];return J({'ok':1})
        if path.startswith('/books/') and q.method=='PUT':s.old+=1
        return J({'ok':1})
COUNT="()=>new Promise(ok=>{const r=indexedDB.open('kitobxon',1);r.onsuccess=()=>{const q=r.result.transaction('books').objectStore('books').count();q.onsuccess=()=>ok(q.result)}})"
def main(pw,base):
    b=pw.chromium.launch(channel='chrome')
    def page(s,init=''):
        c=b.new_context(service_workers='block',viewport={'width':1280,'height':900});c.route('https://kitobxon.alizairov23.workers.dev/**',s)
        c.add_init_script("if(location.protocol==='http:'&&!localStorage.kitobxonMe)localStorage.kitobxonMe=JSON.stringify({token:'t',user:{name:'A',uid:'u1',cat:true,owner:true},literary:true});"+init)
        p=c.new_page();p.on('pageerror',lambda e:need(False,'JS: '+str(e)[:300]));p.goto(base);p.wait_for_selector('input[type=file]',state='attached');return p
    d=tempfile.mkdtemp();N=150;fs=[]
    def w(n,x):
        f=os.path.join(d,n);open(f,'wb').write(x);fs.append(f)
    for i in range(N):w(f'{i:04d}.epub',epub(K('en',1,1),title=f'Kitob {i}'))
    w('nusxa.epub',open(fs[0],'rb').read());w('buzuq.epub',b'PK buzuq');big=heavy();w('rasmli.epub',big)
    s=Server();s.fail=2;p=page(s);put=lambda p,l:p.locator('input[type=file]').first.set_input_files(l)
    end=lambda p:until(p,lambda:p.evaluate("/^(Tayyor|Saytdagi)/.test(document.querySelector('#bulk p')?.textContent||'')"),120000) or need(False,'yuklash tugamadi')
    put(p,fs);end(p);t=p.inner_text('#bulk p');print(t)
    need(len(s.lib)==N+1 and s.done==[N+1],f'hammasi yuklandi {len(s.lib)}');need('1 tasi saytda bor edi' in t and 'Yuklanmadi (1): buzuq.epub' in t,'nusxa va buzuq fayl aytildi')
    need(p.evaluate(COUNT)==0,'brauzer xotirasiga yozilmadi')
    r=next(v for k,v in s.files.items() if k.startswith('rasmli'));z=zipfile.ZipFile(io.BytesIO(r));im=Image.open(io.BytesIO(z.read('OEBPS/p.jpg')))
    need(len(r)<len(big)*.5 and max(im.size)==1400 and 'OEBPS/f.ttf' not in z.namelist() and z.testzip() is None,f'rasmli kitob yengillashdi {len(big)} -> {len(r)}')
    need(all(z.read(n)==zipfile.ZipFile(io.BytesIO(big)).read(n) for n in z.namelist() if n.endswith('html')),'matnga tegilmadi')
    if os.environ.get('RASM'):p.screenshot(path=os.environ['RASM']+'/tayyor.png')
    p.click('#bulk button:has-text("Kutubxonada")');until(p,lambda:p.locator('#kbody .kgrid .kc').count()>=60)
    need(p.locator('#kbody .kgrid .kc').count()<N,'kartalar bo‘lib chiqadi');need(str(N+1) in p.inner_text('.kcount'),'soni '+p.inner_text('.kcount'))
    for _ in range(6):p.evaluate('scrollTo(0,document.body.scrollHeight)');p.wait_for_timeout(300)
    need(p.locator('#kbody .kgrid .kc').count()==N+1,'pastga tushganda hammasi '+str(p.locator('#kbody .kgrid .kc').count()))
    if os.environ.get('RASM'):p.evaluate('scrollTo(0,0)');p.wait_for_timeout(500);p.screenshot(path=os.environ['RASM']+'/kutubxona.png')
    p.goto(base);p.reload();p.wait_for_selector('input[type=file]',state='attached');put(p,fs[:N]);end(p);need('0 ta yangi' in p.inner_text('#bulk p') and '150 tasi saytda bor edi' in p.inner_text('#bulk p'),'qayta tanlashda o‘tkazib yuborildi')
    dr=tempfile.mkdtemp();os.mkdir(dr+'/ichki')
    for i in range(210):open(dr+('/ichki' if i%2 else '')+f'/p{i}.epub','wb').write(epub(K('en',1,1),title=f'Papka {i}'))
    open(dr+'/rasm.txt','w').write('x');s=Server();p=page(s);p.locator('.dirb input').set_input_files(dr);end(p);need(len(s.lib)==210 and any('tugadi: 210 dan yangi 210' in x for x in s.log) and any('1/1-mingta: yangi 210' in x for x in s.log),f'papka tanlash {len(s.lib)} {s.log}')
    p.evaluate("sessionStorage.kitobxonRun='[5,9]'");p.reload();need(until(p,lambda:'5 / 9 da uzilib' in p.inner_text('#msg')) and any('uzildi' in x for x in s.log),'qayta ochilganda aytildi')
    s=Server();p=page(s);p.evaluate("void(window.Worker=class{postMessage(){setTimeout(()=>this.onmessage({data:{read:1}}))}terminate(){}})");put(p,fs[:N]);need(until(p,lambda:'Papka yuklash' in p.inner_text('#bulk p')) and not s.lib,'o‘qib bo‘lmasa to‘xtaydi: '+p.inner_text('#bulk p')[:160])
    ming=tempfile.mkdtemp()
    for i in range(2100):open(ming+f'/m{i}.epub','wb').write(epub(K('en',1,1),title=f'Ming {i}'))
    s=Server();p=page(s);p.locator('.dirb input').set_input_files(ming);need(until(p,lambda:'2-mingta' in p.inner_text('#bulk p'),200000),'mingtalab: '+p.inner_text('#bulk p'));end(p)
    need(len(s.lib)==2100 and [x.split(':')[0]+x.split(',')[0].split(':')[1] for x in s.log if 'mingta' in x]==['yuklash 1/3-mingta yangi 1000','yuklash 2/3-mingta yangi 1000','yuklash 3/3-mingta yangi 100'],str(s.log))
    s=Server();s.full=30;p=page(s);put(p,fs[:N]);end(p);t=p.inner_text('#bulk p');need(t.startswith('Saytdagi joy to‘ldi') and 'qoldi' in t,'joy tugadi: '+t)
    # eski usulda qurilmada qolib ketganlari: sahifa ochilganda o'zi ketadi
    s=Server();p=page(s);p.evaluate("""n=>new Promise(ok=>{const r=indexedDB.open('kitobxon',1);r.onsuccess=()=>{const t=r.result.transaction(['books','files'],'readwrite');
      for(let i=0;i<n.length;i++){const u=Uint8Array.from(atob(n[i]),c=>c.charCodeAt(0));t.objectStore('files').put({buf:u.buffer,type:''},'e'+i);t.objectStore('books').put({id:'e'+i,title:'E'+i,author:'',n:0,at:0,pct:i?0:12,last:Date.now(),lang:'en'})}t.oncomplete=ok}})""",[__import__('base64').b64encode(open(f,'rb').read()).decode() for f in fs[:130]])
    p.reload();end(p);need(len(s.lib)==129 and p.evaluate(COUNT)==1,f'qolib ketganlar ketdi {len(s.lib)}, o‘qilayotgani javonda qoldi');p.wait_for_timeout(1000);need(s.old>0,'o‘qilayotgan kitob odatdagidek yuborildi')
    b.close()
if __name__=='__main__':
    srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=ROOT));threading.Thread(target=srv.serve_forever,daemon=True).start()
    with sync_playwright() as pw:
        try:main(pw,f'http://localhost:{srv.server_port}/index.html')
        except Exception as e:need(False,'sinov to‘xtadi: '+str(e)[:600])
    print('OK' if not bad else f'{len(bad)} ta xato');sys.exit(bool(bad))
