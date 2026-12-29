s=open('src/index.html').read()
for k,p in(('/*JSZIP*/','node_modules/jszip/dist/jszip.min.js'),('/*PURIFY*/','node_modules/dompurify/dist/purify.min.js')):
    j=open(p).read();assert '</script' not in j.lower();s=s.replace(k,j)
import base64
fc=''
for fam,name,f,st in (('literata','Literata Variable','literata-latin-wght-normal','normal'),('literata','Literata Variable','literata-latin-wght-italic','italic'),('figtree','Figtree Variable','figtree-latin-wght-normal','normal')):
    d=base64.b64encode(open(f'node_modules/@fontsource-variable/{fam}/files/{f}.woff2','rb').read()).decode()
    fc+=f"@font-face{{font-family:'{name}';font-style:{st};font-weight:300 900;src:url(data:font/woff2;base64,{d}) format('woff2')}}\n"
s=s.replace('/*FONTS*/',fc)
open('index.html','w').write(s)
