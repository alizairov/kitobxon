"""Ruscha kitoblar muqovasi (catalog/ru-muqova.json): ochiq manbalardagi rasmlarga havola, rasmning o'zi saytda saqlanmaydi.
Manbalar, shu tartibda: 1) asarning Vikipediya maqolasidagi erkin rasm (Vikiombor: birinchi nashr muqovasi yoki titul beti) — Vikiteka sahifasi -> Vikidata -> Vikipediya;
2) Open Library muqovasi (nomi aynan mos kelgan ruscha nashr; faqat ro'yxat boshidagi OL_TOP ta kitob uchun); 3) Vikiteka sahifasining o'z rasmi.
Yozuv: sahifa nomi -> "w:<upload.wikimedia.org/wikipedia/ dan keyingi yo'l>" yoki "o:<Open Library muqova raqami>".
GitHub Actions'da ishlaydi (.github/workflows/muqova-ru.yml). Ishga tushirish: python3 tools/ru/muqova.py"""
import json, os, re, subprocess, sys, time, urllib.parse
D = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(D))
sys.path.insert(0, D)
import vikiteka as V
WS, WD, WP = 'https://ru.wikisource.org/w/api.php', 'https://www.wikidata.org/w/api.php', 'https://%s.wikipedia.org/w/api.php'
UP, OL_TOP, SIZE = 'https://upload.wikimedia.org/wikipedia/', 700, 330
BAD = re.compile(r'\.(djvu|pdf|svg)(/|$)|logo|icon|wikisource|nuvola|question|portrait|signature|autograph|подпись|портрет|museum|музе|музей|будинок|(?<!и)здани|\bдом\b|house.of|building|monument|памятник|memorial|мемориал|statue|могил|grave|tomb|церков|church|улиц|street|plaque|opera|stage|сцена', re.I)  # skan beti, belgi va muallif surati muqova emas
def call(api, params):
    time.sleep(1)  # Vikimedia tez-tez so'rovni cheklaydi
    return V.get(api, urllib.parse.urlencode({**params, 'format': 'json', 'formatversion': 2}).encode())  # maxlag berilmaydi: Vikidata doim kechikkan bo'ladi va so'rov rad etilaveradi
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
    s = p.get('thumbnail', {}).get('source', '').split('?')[0].replace('https://thumb.wikimedia.org/', 'https://upload.wikimedia.org/')  # yangi manzil; yo'l eskisida ham ochiladi
    return s[len(UP):] if s.startswith(UP) and not BAD.search(urllib.parse.unquote(s)) and p['thumbnail'].get('width', 0) >= 150 else ''
# qo'lda ko'rib, muqovaga yaramagan rasmlar (fayl nomi bo'lagi): muallif portretlari va boshqa narsaning surati
DENY = ('Nikolai_Semyonovich_Leskov_1892', 'Turgenev_1870s', 'Chekhov_by_serov', 'Korolenko_1887', 'Mayakovsky_and_Fedor_Tarasov', 'Engraving_Fonvizin1', 'M_K_Morozova', 'Ovchu_Pirim', 'RIAN_archive_855177', 'Emiliya,_Mikhail_Lermontov')
def fname(v):  # "w:commons/thumb/a/ab/Nom.jpg/330px-Nom.jpg" -> Nom.jpg
    p = urllib.parse.unquote(v[2:].split('?')[0]).split('/')
    return p[4] if p[1] == 'thumb' and len(p) > 4 else p[-1]
