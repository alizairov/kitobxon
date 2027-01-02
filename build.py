s=open('src/index.html').read()
s=s.replace('<!--QANDAY-->',open('src/qanday.html').read().rstrip())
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
# Brauzerda o'qiydigan ovoz: ishchi oqim va onnxruntime alohida fayllar (tts/), faqat ovoz ishlatilganda yuklanadi. Model: voice/tts_pack.py
import json
ort='node_modules/onnxruntime-web/'
os.makedirs('tts/ort',exist_ok=True)
shutil.copyfile('src/tts-worker.js','tts/worker.js')
for f in ('ort.wasm.min.mjs','ort-wasm-simd-threaded.wasm'):shutil.copyfile(ort+'dist/'+f,'tts/ort/'+f)
j=open(ort+'dist/ort-wasm-simd-threaded.mjs').read();old='maximum:65536,shared:!0'
assert j.count(old)==1 # iPhone uchun xotira chegarasi ishchi oqimdan beriladi
open('tts/ort/ort-wasm-simd-threaded.mjs','w').write(j.replace(old,'maximum:globalThis.ortMaxPages||65536,shared:!0'))
info={'ort':json.load(open(ort+'package.json'))['version'],'wasm':os.path.getsize('tts/ort/ort-wasm-simd-threaded.wasm')}
assert s.count('/*ORT*/')==1
s=s.replace('/*ORT*/','const ORT='+json.dumps(info,separators=(',',':'))+';')
# Katalogdagi kitoblar soni (kirish tugmasi va til yorliqlarida ko'rinadi)
kn={'en':json.load(open('catalog/top.json'))['total'],'ar':len(json.load(open('catalog/ar.json'))['books']),'ru':len(json.load(open('catalog/ru.json'))['books'])}
assert s.count('/*KATN*/')==1
s=s.replace('/*KATN*/','const KAT_N='+json.dumps(kn,separators=(',',':'))+';')
import hashlib,re,glob
# Michael o'qib qo'ygan boblar ro'yxati: qolgan boblarda 404 so'rov ketmaydi, shu qurilmadagi ovoz darrov taklif qilinadi
json.dump(sorted(n for n in (os.path.basename(f)[:-5] for f in glob.glob('voice/michael/*.json')) if re.fullmatch('[0-9a-f]{16}',n)),open('voice/michael/index.json','w'),separators=(',',':'))
# CSP: sahifadagi o'z skriptlari xeshi bilan ruxsat etiladi, kitobdan kelgan hech qanday skript ishlamaydi
h=' '.join("'sha256-"+base64.b64encode(hashlib.sha256(m.encode()).digest()).decode()+"'" for m in re.findall(r'<script>(.*?)</script>',s,re.S))
csp=("default-src 'none'; script-src 'self' 'wasm-unsafe-eval' "+h+"; worker-src 'self' blob:; style-src 'unsafe-inline'; "
 "img-src 'self' blob: data: https://upload.wikimedia.org https://covers.openlibrary.org https://*.archive.org https://www.gutenberg.org https://downloads.hindawi.org https://api.bloomlibrary.org; font-src 'self' data:; media-src 'self' blob: data: https://alizairov.github.io; "
 "connect-src 'self' blob: data: https://wikisource.org https://ru.wikisource.org https://upload.wikimedia.org https://covers.openlibrary.org https://*.archive.org https://raw.githubusercontent.com https://bloom-parse-server-production.azurewebsites.net https://alizairov.github.io https://kitobxon.alizairov23.workers.dev https://translate.googleapis.com "
 "https://api.mymemory.translated.net https://generativelanguage.googleapis.com; base-uri 'none'; form-action 'none'; object-src 'none'; manifest-src 'self'")
assert s.count('<meta charset="utf-8">')==1
s=s.replace('<meta charset="utf-8">','<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="'+csp+'">')
open('index.html','w').write(s)
