"""Muallif suratlari (catalog/muallif.json): o'z muqovasi topilmagan kitobga muallifning Vikiombordagi surati qo'yiladi. Saytda faqat havola saqlanadi.
Muallif Vikipediya sahifasi yoki Vikidata yozuvi orqali topiladi; adashmaslik uchun: odam bo'lishi, ijodkor/olim bo'lishi, surati borligi shart,
arab mumtoz mualliflarida vafot yili (OpenITI raqamidagi hijriy yil) ham mos kelishi kerak. Yozuv: {"ru":{muallif:yo'l},"ar":{…},"uz":{…}},
yo'l upload.wikimedia.org/wikipedia/ dan keyingi qism. GitHub Actions'da ishlaydi (.github/workflows/muallif.yml). Ishga tushirish: python3 tools/muallif.py"""
import collections, json, os, re, subprocess, sys, time, urllib.parse
D = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(D)
sys.path.insert(0, os.path.join(D, 'ru'))
import vikiteka as V
WD, WP = 'https://www.wikidata.org/w/api.php', 'https://%s.wikipedia.org/w/api.php'
COMMONS, MUL = 'https://commons.wikimedia.org/w/api.php', 'https://wikisource.org/w/api.php'
UP, SIZE, CHUNK = 'https://upload.wikimedia.org/wikipedia/', 330, 200
F = os.path.join(ROOT, 'catalog', 'muallif.json')
BAD = re.compile(r'\.(svg|pdf|djvu|tiff?)(/|$)|signature|autograph|подпись|grave|могил|tomb|مقبرة|ضريح|قبر|توقيع', re.I)
# yozuvchi, shoir, romannavis, dramaturg, faylasuf, tarixchi, jurnalist, tarjimon, bolalar yozuvchisi, esseist, ssenariynavis, olim, ilohiyotshunos, ulamo, faqih, muhaddis, mutafakkir, tanqidchi
JOBS = {'Q36180','Q49757','Q6625963','Q214917','Q4964182','Q201788','Q1930187','Q333634','Q4853732','Q11774202','Q28389','Q901','Q1234713','Q125482','Q2478141','Q1999841','Q15980158','Q4263842'}
WORDS = re.compile(r'писател|поэт|драматург|философ|историк|учён|учен|критик|публицист|переводчик|сказочник|романист|богослов|прозаик|writer|poet|author|historian|philosopher|scholar|theologian|jurist|شاعر|كاتب|أديب|مؤرخ|فيلسوف|عالم|فقيه|محدث|مفسر|إمام|yozuvchi|shoir|adib|olim', re.I)
def upload(u):  # kichik rasmlar endi thumb.wikimedia.org dan ham beriladi; o'sha yo'l upload.wikimedia.org da ham ochiladi (sayt CSP'si shuni biladi)
    return u.split('?')[0].replace('https://thumb.wikimedia.org/', 'https://upload.wikimedia.org/')
def call(api, params):
    time.sleep(1)
    return V.get(api, urllib.parse.urlencode({**params, 'format': 'json', 'formatversion': 2}).encode())
def norm(t): return re.sub(r'[\W_]+', ' ', re.sub(r'[\u064B-\u065F\u0670]', '', t.lower().replace('ё', 'е'))).strip()
def titles(wiki, names):
    """nom -> Vikidata raqami: aynan shu nomli (yoki undan yo'naltirilgan) sahifa"""
    out = {}
    for part in V.batches(names):
        to, got, cont = {}, {}, {}
        try:
            while True:
                r = call(WP % wiki, {'action': 'query', 'titles': '|'.join(part), 'redirects': 1, 'prop': 'pageprops', 'ppprop': 'wikibase_item', **cont}); q = r.get('query', {})
                for k in ('normalized', 'redirects'):
                    for x in q.get(k, []): to[x['from']] = x['to']
                for p in q.get('pages', []): got.setdefault(p['title'], {}).update(p)
                cont = r.get('continue')
                if not cont: break
        except Exception as e:
            print('XATO', wiki, part[0], str(e)[:120], flush=True)
        for t in part:
            x = t
            for _ in range(4): x = to.get(x, x)
            i = got.get(x, {}).get('pageprops', {}).get('wikibase_item')
            if i: out[t] = i
    return out
