"""Ruscha kitoblar muqovasi (catalog/ru-muqova.json): ochiq manbalardagi rasmlarga havola, rasmning o'zi saytda saqlanmaydi.
Manbalar, shu tartibda: 1) asarning Vikipediya maqolasidagi erkin rasm (Vikiombor: birinchi nashr muqovasi yoki titul beti) — Vikiteka sahifasi -> Vikidata -> Vikipediya;
2) Open Library muqovasi (nomi aynan mos kelgan ruscha nashr; faqat ro'yxat boshidagi OL_TOP ta kitob uchun); 3) Vikiteka sahifasining o'z rasmi.
Yozuv: sahifa nomi -> "w:<upload.wikimedia.org/wikipedia/ dan keyingi yo'l>" yoki "o:<Open Library muqova raqami>".
GitHub Actions'da ishlaydi (.github/workflows/muqova-ru.yml). Ishga tushirish: python3 tools/ru/muqova.py"""
import json, os, re, sys, time, urllib.parse
D = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(D))
sys.path.insert(0, D)
import vikiteka as V
WS, WD, WP = 'https://ru.wikisource.org/w/api.php', 'https://www.wikidata.org/w/api.php', 'https://%s.wikipedia.org/w/api.php'
UP, OL_TOP, SIZE = 'https://upload.wikimedia.org/wikipedia/', 700, 330
BAD = re.compile(r'\.(djvu|pdf|svg)(/|$)|logo|icon|wikisource|nuvola|question|portrait|signature|autograph|подпись|портрет', re.I)  # skan beti, belgi va muallif surati muqova emas
def call(api, params):
    time.sleep(.05)
    return V.get(api, urllib.parse.urlencode({**params, 'format': 'json', 'formatversion': 2, 'maxlag': 5}).encode())
def pages(api, titles, params):
    """nom -> sahifa (yo'naltirish va nom me'yorlanishi hisobga olinadi); 50 tadan"""
    out = {}
    for n, part in enumerate(V.batches(titles)):
        got, to, cont = {}, {}, {}
        try:
            while True:
                r = call(api, {'action': 'query', 'titles': '|'.join(part), 'redirects': 1, **params, **cont}); q = r.get('query', {})
                for k in ('normalized', 'redirects'):
                    for x in q.get(k, []): to[x['from']] = x['to']
                for p in q.get('pages', []): got.setdefault(p['title'], {}).update(p)
                cont = r.get('continue')
                if not cont: break
        except Exception as e:
            print('XATO', api[8:30], part[0], str(e)[:120], flush=True)
        for t in part:
            x = t
            for _ in range(4): x = to.get(x, x)
            if x in got: out[t] = got[x]
        if n % 40 == 39: print(f'  {api[8:24]} {(n + 1) * 50}/{len(titles)}', flush=True)
    return out
def thumb(p):  # sahifaning erkin rasmi: havola yo'li yoki ''
    s = p.get('thumbnail', {}).get('source', '')
    return s[len(UP):] if s.startswith(UP) and not BAD.search(urllib.parse.unquote(s)) and p['thumbnail'].get('width', 0) >= 150 else ''
norm = lambda t: re.sub(r'[^a-zа-я0-9]+', ' ', t.lower().replace('ё', 'е')).strip()
def main():
    books = json.load(open(os.path.join(ROOT, 'catalog', 'ru.json'), encoding='utf-8'))['books']
    ids = [b[0][9:] for b in books]; base = {t: t.split('/')[0] for t in ids}
    ws = pages(WS, sorted(set(ids) | set(base.values())), {'prop': 'pageimages|pageprops', 'piprop': 'thumbnail', 'pithumbsize': SIZE, 'pilimit': 50, 'ppprop': 'wikibase_item'})
    item = {t: (ws.get(t, {}).get('pageprops', {}).get('wikibase_item') or ws.get(base[t], {}).get('pageprops', {}).get('wikibase_item') or '') for t in ids}
    print('Vikiteka rasmi bor:', sum(bool(thumb(p)) for p in ws.values()), '; Vikidata yozuvi bor:', sum(bool(v) for v in item.values()), flush=True)
    ent = {}
    def entities(qs):
        for part in V.batches(sorted(q for q in set(qs) if q and q not in ent)):
            try: ent.update(call(WD, {'action': 'wbgetentities', 'ids': '|'.join(part), 'props': 'sitelinks|claims'}).get('entities', {}))
            except Exception as e: print('XATO vikidata', part[0], str(e)[:120], flush=True)
    entities(item.values())
    work = {}  # nashr yozuvi -> asar yozuvi (P629)
    for q, e in ent.items():
        try: work[q] = e['claims']['P629'][0]['mainsnak']['datavalue']['value']['id']
        except (KeyError, IndexError, TypeError): pass
    entities(work.values())
    def link(q, wiki):
        for x in (q, work.get(q)):
            s = ent.get(x, {}).get('sitelinks', {}).get(wiki, {}).get('title') if x else None
            if s: return s
    art = {}
    for lang in ('ru', 'en'):
        want = {t: link(item[t], lang + 'wiki') for t in ids if item[t]}
        got = pages(WP % lang, sorted({a for a in want.values() if a}), {'prop': 'pageimages', 'piprop': 'thumbnail', 'pithumbsize': SIZE, 'pilimit': 50})
        for t, a in want.items():
            if a and t not in art and a in got and thumb(got[a]): art[t] = thumb(got[a])
    print('Vikipediya rasmi:', len(art), flush=True)
    out = {t: 'w:' + art[t] for t in ids if t in art}
    ol = 0
    for b in books[:OL_TOP * 3]:  # ro'yxat boshidan, rasmi yo'qlari
        t = b[0][9:]
        if t in out or ol >= OL_TOP or not b[2]: continue
        ol += 1; sur = norm(b[2].split(',')[0]).split(' ')[-1]
        try:
            r = V.get('https://openlibrary.org/search.json?' + urllib.parse.urlencode({'title': b[1], 'fields': 'cover_i,title,author_name,language', 'limit': 8})); time.sleep(.6)
        except Exception as e:
            print('XATO openlibrary', b[1], str(e)[:100], flush=True); continue
        for d in r.get('docs', []):
            if d.get('cover_i') and norm(d.get('title', '')) == norm(b[1]) and (any(sur in norm(a) for a in d.get('author_name', [])) or 'rus' in d.get('language', [])):
                out[t] = 'o:%d' % d['cover_i']; break
    print('Open Library:', sum(v[0] == 'o' for v in out.values()), '/', ol, flush=True)
    for t in ids:  # oxirgi manba: Vikiteka sahifasidagi rasm
        if t not in out:
            x = thumb(ws.get(t, {})) or thumb(ws.get(base[t], {}))
            if x: out[t] = 'w:' + x
    with open(os.path.join(ROOT, 'catalog', 'ru-muqova.json'), 'w', encoding='utf-8') as f:
        f.write(json.dumps({'v': 1, 'c': out}, ensure_ascii=False, separators=(',', ':')))
    print(len(out), 'ta kitobga muqova topildi,', len(ids), 'tadan; birinchi 100 tadan', sum(t in out for t in ids[:100]))
    for t in ids[:40]: print(' ', t, '->', out.get(t, '—')[:110])
if __name__ == '__main__': main()