def clean(out):
    """yaroqsiz rasmlarni o'chiradi: nomi, DENY va Vikiombordagi turkumi/GPS belgisi bo'yicha"""
    for t in [t for t, v in out.items() if v[0] == 'w']:
        out[t] = out[t].split('?')[0]
        if BAD.search(fname(out[t])) or any(d in fname(out[t]) for d in DENY): print('  chiqdi (nomi)', t, fname(out[t])[:80], flush=True); del out[t]
    names = {fname(v) for t, v in out.items() if v[0] == 'w' and t not in CHECKED}; gone = set()
    for part in V.batches(sorted(names)):
        try: q = call('https://commons.wikimedia.org/w/api.php', {'action': 'query', 'titles': '|'.join('File:' + f for f in part), 'prop': 'imageinfo', 'iiprop': 'extmetadata', 'iiextmetadatafilter': 'Categories|GPSLatitude'}).get('query', {})
        except Exception as e: print('XATO commons', str(e)[:120], flush=True); continue
        back = {x['to']: x['from'] for x in q.get('normalized', [])}
        for p in q.get('pages', []):
            i = (p.get('imageinfo') or [{}])[0]; cats = str((i.get('extmetadata') or {}).get('Categories', {}).get('value', ''))
            if V.is_place(i) or re.search(r'portrait (paint|photo)|portraits of', cats, re.I): gone.add(back.get(p['title'], p['title'])[5:].replace(' ', '_'))
    for t in [t for t, v in out.items() if v[0] == 'w' and fname(v) in gone]: print('  chiqdi (turkumi)', t, fname(out[t])[:80], flush=True); del out[t]
    CHECKED.update(out)
CHECKED = set()
norm = lambda t: re.sub(r'[^a-zа-я0-9]+', ' ', t.lower().replace('ё', 'е')).strip()
def stage(books, out, with_ol):
    """bir bo'lak kitob uchun muqova qidiradi, topilganini out ga yozadi"""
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
    for t in ids:
        if t in art: out[t] = 'w:' + art[t]
    for t in ids:  # Vikiteka sahifasidagi rasm
        if t not in out:
            x = thumb(ws.get(t, {})) or thumb(ws.get(base[t], {}))
            if x: out[t] = 'w:' + x
    ol = 0
    for b in books if with_ol else []:  # Open Library: faqat ro'yxat boshidagi, rasmi yo'q kitoblar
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
    if with_ol: print('Open Library:', sum(v[0] == 'o' for v in out.values()), '/', ol, flush=True)
def save(out, note):  # har bo'lakdan keyin saqlanadi va (Actions'da) shu tarmoqqa chiqariladi: sayt bosqichma-bosqich yangilanadi
    f = os.path.join(ROOT, 'catalog', 'ru-muqova.json')
    open(f, 'w', encoding='utf-8').write(json.dumps({'v': 1, 'c': out}, ensure_ascii=False, separators=(',', ':')))
    print('SAQLANDI:', len(out), 'ta muqova;', note, flush=True)
    if not os.environ.get('GITHUB_ACTIONS'): return
    sh = lambda c: subprocess.run(c, shell=True, cwd=ROOT).returncode
    sh('git config user.name Claude && git config user.email noreply@anthropic.com && git add catalog/ru-muqova.json')
    if sh('git diff --cached --quiet') == 0: return
    sh('git commit -qm "Ruscha kitoblar muqovasi: %d ta"' % len(out))
    for i in range(5):
        if sh('git pull -q --rebase && git push -q') == 0: break
        time.sleep(7 * (i + 1))
    if os.environ.get('GITHUB_REF_NAME') == 'main': sh('gh api -X POST "repos/$GITHUB_REPOSITORY/pages/builds" >/dev/null || echo "::warning::Sayt qayta chiqarilmadi"')
def main():
    books = json.load(open(os.path.join(ROOT, 'catalog', 'ru.json'), encoding='utf-8'))['books']
    f = os.path.join(ROOT, 'catalog', 'ru-muqova.json')
    out = json.load(open(f, encoding='utf-8'))['c'] if os.path.exists(f) else {}
    have = {b[0][9:] for b in books}; out = {t: v for t, v in out.items() if t in have}
    clean(out); save(out, 'eskilari tekshirildi')
    a = 0
    for n, size in enumerate((300, 1200, 3000, 5000, 10 ** 6)):  # boshidagi (eng ommabop) kitoblar oldin
        part = [b for b in books[a:a + size] if b[0][9:] not in out]; a += size
        if not part: continue
        stage(part, out, n < 2); clean(out)
        save(out, f'{min(a, len(books))}/{len(books)} kitob ko‘rildi; birinchi 100 tadan {sum(b[0][9:] in out for b in books[:100])} tasida bor')
        if a >= len(books): break
    for b in books[:40]: print(' ', b[0][9:], '->', out.get(b[0][9:], '—')[:110])
if __name__ == '__main__': main()
