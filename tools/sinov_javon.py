"""Bosh sahifadagi javonni (holat, til, qidiruv, saralash, “O‘qimoqchiman”, kitob tilini orqadan aniqlash) Chrome'da tekshiradi.
Tarmoqsiz: server soxta. Kerak: pip install playwright, Google Chrome. Ishga tushirish: npm run build && python3 tools/sinov_javon.py
RASM=papka berilsa, javonning kompyuter va telefondagi rasmlari (yorug‘ va tungi fonda) o‘sha yerga yoziladi."""
import functools,http.server,json,os,re,sys,threading,urllib.parse
from playwright.sync_api import sync_playwright
from sinov_kitob import ROOT,H,T,epub,K
# (nom, muallif, matn tili, o'qilgan foiz)
BOOKS=[('The River','Charles Dickens','en',30),('Animal Farm','George Orwell','en',0),('Emma','Jane Austen','en',99),('Zero','','en',0),
 ('Oʻtkan kunlar','Abdulla Qodiriy','uz',60),('Kecha va kunduz','Cho‘lpon','uz',0),('Sariq devni minib','Xudoyberdi To‘xtaboyev','uz',0),
 ('Война и мир','Лев Толстой','ru',0),('Отцы и дети','Иван Тургенев','ru',0),('الأيام','طه حسين','ar',0),('كليلة ودمنة','ابن المقفع','ar',0),('Kuyucaklı Yusuf','Sabahattin Ali','tr',0)]
def book(i):
    t,a,l,_=BOOKS[i]
    o=('<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>'+t+'</dc:title>'
       +(f'<dc:creator>{a}</dc:creator>' if a else '')+f'<dc:language>{l}</dc:language></metadata><manifest>@M</manifest><spine>@S</spine></package>')
    return {'name':f'{i}.epub','mimeType':'application/epub+zip','buffer':epub(K(l),l,opf=o)}
TITLES=[b[0] for b in BOOKS];bad=[]
def need(ok,what):
    if not ok:bad.append(what);print('XATO ',what,flush=True)
