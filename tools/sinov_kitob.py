"""Har xil kitobda (katalogdan yoki odam yuklagan) ilovaning hamma funksiyasi ishlashini Chrome'da tekshiradi.
Tarmoqsiz: server va Google Translate soxta. Kerak: pip install playwright, Google Chrome. Ishga tushirish: npm run build && python3 tools/sinov_kitob.py [nom]"""
import io,json,re,sys,threading,urllib.parse,zipfile,http.server,functools,os,tempfile
from playwright.sync_api import sync_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONT='<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/c.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'
def epub(chapters,lang='en',title='Sinov',enc='utf-8',prolog=None,cont=True,base='',opf=None,body=None,name='c%d.xhtml',href=None):
    z=io.BytesIO();f=zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED)
    f.writestr('mimetype','application/epub+zip')
    if cont:f.writestr(base+'META-INF/container.xml',CONT)
    n=range(len(chapters));nm=[name%(i+1) for i in n];hr=[(href or name)%(i+1) for i in n]
    o=opf or ('<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>'+title+'</dc:title><dc:creator>Muallif</dc:creator>'+(f'<dc:language>{lang}</dc:language>' if lang else '')+'</metadata><manifest>@M</manifest><spine>@S</spine></package>')
    o=o.replace('@M',''.join(f'<item id="i{i}" href="{hr[i]}" media-type="application/xhtml+xml"/>' for i in n)).replace('@S',''.join(f'<itemref idref="i{i}"/>' for i in n))
    f.writestr(base+'OEBPS/c.opf',o)
    for i,c in enumerate(chapters):
        p=(prolog if prolog is not None else '<?xml version="1.0" encoding="%s"?>'%enc)
        h=(body or (lambda c,i:'<h1>%d</h1>'%(i+1)+''.join('<p>%s</p>'%x for x in c)))(c,i)
        f.writestr(base+'OEBPS/'+nm[i],(p+'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>x</title></head><body>'+h+'</body></html>').encode(enc))
    f.close();return z.getvalue()
