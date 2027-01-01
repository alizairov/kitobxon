"""Kitob matnini ilovaning O'Z kodi bilan (headless Chrome) ajratib oladi, shuning uchun bob hashi va harf o'rinlari ilovadagi bilan aynan bir xil.
npm run build && python voice/dump_src.py books/farobi-madina.epub voice/src-ar/farobi.json 0,3   (oxirgisi: o'qitilmaydigan bo'limlar)"""
import sys, json, base64, threading, functools, http.server, os
from playwright.sync_api import sync_playwright
epub, out, skip = sys.argv[1], sys.argv[2], {int(x) for x in sys.argv[3].split(',') if x} if len(sys.argv) > 3 else set()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=root))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{srv.server_port}'
html = open(root + '/index.html').read(); i = html.rindex('</script>'); j = html.rindex('}', 0, i)
html = html[:j] + 'window.__ev=s=>eval(s);\n' + html[j:]  # faqat sinov uchun: blok ichidagi funksiyalarga yo'l
JS = '''(async data=>{
  const blob=new Blob([Uint8Array.from(atob(data),c=>c.charCodeAt(0))],{type:'application/epub+zip'});
  const b=await openEpub(blob);await start(b,{id:'dump',title:b.title,n:0,at:0});const ch=[];
  for(let n=0;n<b.spine.length;n++){await show(n);const p=packText();
    ch.push({n,hash:p.hash,letters:p.n,blocks:lines().map(x=>{const f=flat(x);return{tag:x.tagName,head:/^H[1-6]$/.test(x.tagName)?1:0,
      w:wordsOf(x).map(m=>{const nx=f.words.find(y=>y.i>m.i);return[packPos(x,m.i),f.s.slice(m.i,m.e),f.s.slice(m.e,nx?nx.i:f.s.length)]})}})})}
  return{lang:b.lang,title:b.title,chapters:ch}})'''
with sync_playwright() as p:
    br = p.chromium.launch(channel='chrome'); pg = br.new_page()
    pg.route(lambda u: not u.startswith(base), lambda r: r.abort())
    pg.route(base + '/index.html', lambda r: r.fulfill(body=html, content_type='text/html'))
    pg.goto(base + '/index.html'); pg.wait_for_timeout(1000)
    d = pg.evaluate('([js,data])=>window.__ev(js)(data)', [JS, base64.b64encode(open(epub, 'rb').read()).decode()])
    br.close()
d['chapters'] = [c for c in d['chapters'] if c['n'] not in skip and any(b['w'] for b in c['blocks'])]
for c in d['chapters']:
    o = [w[0] for b in c['blocks'] for w in b['w']]
    assert o == sorted(set(o)), f"bob {c['n']}: harf o'rinlari o'sish tartibida emas"
json.dump(d, open(out, 'w'), ensure_ascii=False, separators=(',', ':'))
print(d['lang'], len(d['chapters']), 'bob', sum(len(b['w']) for c in d['chapters'] for b in c['blocks']), "so'z")
