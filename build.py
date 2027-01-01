s=open('src/index.html').read()
for k,p in(('/*JSZIP*/','node_modules/jszip/dist/jszip.min.js'),('/*PURIFY*/','node_modules/dompurify/dist/purify.min.js')):
    j=open(p).read();assert '</script' not in j.lower();s=s.replace(k,j)
import base64,os,shutil
fc=''
for fam,name,f,st in (('literata','Literata Variable','literata-latin-wght-normal','normal'),('literata','Literata Variable','literata-latin-wght-italic','italic'),('figtree','Figtree Variable','figtree-latin-wght-normal','normal')):
    d=base64.b64encode(open(f'node_modules/@fontsource-variable/{fam}/files/{f}.woff2','rb').read()).decode()
    fc+=f"@font-face{{font-family:'{name}';font-style:{st};font-weight:300 900;src:url(data:font/woff2;base64,{d}) format('woff2')}}\n"
# Arabcha shrift index.html ichiga qo'shilmaydi: alohida fayl, faqat arabcha harf ko'rinsa yuklanadi.
# Literata va Figtree nomiga ham ulanadi (probelsiz diapazon), shunda muqova, ro'yxat va mundarijadagi arabcha ham shu harfda chiqadi.
os.makedirs('fonts',exist_ok=True)
shutil.copyfile('node_modules/@fontsource-variable/noto-naskh-arabic/files/noto-naskh-arabic-arabic-wght-normal.woff2','fonts/noto-naskh-arabic.woff2')
AR='U+600-6FF,U+750-77F,U+870-8FF,U+200C-200F,U+FB50-FDFF,U+FE70-FEFC'
# Vazn oralig'i lotin shriftniki bilan bir xil (300 900) bo'lishi shart, aks holda brauzer ikkalasini bitta shrift deb birlashtirmaydi.
for name,rng,st in (('Noto Naskh Arabic Variable','U+20,U+A0,'+AR,'normal'),('Literata Variable',AR,'normal'),('Literata Variable',AR,'italic'),('Figtree Variable',AR,'normal')):
    fc+=f"@font-face{{font-family:'{name}';font-style:{st};font-weight:300 900;font-display:swap;src:url(fonts/noto-naskh-arabic.woff2) format('woff2');unicode-range:{rng}}}\n"
s=s.replace('/*FONTS*/',fc)
open('index.html','w').write(s)