T={
 'en':['The old man walked slowly along the river, and he was thinking about the letter that had arrived in the morning.','She did not know what to say, so she looked at the window and waited for the rain to stop.'],
 'uz':['Qadimgi bir shaharda keksa bir hunarmand yashar edi, u har kuni ertalab bozorga chiqib, o‘zi yasagan buyumlarni sotar edi.','Uning yagona o‘g‘li bor edi, lekin u otasining kasbini davom ettirishni istamas va uzoq safarga chiqish uchun pul yig‘ar edi.'],
 'uzc':['Қадимги бир шаҳарда кекса бир ҳунарманд яшар эди, у ҳар куни эрталаб бозорга чиқиб, ўзи ясаган буюмларни сотар эди.','Унинг ягона ўғли бор эди, лекин у отасининг касбини давом эттиришни истамас ва узоқ сафарга чиқиш учун пул йиғар эди.'],
 'ru':['Старый мастер жил в небольшом городе и каждое утро выходил на рынок, чтобы продать то, что он сделал за неделю.','У него был единственный сын, который не хотел продолжать дело отца и мечтал уехать далеко от дома.'],
 'tr':['Yaşlı usta küçük bir şehirde yaşıyordu ve her sabah yaptığı eşyaları satmak için pazara çıkıyordu, çünkü başka işi yoktu.','Onun tek bir oğlu vardı ama o babasının işini sürdürmek istemiyor, uzak bir yolculuk için para biriktiriyordu.'],
 'de':['Der alte Meister wohnte in einer kleinen Stadt und ging jeden Morgen auf den Markt, um seine Waren zu verkaufen.','Er hatte nur einen Sohn, der nicht das Handwerk des Vaters lernen wollte und von einer langen Reise träumte.'],
 'ar':['كان الشيخ يسكن في مدينة صغيرة، وكان يخرج كل صباح إلى السوق ليبيع ما صنعه بيده.','وكان له ولد واحد لا يريد أن يتعلم صناعة أبيه، وكان يحلم بالسفر إلى بلاد بعيدة.'],
 'fa':['پیرمرد در شهر کوچکی زندگی می‌کرد و هر روز صبح به بازار می‌رفت تا چیزهایی را که ساخته بود بفروشد.','او فقط یک پسر داشت که نمی‌خواست پیشه‌ی پدر را یاد بگیرد و گمان می‌کرد که سفر بهتر است.'],
}
K=lambda l,n=12,c=3:[T[l]*n for _ in range(c)]
BAD_OPF='<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="2.0"><metadata><dc:title>War & Peace&nbsp;1</dc:title><dc:creator opf:role="aut">M</dc:creator><dc:language>en</dc:language></metadata><manifest>@M</manifest><spine>@S</spine></package>'
# nom: (fayl, kutilgan til kodi)
BOOKS={
 'inglizcha':(epub(K('en')),'en'),'inglizcha, til yozilmagan':(epub(K('en'),None),'en'),
 'o‘zbekcha':(epub(K('uz'),'uz'),'uz'),'o‘zbekcha, til en deb yozilgan':(epub(K('uz'),'en'),'uz'),'o‘zbekcha, til yozilmagan':(epub(K('uz'),None),'uz'),
 'o‘zbekcha kirill, ru deb yozilgan':(epub(K('uzc'),'ru'),'uz'),'ruscha':(epub(K('ru'),'ru'),'ru'),'ruscha, til en deb yozilgan':(epub(K('ru'),'en'),'ru'),
 'ruscha windows-1251':(epub(K('ru'),'ru',enc='cp1251',prolog='<?xml version="1.0" encoding="windows-1251"?>'),'ru'),'ruscha 1251, e’lonsiz':(epub(K('ru'),'ru',enc='cp1251',prolog=''),'ru'),
 'inglizcha UTF-16':(epub(K('en'),'en',enc='utf-16'),'en'),
 'turkcha':(epub(K('tr'),'tr'),'tr'),'nemischa, und':(epub(K('de'),'und'),'de'),'arabcha':(epub(K('ar'),'ar'),'ar'),'arabcha, til en':(epub(K('ar'),'en'),'ar'),'forscha':(epub(K('fa'),'fa'),'fa'),
 'buzuq opf':(epub(K('en'),opf=BAD_OPF),'en'),'container yo‘q':(epub(K('en'),cont=False),'en'),'ichki papkada':(epub(K('en'),base='Kitob/'),'en'),
 'nomida bo‘shliq':(epub(K('en'),name='bob %d.xhtml',href='bob%%20%d.xhtml'),'en'),'nomi %20 bilan':(epub(K('en'),name='bob%%20%d.xhtml',href='bob%%20%d.xhtml'),'en'),
 'abzatssiz (br)':(epub(K('en'),body=lambda c,i:'<br/><br/>'.join(c)),'en'),'faqat div/span':(epub(K('en'),body=lambda c,i:''.join(f'<div><span>{x}</span></div>' for x in c)),'en'),
 'bitta katta bob (1 MB)':(epub([T['en']*5000]),'en'),
}
NAMES={'en':'inglizcha'}
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(s,*a):pass
def run(pw,base,name,data,want,touch=False,catalog=None):
    err=[];seen={'sl':set(),'explain':[],'translate':[],'voice':[],'marks':[],'file':0}
    b=pw.chromium.launch(channel='chrome',args=['--autoplay-policy=no-user-gesture-required']);o=dict(viewport={'width':390,'height':780},has_touch=True,is_mobile=True) if touch else dict(viewport={'width':1280,'height':800})
    c=b.new_context(service_workers='block',**o);p=c.new_page();p.on('pageerror',lambda e:err.append('JS: '+str(e)[:200]))
    shelf=[]
    def server(r):
        q=r.request;path=urllib.parse.unquote(urllib.parse.urlparse(q.url).path);h={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*'}
        J=lambda x,s=200:r.fulfill(status=s,headers=h,json=x)
        if q.method=='OPTIONS':return r.fulfill(status=204,headers=h)
        if path=='/me':return J({'user':{'name':'A','uid':'u1','owner':False,'cat':True,'bot':'b'},'literary':True,'own':False})
        if path=='/translate':
            d=q.post_data_json;seen['translate'].append(d);return J({'list':['Adabiy: '+x[:20] for x in d['list']],'phrases':[[] for _ in d['list']],'words':[[] for _ in d['list']]})
        if path=='/explain':seen['explain'].append(q.post_data_json);return J({'meaning':'Ma’nosi shu.','link':'','words':[]})
        if path=='/voice':seen['voice'].append(q.post_data_json);return J({'error':'band','code':'cap'},429)
        if path=='/library':return J({'books':[]})
        if path.startswith('/catalog/'):return r.fulfill(status=200,headers=h,body=data,content_type='application/epub+zip')
        if path=='/books':return J({'books':shelf})
        m=re.fullmatch('/books/(.+?)(/file|/marks|/pos|/cover)?',path,re.S)
        if m and q.method=='PUT' and not m[2]:shelf[:]=[{'id':m[1],'title':'t','author':'','art':0,'size':1,'file':0,'cover':0,'n':0,'at':0,'pct':0,'last':1,'deleted':0,'marks':[],'can':1,'shared':0}]
        if m and m[2]=='/file' and shelf:shelf[0]['file']=1
        if path.endswith('/file'):seen['file']+=1
        if path.endswith('/marks'):seen['marks'].append(q.post_data_json)
        return J({'ok':1})
    def google(r):
        u=urllib.parse.urlparse(r.request.url);q=urllib.parse.parse_qs(u.query);seen['sl'].add(q['sl'][0]);h={'access-control-allow-origin':'*'}
        if u.path.endswith('/t'):l=urllib.parse.parse_qs(r.request.post_data)['q'];return r.fulfill(headers=h,json=['T:'+x[:200] for x in l])
        return r.fulfill(headers=h,json={'sentences':[{'trans':'T:'+q['q'][0]}]})
    p.route('https://kitobxon.alizairov23.workers.dev/**',server);p.route('https://translate.googleapis.com/**',google);p.route('https://api.mymemory.translated.net/**',lambda r:r.abort());p.route('https://www.gutenberg.org/**',lambda r:r.abort())
    c.add_init_script("if(!localStorage.kitobxonMe)localStorage.kitobxonMe=JSON.stringify({token:'t',user:{name:'A',uid:'u1',cat:true},literary:true})")
    bad=[]
    def need(ok,what):
        if not ok:bad.append(what)
    try:
        if catalog:
            p.goto(base+'#katalog');p.wait_for_selector('#kbody .kc',timeout=20000);p.fill('#kq',catalog);p.wait_for_timeout(1500);p.locator('#kbody .kc').first.click();p.click('#kd .ok')
        else:
            p.goto(base);p.wait_for_selector('input[type=file]',state='attached',timeout=15000)
            p.locator('input[type=file]').first.set_input_files({'name':'kitob.epub','mimeType':'application/epub+zip','buffer':data})
        try:p.wait_for_selector('#reader:not([hidden]) #book p, #reader:not([hidden]) #book div, #reader:not([hidden]) #book span, #reader:not([hidden]) #book br',state='attached',timeout=30000)
        except Exception:return ['ochilmadi: '+(p.inner_text('#msg') or 'xabar yo‘q')]
        p.wait_for_timeout(2500)
        lang=p.get_attribute('#book','lang');need(lang==want,f'til {lang}, kutilgan {want}');need(p.get_attribute('#book','dir')==('rtl' if want in('ar','fa') else 'ltr'),'yo‘nalish')
        txt=p.inner_text('#book');need('\ufffd' not in txt and not re.search('[ÐÑ]{2}',txt),'matn buzuq harflarda')
        # ekrandagi bir so'z
        find="""()=>{const w=document.createTreeWalker(document.querySelector('#book'),4);let n;const P=document.querySelector('#page').getBoundingClientRect();while(n=w.nextNode()){for(const m of n.data.matchAll(/[\\p{L}]{4,}/gu)){const r=document.createRange();r.setStart(n,m.index);r.setEnd(n,m.index+m[0].length);const q=r.getClientRects()[0];if(q&&q.top>P.top+60&&q.left>P.left+30&&q.right<P.right-30&&q.bottom<P.bottom-120)return[q.left+q.width/2,q.top+q.height/2,m[0]]}}}"""
        x,y,w=p.evaluate(find)
        if touch:
            p.touchscreen.tap(x,y);p.wait_for_timeout(1200);need(p.is_visible('#pad'),'so‘z oynasi ochilmadi');t=p.inner_text('#pad') if p.is_visible('#pad') else ''
            need('Tushuntir' in t,'oynada Tushuntir yo‘q');need('O‘qib ber' in t,'oynada O‘qib ber yo‘q');need('…' not in t,'so‘z oynasi to‘lmadi: '+t[:40].replace('\n',' '))
            if want!='uz':need('T:' in t or 'Adabiy' in t,'tarjima yo‘q')
            p.get_by_role('button',name='Tushuntir').first.click()
        else:
            p.mouse.move(x-3,y);p.mouse.move(x,y);p.wait_for_timeout(1200)
            if want!='uz':need(p.is_visible('#tip') and 'T:' in p.inner_text('#tip'),'so‘z tarjimasi yo‘q');need(re.search('T:|Adabiy',p.inner_text('#foot')),'gap tarjimasi yo‘q')
            p.mouse.click(x,y,click_count=2);p.wait_for_timeout(700);need(p.is_visible('#mk'),'belgilash paneli yo‘q')
            m=p.inner_text('#mk') if p.is_visible('#mk') else '';need('Tushuntir' in m,'Tushuntir yo‘q');need('O‘qib ber' in m,'O‘qib ber yo‘q')
            p.locator('#mk .ask').click()
        p.wait_for_timeout(1200);need(seen['explain'] and 'Ma’nosi shu' in p.inner_text('#exp'),'tushuntirish chiqmadi')
        if seen['explain']:need(seen['explain'][0].get('lang','en')==want,'tushuntirishga til: '+str(seen['explain'][0].get('lang')))
        if want!='uz':need(seen['sl']=={want},'Google tili '+str(seen['sl']));need(seen['translate'],'adabiy tarjima so‘ralmadi');need(all(d.get('lang','en')==want for d in seen['translate']),'adabiy tarjimaga til')
        p.keyboard.press('Escape')
        if not touch:
            p.mouse.click(x,y,click_count=2);p.wait_for_timeout(500);p.locator('#mk').get_by_text('Iqtibos').click();p.wait_for_timeout(1800);need(seen['marks'],'belgi saqlanmadi')
            p.keyboard.press('Escape');t0=p.inner_text('.pct');p.keyboard.press('PageDown');p.keyboard.press('PageDown');p.wait_for_timeout(500);need(p.evaluate("getComputedStyle(document.querySelector('#book')).transform")!='none','varaqlanmadi')
        # ovoz: cheksiz (shu qurilmadagi) ovoz hamma tilda taklif qilinsin
        need(p.evaluate("[...document.querySelectorAll('#voice option')].some(o=>/Sun’iy|Michael/.test(o.textContent))"),'cheksiz ovoz ro‘yxatda yo‘q')
        p.evaluate("document.querySelector('#rdb').click()")
        try:p.wait_for_selector('#tts',timeout=12000)
        except Exception:need(False,'o‘qib berish boshlanmadi: '+p.inner_text('#msg')[:90])
        need(seen['file'],'fayl hisobga yuborilmadi')
    except Exception as e:bad.append('sinov to‘xtadi: '+str(e).split('\n')[0][:160])
    finally:b.close()
    return bad+err
if __name__=='__main__':
    s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=ROOT));threading.Thread(target=s.serve_forever,daemon=True).start()
    base=f'http://localhost:{s.server_port}/index.html';only=sys.argv[1] if len(sys.argv)>1 else '';n=k=0
    jobs=[(a+(' [telefon]' if t else ''),d,w,t,None) for a,(d,w) in BOOKS.items() for t in((False,True) if a in('inglizcha','o‘zbekcha','arabcha','ruscha','forscha') else (False,))]
    jobs.append(('katalogdan inglizcha',BOOKS['inglizcha'][0],'en',False,'Pride and Prejudice'))
    with sync_playwright() as pw:
        for name,d,w,t,cat in jobs:
            if only not in name:continue
            r=run(pw,base,name,d,w,t,cat);n+=1;k+=not r;print(('OK    ' if not r else 'XATO  ')+name+(': '+'; '.join(r) if r else ''),flush=True)
    print(f'{k}/{n}');sys.exit(k<n)