class Server: # javon holatini eslab qoladi; off: bazada lang va wish ustunlari yo'q worker kabi
    def __init__(s,off=False):s.books={};s.off=off;s.tags=[]
    def __call__(s,r):
        q=r.request;path=urllib.parse.unquote(urllib.parse.urlparse(q.url).path);h={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*'}
        J=lambda x:r.fulfill(headers=h,json=x)
        if q.method=='OPTIONS':return r.fulfill(status=204,headers=h)
        if path=='/me':return J({'user':{'name':'A','uid':'u1','owner':False,'cat':True},'literary':True,'own':False})
        if path=='/books' and q.method=='PUT':
            s.tags.append(q.post_data_json['tags'])
            if s.off:return J({'ok':1,'off':1})
            for t in s.tags[-1]:
                b=s.books.get(t['id'])
                if b:
                    b['lang']=t['lang'] or b['lang']
                    if abs(t['wish'])>abs(b['wish']):b['wish']=t['wish']
            return J({'ok':1})
        if path=='/books':return J({'books':list(s.books.values())})
        if path=='/library':return J({'books':[]})
        m=re.fullmatch('/books/(.+?)(/file|/marks|/pos|/cover)?',path)
        if m and q.method=='PUT':
            if not m[2]:
                d=q.post_data_json
                s.books[m[1]]={'id':m[1],'title':d['title'],'author':d['author'],'art':0,'size':d['size'],'file':0,'cover':0,'n':d['n'],'at':d['at'],'pct':d['pct'],'last':d['last'],'deleted':0,'marks':[],'can':0,'shared':0,
                    'lang':'' if s.off else d.get('lang',''),'wish':0 if s.off else d.get('wish',0)}
            elif m[2]=='/file':s.books[m[1]]['file']=1
            elif m[2]=='/pos':s.books[m[1]].update({k:v for k,v in q.post_data_json.items() if k in('n','at','pct','last')})
        return J({'ok':1})
IDB="""([fn,arg])=>new Promise((ok,no)=>{const r=indexedDB.open('kitobxon',1);r.onsuccess=()=>{const t=r.result.transaction('books','readwrite'),s=t.objectStore('books'),q=s.getAll();let out;
  q.onsuccess=()=>{out=q.result.map(b=>({id:b.id,title:b.title,lang:b.lang,wish:b.wish,pct:b.pct,last:b.last}));
    if(fn==='set')for(const b of q.result){const x=arg[b.title];if(x){Object.assign(b,x);for(const k in x)if(x[k]===null)delete b[k];s.put(b)}}};
  t.oncomplete=()=>ok(out);t.onerror=()=>no(t.error)};r.onerror=()=>no(r.error)})"""
def records(p):return {b['title']:b for b in p.evaluate(IDB,['all',None])}
def change(p,x):p.evaluate(IDB,['set',x])
def shown(p):return p.eval_on_selector_all('#shelf>.book:not([hidden]) .open b.nm','l=>l.map(e=>e.textContent)')
def pills(p,cls):return p.eval_on_selector_all(f'#jbar .{cls}:not([hidden])','l=>l.map(e=>[e.dataset.k,+e.textContent.match(/\\((\\d+)\\)/)[1],e.getAttribute("aria-pressed")==="true"])')
def counts(p,cls):return {k:n for k,n,_ in pills(p,cls)}
def pressed(p,cls):return [k for k,_,on in pills(p,cls) if on]
def tab(p,k):p.click(f'#jbar .jtab[data-k={k}]')
def chip(p,k):p.click(f'#jbar .jchip[data-k={k}]')
def sync(p):p.evaluate("document.dispatchEvent(new Event('visibilitychange'))");p.wait_for_timeout(1500)
def until(p,f,ms=20000):
    for _ in range(ms//200):
        if f():return True
        p.wait_for_timeout(200)
    return False
def context(b,server,theme='oq',phone=False):
    o=dict(viewport={'width':390,'height':844},has_touch=True,is_mobile=True,device_scale_factor=2) if phone else dict(viewport={'width':1280,'height':900})
    c=b.new_context(service_workers='block',**o);c.route('https://kitobxon.alizairov23.workers.dev/**',server)
    c.add_init_script("if(location.protocol==='http:'&&!localStorage.kitobxonMe){localStorage.kitobxonMe=JSON.stringify({token:'t',user:{name:'A',uid:'u1',cat:true},literary:true});localStorage.kitobxon=JSON.stringify({theme:'%s',ai:1})}"%theme
        +";document.addEventListener('securitypolicyviolation',e=>console.error('CSP '+e.violatedDirective+' '+e.blockedURI))")
    p=c.new_page();p.on('pageerror',lambda e:need(False,'JS: '+str(e)[:200]));p.on('console',lambda m:m.type=='error' and need(False,'konsol: '+m.text[:200]))
    return c,p
def add(p,ids):p.locator('input[type=file]').first.set_input_files([book(i) for i in ids])
def menu(p,title,text): # ⋯ nuqtaning o'ziga bosiladi: locator.click o'zi sahifani surib yuboradi, surilish esa ochiq menyuni yopadi
    x=p.locator('#shelf>.book',has=p.locator('b.nm',has_text=title));x.evaluate("e=>e.scrollIntoView({block:'center'})");p.wait_for_timeout(700)
    q=x.locator('.more').bounding_box();p.mouse.click(q['x']+q['width']/2,q['y']+q['height']/2);p.click(f'.menu button:has-text("{text}")')
def fill(p,base,server): # 12 ta kitob, turli holatda
    p.goto(base);p.wait_for_selector('input[type=file]',state='attached');add(p,range(6));need(until(p,lambda:p.locator('#shelf>.book').count()==6,60000),'6 ta kitob qo‘shilmadi')
    need(not p.query_selector('#jbar'),'6 ta kitobda panel chiqdi')
    add(p,range(6,12));need(until(p,lambda:p.locator('#shelf>.book').count()==12,60000),'12 ta kitob qo‘shilmadi')
    need(until(p,lambda:len(server.books)==12 and all(b['file'] for b in server.books.values())),'kitoblar serverga yetmadi')
    p.wait_for_timeout(1500)
    now=max(b['last'] for b in records(p).values())
    x={t:{'pct':pct,'last':now+(12-i)*1000} for i,(t,_,_,pct) in enumerate(BOOKS)};change(p,x)
    for b in server.books.values():b.update(pct=x[b['title']]['pct'],last=x[b['title']]['last'])
    p.reload();p.wait_for_selector('#jbar')
def main(pw,base):
    b=pw.chromium.launch(channel='chrome');s=Server();c,p=context(b,s);fill(p,base,s)
    need(counts(p,'jtab')=={'all':12,'read':2,'new':9,'done':1},'holat sonlari '+str(counts(p,'jtab')))
    need(counts(p,'jchip')=={'uz':3,'en':4,'ar':2,'ru':2,'other':1},'til sonlari '+str(counts(p,'jchip')))
    need(shown(p)==TITLES,'so‘nggi faollik tartibi '+str(shown(p)))
    need({t:r['lang'] for t,r in records(p).items()}=={t:l for t,_,l,_ in BOOKS},'yozuvdagi til')
    need({x['title']:x['lang'] for x in s.books.values()}=={t:l for t,_,l,_ in BOOKS},'serverdagi til')
    # til va holat
    chip(p,'other');need(shown(p)==['Kuyucaklı Yusuf'],'boshqa tillar '+str(shown(p)));need(p.inner_text('#shelf>.book:not([hidden]) .jtil')=='Turk tilida','til nomi')
    need(p.inner_text('.jres span')=='1 ta kitob','natija soni');chip(p,'other');need(len(shown(p))==12 and not p.is_visible('.jres') and p.locator('.jtil:visible').count()==0,'chipni qayta bosish')
    chip(p,'uz');need(shown(p)==TITLES[4:7],'o‘zbekcha '+str(shown(p)));tab(p,'read');need(shown(p)==['Oʻtkan kunlar'],'o‘qiyapman + o‘zbekcha '+str(shown(p)))
    tab(p,'done');need(shown(p)==[] and p.is_visible('.jnone') and p.inner_text('.jres span')=='0 ta kitob','bo‘sh holat')
    p.click('.jres button');need(len(shown(p))==12 and pressed(p,'jtab')==['all'] and not pressed(p,'jchip'),'filtrlarni tozalash')
    tab(p,'read');need(shown(p)==['The River','Oʻtkan kunlar'],'o‘qiyapman '+str(shown(p)));tab(p,'done');need(shown(p)==['Emma'],'tugatilgan');tab(p,'new');need(len(shown(p))==9,'boshlanmagan');tab(p,'all')
    # qidiruv
    for q in ("o'tkan",'o‘tkan','oʻtkan','o’tkan','o`tkan','OʼTKAN','qodiriy'):
        p.fill('#jq',q);need(shown(p)==['Oʻtkan kunlar'],f'qidiruv {q}: {shown(p)}')
    p.fill('#jq','война');need(shown(p)==['Война и мир'],'kirillcha qidiruv');p.fill('#jq','')
    # saralash
    abc=lambda l:p.evaluate("l=>[...l].sort((a,b)=>a.localeCompare(b,'uz'))",l)
    p.select_option('#jsort','title');got=shown(p);need(got==abc(TITLES),'nom bo‘yicha '+str(got))
    need([t for t in got if re.match('[A-Z]',t)]==['Animal Farm','Emma','Kecha va kunduz','Kuyucaklı Yusuf','Oʻtkan kunlar','Sariq devni minib','The River','Zero'],'lotin alifbosi '+str(got))
    p.select_option('#jsort','author');got=shown(p);au={t:a for t,a,_,_ in BOOKS};need([au[t] for t in got]==abc([a for a in au.values() if a])+[''],'muallif bo‘yicha '+str(got))
    p.select_option('#jsort','pct');got=shown(p);need(got[:3]==['Emma','Oʻtkan kunlar','The River'] and got[3:]==[t for t,_,_,n in BOOKS if not n],'foiz bo‘yicha '+str(got))
    p.select_option('#jsort','last');need(shown(p)==TITLES,'faollik bo‘yicha qayta')
    # “O‘qimoqchiman”
    menu(p,'Animal Farm','ro‘yxatiga qo‘shish');need(until(p,lambda:counts(p,'jtab').get('wish')==1,3000),'o‘qimoqchiman soni');need(p.locator('.jmark').count()==1,'xatcho‘p')
    wish=lambda:[x['wish'] for x in s.books.values() if x['title']=='Animal Farm'][0]
    need(until(p,lambda:wish()>0),'belgi serverga yetmadi');p.reload();p.wait_for_selector('#jbar');need(counts(p,'jtab').get('wish')==1 and p.locator('.jmark').count()==1,'belgi qayta ochilganda yo‘qoldi')
    tab(p,'wish');need(shown(p)==['Animal Farm'],'o‘qimoqchiman ro‘yxati')
    # tanlov saqlanadi, qidiruv matni yo'q
    chip(p,'en');p.select_option('#jsort','title');p.fill('#jq','farm');p.reload();p.wait_for_selector('#jbar')
    need(pressed(p,'jtab')==['wish'] and pressed(p,'jchip')==['en'] and p.input_value('#jsort')=='title' and p.input_value('#jq')=='' and shown(p)==['Animal Farm'],'tanlov saqlanmadi '+str([pressed(p,'jtab'),pressed(p,'jchip'),shown(p)]))
    # tanlab turilgan bo'lim bo'shasa ham joyida qoladi, qayta ochilganda hammasi chiqadi
    menu(p,'Animal Farm','ro‘yxatidan olib tashlash');need(until(p,lambda:shown(p)==[],3000) and pressed(p,'jtab')==['wish'] and p.is_visible('.jnone'),'bo‘shagan bo‘lim')
    need(until(p,lambda:wish()<0),'olib tashlash serverga yetmadi');p.reload();p.wait_for_selector('#jbar');need(pressed(p,'jtab')==['all'] and 'wish' not in counts(p,'jtab'),'bo‘sh bo‘limdan qaytmadi')
    p.click('.jres button');p.select_option('#jsort','last')
    # boshqa qurilmada qo'yilgan belgi keladi; qidiruv matni va kursor joyida qoladi
    p.click('#jq');p.keyboard.type('a');[x for x in s.books.values() if x['title']=='Emma'][0]['wish']=10**13*9//5;sync(p)
    need(until(p,lambda:counts(p,'jtab').get('wish')==1),'serverdagi belgi kelmadi');p.keyboard.type('nim')
    need(p.input_value('#jq')=='anim' and p.evaluate("document.activeElement.id")=='jq' and shown(p)==['Animal Farm'],'qidiruv maydoni qayta chizishda buzildi: '+p.input_value('#jq'));p.fill('#jq','')
    # tili yozilmagan eski yozuv: fayldan aniqlanadi va serverga yoziladi
    p.wait_for_timeout(1000);change(p,{t:{'lang':None} for t in ('Kuyucaklı Yusuf','Kecha va kunduz','The River')})
    for x in s.books.values():x['lang']=''
    p.reload();p.wait_for_selector('#jbar')
    need(until(p,lambda:all(r['lang']==l for (t,_,l,_),r in zip(BOOKS,[records(p)[t] for t in TITLES]))),'til orqadan aniqlanmadi '+str({t:r['lang'] for t,r in records(p).items()}))
    need(until(p,lambda:counts(p,'jchip')=={'uz':3,'en':4,'ar':2,'ru':2,'other':1}),'aniqlangandan keyin sonlar '+str(counts(p,'jchip')))
    need(until(p,lambda:{x['title']:x['lang'] for x in s.books.values()}=={t:l for t,_,l,_ in BOOKS}),'aniqlangan til serverga yetmadi')
    # yangi qurilma: til va belgi serverdan keladi (fayllar hali yo'q)
    c2,p2=context(b,s);p2.goto(base);need(until(p2,lambda:p2.locator('#shelf>.book').count()==12 and p2.locator('#jbar').count()==1),'yangi qurilmada javon')
    r=records(p2);need(r['Kuyucaklı Yusuf']['lang']=='tr' and r['Emma']['wish']>0 and counts(p2,'jchip').get('other')==1,'yangi qurilmada til/belgi');c2.close();c.close()
    # ustunlari yo'q server (off): til va belgilar bir marta yuboriladi, keyin qayta yuborilmaydi
    s=Server(off=True);c,p=context(b,s);fill(p,base,s);p.goto('about:blank');s.tags.clear();p.goto(base);p.wait_for_selector('#jbar') # oldingi sahifaning so'rovi sanalmasin;need(until(p,lambda:len(s.tags)>0),'to‘plab yuborilmadi')
    for _ in range(3):sync(p)
    need(len(s.tags)==1,f'off javobidan keyin yana yuborildi: {len(s.tags)}');need(counts(p,'jchip').get('other')==1,'off serverda til sonlari');c.close()
    # telefon va rasmlar
    shots=os.environ.get('RASM')
    for theme in ('oq','tun','sepia'):
        for phone in (False,True):
            s=Server();c,p=context(b,s,theme,phone);fill(p,base,s)
            menu(p,'The River','ro‘yxatiga qo‘shish')
            p.wait_for_selector('.jmark');chip(p,'en');p.wait_for_timeout(600)
            need(p.evaluate("document.documentElement.scrollWidth<=innerWidth"),f'{theme}: sahifa eniga sig‘madi')
            small=p.eval_on_selector_all('#jbar button:not([hidden]),#jbar input,#jbar select','l=>l.map(e=>e.getBoundingClientRect()).filter(r=>r.width&&r.height<40).length')
            need(not small,f'{theme}: 40px dan kichik tugma {small}')
            if phone:
                w=p.evaluate("[document.querySelector('.jtabs').offsetHeight,document.querySelector('.jchips').offsetHeight,document.querySelector('.jfind').offsetWidth]")
                need(w[0]<60 and w[1]<60 and w[2]==350,'telefonda qatorlar '+str(w))
                need(p.evaluate("[...document.querySelectorAll('#jbar .jrow,#jbar .jfind,#jsort')].every(e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth})"),f'{theme}: qator ekrandan chiqdi')
            if shots:
                p.evaluate("document.activeElement.blur();document.querySelector('#msg').hidden=true;scrollTo(0,document.querySelector('#shelf').offsetTop)");p.mouse.move(0,0);p.wait_for_timeout(800)
                name=f"{shots}/{'telefon' if phone else 'komp'}-{theme}";p.screenshot(path=name+'.png')
                if theme!='sepia':
                    chip(p,'en');p.wait_for_timeout(800);p.screenshot(path=name+'-hammasi.png')
                    chip(p,'other');p.wait_for_timeout(500);p.screenshot(path=name+'-boshqa.png')
            c.close()
    b.close()
if __name__=='__main__':
    srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=ROOT));threading.Thread(target=srv.serve_forever,daemon=True).start()
    with sync_playwright() as pw:
        try:main(pw,f'http://localhost:{srv.server_port}/index.html')
        except Exception as e:need(False,'sinov to‘xtadi: '+str(e)[:600])
    print('OK' if not bad else f'{len(bad)} ta xato');sys.exit(bool(bad))