def entities(qs):
    out = {}
    for part in V.batches(sorted(set(qs))):
        try: out.update(call(WD, {'action': 'wbgetentities', 'ids': '|'.join(part), 'props': 'claims|descriptions', 'languages': 'ru|en|ar|uz'}).get('entities', {}))
        except Exception as e: print('XATO vikidata', part[0], str(e)[:120], flush=True)
    return out
def values(e, p):
    for c in e.get('claims', {}).get(p, []):
        try: yield c['mainsnak']['datavalue']['value']
        except (KeyError, TypeError): pass
def photo(e, ah=0):
    """mos odam bo'lsa, surat fayli nomi"""
    if not any(v.get('id') == 'Q5' for v in values(e, 'P31')): return ''
    if not (any(v.get('id') in JOBS for v in values(e, 'P106')) or WORDS.search(' '.join(d.get('value', '') for d in e.get('descriptions', {}).values()))): return ''
    if ah:
        years = [int(m[1]) for v in values(e, 'P570') for m in [re.match(r'\+0*(\d+)-', v.get('time', ''))] if m]
        if not any(abs((y - 622) * 33 / 32 - ah) <= 4 for y in years): return ''
    return next((f for f in values(e, 'P18') if isinstance(f, str) and not BAD.search(f)), '')
def thumbs(files):
    """fayl nomi -> upload.wikimedia.org dagi kichik nusxa yo'li"""
    out = {}
    for part in V.batches(sorted(set(files))):
        try: q = call(COMMONS, {'action': 'query', 'titles': '|'.join('File:' + f for f in part), 'prop': 'imageinfo', 'iiprop': 'url', 'iiurlwidth': SIZE}).get('query', {})
        except Exception as e: print('XATO commons', part[0], str(e)[:120], flush=True); continue
        back = {x['to']: x['from'] for x in q.get('normalized', [])}
        for p in q.get('pages', []):
            u = upload((p.get('imageinfo') or [{}])[0].get('thumburl', ''))
            if u.startswith(UP): out[back.get(p['title'], p['title'])[5:]] = u[len(UP):]
    return out
def resolve(names, wikis, lang, years, known=None):
    """names bo'lagi uchun muallif -> surat yo'li"""
    found = {}
    def take(cand):  # nom -> Vikidata raqami
        ent = entities(cand.values())
        for n, q in cand.items():
            f = photo(ent.get(q, {}), years.get(n, 0))
            if f: found[n] = f
    if known: take({n: known[n] for n in names if n in known})
    for wiki in wikis:
        take(titles(wiki, [n for n in names if n not in found]))
    # Vikidata qidiruvi: faqat to'liq ism (yoki vafot yili bilan tekshiriladigan nom), nomi yoki taxallusi aynan mos kelsa
    cand = {}
    for n in names:
        if n in found or not (len(n.split()) > 1 or years.get(n)): continue
        try: r = call(WD, {'action': 'wbsearchentities', 'search': n, 'language': lang, 'uselang': lang, 'type': 'item', 'limit': 5})
        except Exception as e: print('XATO qidiruv', n, str(e)[:100], flush=True); continue
        cand[n] = [x['id'] for x in r.get('search', []) if norm(x.get('match', {}).get('text', '')) == norm(n)]
    ent = entities(q for l in cand.values() for q in l)
    for n, l in cand.items():
        ok = [f for f in (photo(ent.get(q, {}), years.get(n, 0)) for q in l) if f]
        if len(ok) == 1: found[n] = ok[0]  # ikki kishi mos kelsa, qaysiligi noma'lum
    t = thumbs(found.values())
    return {n: t[f] for n, f in found.items() if f in t}
def catalog(name): return json.load(open(os.path.join(ROOT, 'catalog', name), encoding='utf-8'))['books']
def authors_ru():
    c = collections.Counter(b[2] for b in catalog('ru.json') if b[2])
    return [a for a, _ in c.most_common()], {}, None  # ko'p kitobli mualliflar oldin
