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
# Snoskalar: (til, boblar tanasi, [(havola matni, izohda bo'lishi kerak, bo'lmasligi kerak)], izoh bo'lmasligi kerak bo'lgan havolalar soni)
AR1='<p>فأقسموا أمام المعبد وقضوا على الكميون<a id="r1" href="#n1">١</a> بالنفي الأبدي، وهنا أخذ الناس يتكلمون في السوق عن الحاكم<a id="r2" href="#n2">٢</a>.</p>'
NOTES={
 'arabcha, shu bobda':('ar',[AR1+'<p>'+T['ar'][0]*6+'</p><hr/><p><a id="n1" href="#r1">١ </a>اسم أسرة شريفة في أتينا.</p><p><a id="n2" href="#r2">٢ </a>هو صولون المشهور.</p>'],[('١','اسم أسرة شريفة في أتينا.','صولون'),('٢','صولون','أسرة')],2),
 'Gutenberg, alohida fayl':('en',['<h1>1</h1><p>The family of Alcmaeon<a id="FNanchor_1" href="c2.xhtml#Footnote_1" class="fnanchor">[1]</a> was exiled. '+T['en'][0]+' See page <a href="c2.xhtml#Page_7">7</a> and <a href="c2.xhtml#top">12</a>.</p>','<h1 id="top">Notes</h1><p id="Page_7">Seven words here.</p><div class="footnote"><p><a id="Footnote_1"></a><a href="c1.xhtml#FNanchor_1"><span class="label">[1]</span></a> A noble house of Athens.</p></div>'],[('[1]','A noble house of Athens.','[1]')],2),
 'bitta abzatsda ikki izoh':('en',['<p>'+T['en'][0]+'<a href="#a1"><sup>1</sup></a> Then the boy left<sup><a href="#a2">2</a></sup> the house.</p><div>'+'<a name="a1">1.</a> First note text.<br/><a name="a2">2.</a> Second note text.</div>'],[('1','First note text.','Second'),('2','Second note text.','First')],0),
 'epub3 aside':('en',['<p>'+T['en'][1]+' The word<a xmlns:epub="http://www.idpf.org/2007/ops" epub:type="noteref" href="#x">*</a> was old.</p><aside id="x"><p>An old word.</p><p>More on it. <a href="#y">↩</a></p></aside>'],[('*','An old word. More on it.','↩')],1),
 'raqam alohida katakda':('en',['<p>'+T['en'][1]+' The word<a href="#d1">1</a> was old.</p><dl><dt id="d1">1</dt><dd>Cell note text.</dd></dl>'],[('1','Cell note text.','zzz')],0),
 'o‘zbekcha':('uz',['<p>'+T['uz'][0]+' Mirshab<a href="#u1">1</a> keldi.</p><p>'+T['uz'][1]+'</p><p id="u1">1. Mirshab — tungi qorovul.</p>'],[('1','Mirshab — tungi qorovul.','zzz')],0),
}
def notes(pw,base,name,touch):
    lang,ch,want,plain=NOTES[name];data=epub(ch,lang,body=lambda c,i:c);bad=[]
    b=pw.chromium.launch(channel='chrome');c=b.new_context(service_workers='block',**(dict(viewport={'width':390,'height':780},has_touch=True,is_mobile=True) if touch else dict(viewport={'width':1280,'height':800})));p=c.new_page();p.on('pageerror',lambda e:bad.append('JS: '+str(e)[:200]))
    h={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*'};asked=[]
    def server(r):
        q=r.request;path=urllib.parse.urlparse(q.url).path
        if q.method=='OPTIONS':return r.fulfill(status=204,headers=h)
        if path=='/translate':l=q.post_data_json['list'];asked.extend(l);return r.fulfill(headers=h,json={'list':['UZ{'+x+'}' for x in l],'phrases':[[] for _ in l],'words':[[] for _ in l]})
        r.fulfill(headers=h,json={'user':{'name':'A','uid':'u1','cat':True},'literary':True} if path=='/me' else {'books':[]} if path in('/books','/library') else {'ok':1})
    def google(r):
        u=urllib.parse.urlparse(r.request.url)
        if u.path.endswith('/t'):return r.fulfill(headers=h,json=['UZ{'+x+'}' for x in urllib.parse.parse_qs(r.request.post_data)['q']])
        r.fulfill(headers=h,json={'sentences':[{'trans':'UZ{'+urllib.parse.parse_qs(u.query)['q'][0]+'}'}]})
    p.route('https://kitobxon.alizairov23.workers.dev/**',server);p.route('https://translate.googleapis.com/**',google);p.route('https://api.mymemory.translated.net/**',lambda r:r.abort())
    c.add_init_script("if(!localStorage.kitobxonMe)localStorage.kitobxonMe=JSON.stringify({token:'t',user:{name:'A',uid:'u1',cat:true},literary:true})")
    def need(ok,what):
        if not ok:bad.append(what)
    try:
        p.goto(base);p.wait_for_selector('input[type=file]',state='attached');p.locator('input[type=file]').first.set_input_files({'name':'k.epub','mimeType':'application/epub+zip','buffer':data})
        p.wait_for_selector('#reader:not([hidden]) #book p');p.wait_for_timeout(2500)
        got=p.eval_on_selector_all('#book .nref','l=>l.map(a=>[a.textContent,a.dataset.note])');need(len(got)==len(want),'izohlar: '+str(got)[:200])
        need(p.evaluate("document.querySelectorAll('#book [data-go]:not(.nref)').length")==plain,'oddiy havolalar soni')
        for (t,note,no),g in zip(want,got):need(g[0]==t and note in g[1] and no not in g[1],'izoh matni: '+str(g))
        for i,(t,note,no) in enumerate(want):
            a=p.locator('#book .nref').nth(i).bounding_box();x,y=a['x']+a['width']/2,a['y']+a['height']/2;at=p.evaluate("getComputedStyle(document.querySelector('#book')).transform")
            if touch:p.touchscreen.tap(x,y)
            else:
                p.mouse.move(x-2,y);p.mouse.move(x,y);p.wait_for_timeout(1000)
                if lang!='uz':need(note in p.inner_text('#tip'),'kursorda izoh yo‘q: '+p.inner_text('#tip')[:80])
                if os.environ.get('RASM'):p.screenshot(path=os.environ['RASM']+f'/{list(NOTES).index(name)}-{i}-kursor.png')
                p.mouse.click(x,y)
            p.wait_for_timeout(300)
            if not touch:p.mouse.move(x+1,y)
            p.wait_for_timeout(1000);e=p.inner_text('#exp') if p.is_visible('#exp') else '';need('Izoh' in e and note in e,'izoh oynasi: '+e[:80]);need(lang=='uz' or 'UZ{' in e,'izoh tarjimasi yo‘q')
            need(touch or not p.is_visible('#tip'),'karta ostida oyna qoldi')
            need(p.evaluate("getComputedStyle(document.querySelector('#book')).transform")==at,'sahifa o‘zgardi')
            if os.environ.get('RASM'):p.screenshot(path=os.environ['RASM']+f'/{list(NOTES).index(name)}-{i}-{"tel" if touch else "komp"}.png')
            p.locator('#exp header button').click(timeout=3000);p.wait_for_timeout(300)
        # izohli so'zning o'zi: raqam so'zga yopishmaydi
        q=p.evaluate("""()=>{const a=document.querySelector('#book .nref');let w=(a.closest('sup')||a).previousSibling;const s=w.data.trimEnd(),k=s.search(/\\p{L}+[.]?$/u),r=document.createRange();r.setStart(w,k);r.setEnd(w,k+2);const q=r.getBoundingClientRect();return[q.left+q.width/2,q.top+q.height/2]}""")
        if touch:
            p.touchscreen.tap(*q);p.wait_for_timeout(1300);e=p.inner_text('#pad');need(want[0][1] in e,'so‘z oynasida izoh yo‘q: '+e[:90])
            if os.environ.get('RASM'):p.screenshot(path=os.environ['RASM']+f'/{list(NOTES).index(name)}-soz.png')
        need(not [x for x in asked if re.search('[1-9١-٩*]',x) and not x[0].isdigit()],'gapda izoh raqami qoldi: '+str(asked)[:200])
    except Exception as e:bad.append('sinov to‘xtadi: '+str(e).split('\n')[0][:200])
    finally:b.close()
    return bad
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(s,*a):pass
RU_ROOT='Отцы и дети (Тургенев)'
def vikiteka(r): # soxta Vikiteka: mundarija sahifasi va uchta bob; parse so'rovida har "svp" bo'lagi abzaslarga aylanadi
    d=urllib.parse.parse_qs(r.request.post_data or '');h={'access-control-allow-origin':'*'};g=lambda k:d.get(k,[''])[0]
    head='{{Отексте\n| АВТОР = Иван Сергеевич Тургенев\n| НАЗВАНИЕ = Отцы и дети\n| ДРУГОЕ = {{Вложенный|шаблон}}\n| КАЧЕСТВО = 75%\n}}\n'
    pages={RU_ROOT:head+''.join('* [[%s/Глава %d|Глава %s]]\n'%(RU_ROOT,i,'I'*i) for i in(1,2,3))+'* [[/ДО|Дореформенная орфография]]\n\n== См. также ==\n* [[Базаров (Писарев)]]\n[[Категория:Романы]]\n[[en:Fathers and Sons]]'}
    for i in(1,2,3):pages['%s/Глава %d'%(RU_ROOT,i)]='<noinclude>\n'+head+'</noinclude>\n\n'+'\n\n'.join(T['ru']*12)+'\n\n[[Категория:Отцы и дети (Тургенев)| 0%d]]'%i
    if g('action')=='query':return r.fulfill(headers=h,json={'batchcomplete':True,'query':{'pages':[{'title':t,'revisions':[{'slots':{'main':{'content':pages[t]}}}]} for t in g('titles').split('|') if t in pages]}})
    if g('action')=='parse':
        parts=re.findall(r'<div class="svp">\n(.*?)\n</div>',g('text'),re.S)
        if any('Отексте' in x or 'Категория' in x or 'См. также' in x for x in parts):return r.fulfill(status=500,headers=h,body='sarlavha tozalanmagan')
        return r.fulfill(headers=h,json={'parse':{'text':''.join('<div class="svp">'+''.join('<p>%s</p>'%x for x in q.split('\n\n') if x.strip())+'</div>' for q in parts)}})
    return r.fulfill(status=400,headers=h,body='?')
def dbg(r):
    try:vikiteka(r)
    except Exception as e:
        import traceback;traceback.print_exc()
def run(pw,base,name,data,want,touch=False,catalog=None):
    err=[];con=[];seen={'sl':set(),'explain':[],'translate':[],'voice':[],'marks':[],'file':0}
    b=pw.chromium.launch(channel='chrome',args=['--autoplay-policy=no-user-gesture-required']);o=dict(viewport={'width':390,'height':780},has_touch=True,is_mobile=True) if touch else dict(viewport={'width':1280,'height':800})
    c=b.new_context(service_workers='block',**o);p=c.new_page();p.on('pageerror',lambda e:err.append('JS: '+str(e)[:200]));p.on('console',lambda m:m.type=='error' and 'accounts.google' not in (m.location or {}).get('url','') and con.append(m.text[:300]))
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
    p.route('https://kitobxon.alizairov23.workers.dev/**',server);p.route('https://translate.googleapis.com/**',google);p.route('https://api.mymemory.translated.net/**',lambda r:r.abort());p.route('https://www.gutenberg.org/**',lambda r:r.abort());p.route('https://ru.wikisource.org/**',lambda r:dbg(r))
    c.add_init_script("if(!localStorage.kitobxonMe)localStorage.kitobxonMe=JSON.stringify({token:'t',user:{name:'A',uid:'u1',cat:true},literary:true})")
    bad=[]
    def need(ok,what):
        if not ok:bad.append(what)
    try:
        if catalog:
            p.goto(base+'#katalog');p.wait_for_selector('#kbody .kc',timeout=20000)
            if want=='ru':p.click('#klang [data-l=ru]');p.wait_for_timeout(800);p.wait_for_selector('#kbody .kc',timeout=20000)
            p.fill('#kq',catalog);p.wait_for_timeout(1500);p.locator('#kbody .kc').first.click();p.click('#kd .ok')
        else:
            p.goto(base);p.wait_for_selector('input[type=file]',state='attached',timeout=15000)
            p.locator('input[type=file]').first.set_input_files({'name':'kitob.epub','mimeType':'application/epub+zip','buffer':data})
        try:p.wait_for_selector('#reader:not([hidden]) #book p, #reader:not([hidden]) #book div, #reader:not([hidden]) #book span, #reader:not([hidden]) #book br',state='attached',timeout=30000)
        except Exception:return ['ochilmadi: '+(p.inner_text('#msg') or (p.inner_text('#kd') if p.locator('#kd').count() else '') or 'xabar yo‘q')[:300].replace('\n',' | ')]+err+con[:3]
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
    jobs.append(('katalogdan ruscha (Vikiteka)',b'','ru',False,'Отцы и дети'));jobs.append(('katalogdan ruscha (Vikiteka) [telefon]',b'','ru',True,'Отцы и дети'))
    with sync_playwright() as pw:
        for name,d,w,t,cat in jobs:
            if only not in name:continue
            r=run(pw,base,name,d,w,t,cat);n+=1;k+=not r;print(('OK    ' if not r else 'XATO  ')+name+(': '+'; '.join(r) if r else ''),flush=True)
        for name in NOTES:
            for t in(False,True):
                if only not in 'snoska: '+name:continue
                r=notes(pw,base,name,t);n+=1;k+=not r;print(('OK    ' if not r else 'XATO  ')+'snoska: '+name+(' [telefon]' if t else '')+(': '+'; '.join(r) if r else ''),flush=True)
    print(f'{k}/{n}');sys.exit(k<n)