def authors_ar():
    c, years = collections.Counter(), {}
    for b in catalog('ar.json'):
        m = re.match(r'openiti:(\d{4})', b[0])
        if b[0].startswith('hindawi:') or not b[2]: continue  # Hindawi muqovalari bor
        c[b[2]] += 1
        if m and int(m[1]): years.setdefault(b[2], int(m[1]))
    return [a for a, _ in c.most_common()], years, None
def authors_uz():
    """o'zbekcha ro'yxat brauzerda yig'iladi (uzMake): mualliflar shu yerdagi kabi olinadi"""
    ap, cont = [], {}
    while True:
        r = call(MUL, {'action': 'query', 'generator': 'categorymembers', 'gcmtitle': 'Category:O‘zbek', 'gcmlimit': 500, **cont})
        ap += [p['title'] for p in r.get('query', {}).get('pages', []) if p['title'].startswith('Author:')]
        cont = r.get('continue')
        if not cont: break
    names, known = [], {}
    field = lambda w, k: re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', (re.search(r'\|\s*' + k + r'\s*=[ \t]*([^\n|]*)', w) or [0, ''])[1]).strip()
    for part in V.batches(ap):
        r = call(MUL, {'action': 'query', 'titles': '|'.join(part), 'prop': 'revisions|pageprops', 'rvprop': 'content', 'rvslots': 'main', 'ppprop': 'wikibase_item'})
        for p in r.get('query', {}).get('pages', []):
            if not p.get('revisions'): continue
            w = p['revisions'][0]['slots']['main']['content']
            n = (field(w, 'firstname') + ' ' + field(w, 'lastname')).strip() or p['title'][7:]
            names.append(n)
            if p.get('pageprops', {}).get('wikibase_item'): known[n] = p['pageprops']['wikibase_item']
    return names, {}, known
def save(out, note):  # har bo'lakdan keyin saqlanadi va (Actions'da) chiqariladi
    open(F, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    print('SAQLANDI:', note, flush=True)
    if not os.environ.get('GITHUB_ACTIONS'): return
    sh = lambda c: subprocess.run(c, shell=True, cwd=ROOT).returncode
    sh('git config user.name Claude && git config user.email noreply@anthropic.com && git add catalog/muallif.json')
    if sh('git diff --cached --quiet') == 0: return
    sh('git commit -qm "Muallif suratlari: %s"' % ', '.join(f'{k} {len(v)}' for k, v in out.items() if k != 'v'))
    for i in range(6):
        if sh('git pull -q --rebase && git push -q') == 0: break
        time.sleep(7 * (i + 1))
    if os.environ.get('GITHUB_REF_NAME') == 'main': sh('gh api -X POST "repos/$GITHUB_REPOSITORY/pages/builds" >/dev/null || echo "::warning::Sayt qayta chiqarilmadi"')
def main():
    out = json.load(open(F, encoding='utf-8')) if os.path.exists(F) else {'v': 1}
    # tartib: o'zbekcha, arabcha, ruscha
    for lang, load, wikis in (('uz', authors_uz, ['uz']), ('ar', authors_ar, ['ar']), ('ru', authors_ru, ['ru'])):
        try: names, years, known = load()
        except Exception as e: print('XATO ro‘yxat', lang, str(e)[:200], flush=True); continue
        got = out.setdefault(lang, {}); todo = [n for n in dict.fromkeys(names) if n not in got]
        print(lang, ':', len(names), 'muallif,', len(todo), 'tasi qidiriladi', flush=True)
        for i in range(0, len(todo), CHUNK):
            part = [n for n in todo[i:i + CHUNK] if not re.search(r'[|#<>\[\]{}]', n)]
            got.update(resolve(part, wikis, lang, years, known))
            save(out, f'{lang} {min(i + CHUNK, len(todo))}/{len(todo)}, surati bor: {len(got)}')
        for n in names[:25]: print('  ', n, '->', got.get(n, '—')[:90])
if __name__ == '__main__': main()
