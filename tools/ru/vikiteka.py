"""Ruscha asarlar ro'yxati (to'liq matnsiz): ru.wikisource'dan metama'lumot yig'ib, tools/ru/vikiteka.tsv yozadi.
GitHub Actions'da ishlaydi (.github/workflows/katalog-ru.yml). Kitoblarni keyin alohida skript shu TSV'dan tanlaydi.
Bosqichlar: janr turkumlari -> mualliflar -> oylik o'qilishlar -> ko'p qismli asar va nashrlar ro'yxati -> matn namunasi (o'qish darajasi).
Sinov (tarmoqsiz): python3 tools/ru/sinov.py. Tez tekshiruv: RU_LIMIT=60 (har turkumdan shuncha a'zo, chuqurlik 1)."""
import collections, datetime, http.client, json, os, random, re, time, urllib.error, urllib.parse, urllib.request
D = os.path.dirname(os.path.abspath(__file__))
TSV = os.path.join(D, 'vikiteka.tsv')
API = 'https://ru.wikisource.org/w/api.php'
VIEWS = 'https://wikimedia.org/api/rest_v1/metrics/pageviews/top/ru.wikisource/all-access/%04d/%02d/all-days'
UA = 'Sarvaraq/1.0 (https://sarvaraq.uz; katalog) python-urllib'
LIMIT = int(os.environ.get('RU_LIMIT') or 0)
DEPTH = 1 if LIMIT else 3
PAUSE, DEADLINE, SMALL, START = 0.05, 4.5 * 3600, 40000, time.time()
COLS = ['title', 'bytes', 'parts', 'kind', 'genres', 'author', 'translator', 'year', 'quality', 'ru', 'lib', 'ed', 'views', 'asl', 'asw', 'yat', 'first']
CAT = 'Категория:'
GENRES = {'novel': ['Романы', 'Эпистолярные романы', 'Исторические романы'], 'povest': ['Повести'], 'story': ['Рассказы', 'Новеллы'],
          'drama': ['Пьесы', 'Комедии', 'Трагедии', 'Драматургия'], 'poem': ['Поэмы', 'Романы в стихах'], 'tale': ['Сказки'],
          'kids': ['Детская литература'], 'scifi': ['Фантастика', 'Научная фантастика'], 'memoir': ['Мемуары', 'Автобиографии', 'Дневники'],
          'philosophy': ['Философия'], 'travel': ['Путешествия'], 'essay': ['Эссе', 'Публицистика']}
AUTHOR_MAIN = ('Проза', 'Поэзия', 'Драматургия')
AUTHOR_WORDS = AUTHOR_MAIN + ('Романы', 'Повести', 'Рассказы', 'Новеллы', 'Пьесы', 'Комедии', 'Трагедии', 'Поэмы', 'Стихотворения', 'Сказки', 'Басни',
                              'Публицистика', 'Критика', 'Письма', 'Мемуары', 'Дневники', 'Эссе', 'Статьи', 'Философия', 'Переводы')
VOWELS = set('аеёиоуыэюяѣіѵ')
WORD = re.compile(r'[а-яёА-ЯЁѣѢіІѳѲѵѴ-]+')
ALT = re.compile(r'^(ДО|СО|ВТ|Версия \d+|.*\((ДО|СО|ВТ)\))$')  # asarning boshqa nashri: hajmga qo'shilmaydi

# ---------- tarmoqsiz sof funksiyalar ----------

def is_do(title):  # eski imlo (inqilobgacha) nashri
    return '(ДО)' in title or ' ДО)' in title or 'ДО' in title.split('/')[1:]

def is_alt(root, title):  # root ostidagi muqobil nashr sahifasi
    return is_do(title) or bool(ALT.match(title[len(root) + 1:].split('/')[0]))

def fields(cats):
    """Sahifa turkumlaridan belgilar. cats: 'Категория:' bilan yoki usiz"""
    names = sorted({c.removeprefix(CAT) for c in cats})
    quality = next((int(n[:-1]) for n in names if n in ('00%', '25%', '50%', '75%', '100%')), '')
    year = next((m.group(1) for m in (re.fullmatch(r'Литература (\d{4}) года', n) for n in names) if m), '')
    authors = []
    for n in names:
        word, _, tail = n.partition(' ')
        # ism bosh harf bilan boshlanadi ("Романы в стихах" kabi janr turkumlari tushib qoladi)
        if word in AUTHOR_WORDS and tail[:1].isupper() and ' по ' not in n: authors.append(n)
    authors.sort(key=lambda n: n.split()[0] not in AUTHOR_MAIN)
    return {'quality': quality, 'year': year,
            'ru': int(any(n.startswith(('Русская проза', 'Русская поэзия', 'Русская драматургия')) for n in names)),
            'lib': int('Импорт/lib.ru' in names), 'ed': int('Тексты редакций' in names), 'list': int('Списки редакций' in names),
            'authors': authors}

def norm(s):
    return s.lower().replace('ё', 'е').strip(',.')

def alike(a, b):
    a, b, n = norm(a), norm(b), 0
    while n < min(len(a), len(b)) and a[n] == b[n]: n += 1
    return n >= max(2, min(len(a), len(b)) - 3)

def nominative(tail, parents):
    """Qaratqich kelishigidagi ism (tail) uchun ota turkumlar ichidan bosh kelishigidagisini topadi"""
    words, loose = tail.split(), ''
    for p in parents:
        other = p.split()
        if len(other) != len(words) or not words: continue
        bad = [(a, b) for a, b in zip(words, other) if not alike(a, b)]
        if not bad: return p
        # Льва/Лев kabi: bitta so'zdan boshqasi mos, unda esa birinchi harf bir xil
        if not loose and len(bad) == 1 and len(words) > 1 and norm(bad[0][0])[:1] == norm(bad[0][1])[:1]: loose = p
    return loose

def author_of(authors, parents):
    """authors: fields()['authors']; parents: turkum nomi -> ota turkumlar. Tarjimonning "Переводы" turkumi muallif emas"""
    for n in authors:
        word, _, tail = n.partition(' ')
        if word == 'Переводы': continue
        a = nominative(tail, parents.get(n, []))
        if a: return a
    return ''

def translated(title):
    p = re.findall(r'\(([^()]*)\)', title.split('/')[0])
    return int(bool(p) and ';' in p[-1])

def strip_header(text):  # {{Отексте ...}} qavslar muvozanati bo'yicha olib tashlanadi
    m = re.search(r'\{\{\s*[Оо]тексте', text)
    if not m: return text
    depth = 0
    for b in re.finditer(r'\{\{|\}\}', text[m.start():]):
        depth += 1 if b.group() == '{{' else -1
        if not depth: return text[:m.start()] + text[m.start() + b.end():]
    return text

def body(text):
    text = strip_header(re.sub(r'<!--.*?-->', '', text, flags=re.S))
    text = re.split(r'==+\s*См\.\s*также\s*==+', text)[0]
    text = re.sub(r'</?(noinclude|includeonly|onlyinclude)[^>]*>', '', text)
    return re.sub(r'\[\[\s*(?:Категория|Category|[a-z]{2,3}(?:-[a-z]+)?)\s*:[^\]]*\]\]', '', text)

def sub_links(title, text):  # o'z ost sahifalariga havolalar, tartibi bilan, takrorsiz
    out = {}
    for t in re.findall(r'\[\[([^\]\[|#\n]+)', text):
        t = ' '.join(t.replace('_', ' ').split()).rstrip('/')
        if t.startswith('/'): t = title + t
        if t.startswith(title + '/') and not is_do(t): out[t] = 1
    return list(out)

def prose_len(text):  # havola, shablon va belgilashsiz qolgan matn uzunligi
    text = re.sub(r'\[\[[^\]]*\]\]', '', text)
    n = 1
    while n: text, n = re.subn(r'\{\{[^{}]*\}\}', '', text)
    text = re.sub(r'<[^>]*>|^\s*(\{\||\|[-}+]?|!)[^\n]*?(\||$)|^=+.*?=+\s*$|__[A-ZА-Я]+__', '', text, flags=re.M)
    return len(' '.join(re.sub(r"[*#:;'|]+", ' ', text).split()))

def classify(title, text, is_list=False):
    """('list', nashr sahifalari) | ('toc', ost sahifalar) | ('text', [])"""
    if is_list or '{{СписокРедакцийШапка' in text:
        bullets = '\n'.join(l for l in text.split('\n') if l.lstrip().startswith('*'))
        return 'list', sub_links(title, bullets)
    b = body(text)
    links = sub_links(title, b)
    if len(links) >= 2 and prose_len(b) < 1500:
        parts = [t for t in links if not is_alt(title, t)]
        return ('toc', parts) if parts else ('list', links)  # faqat nashrlarga havola: aslida nashrlar ro'yxati
    return 'text', []

def metrics(text):
    """(o'rtacha gap uzunligi, so'zdagi bo'g'in, eski imlo 0/1); matn qisqa bo'lsa birinchi ikkitasi ''"""
    text = text.replace('\u0301', '')  # urg'u belgisi so'zni bo'lmasin
    yat = int(sum(text.count(c) for c in 'ѣѢѳѲ') >= 3 or len(re.findall(r'[ъЪ](?![а-яёА-ЯЁѣѢіІѳѲѵѴ])', text)) >= 5)
    find = lambda s: [w for w in WORD.findall(s) if w.strip('-')]
    sents = [n for n in (len(find(s)) for s in re.split(r'[.!?…]+', text)) if n]
    words = find(text)
    if len(words) < 40: return '', '', yat
    syl = sum(c in VOWELS for w in words for c in w.lower())
    return f'{len(words) / len(sents):.2f}', f'{syl / len(words):.2f}', yat

# ---------- tarmoq ----------

def late():
    return time.time() - START > DEADLINE

def get(url, data=None):
    """JSON so'rov; 429/5xx, tarmoq xatosi va maxlag'da 6 martagacha qayta urinadi"""
    for t in range(7):
        wait = min(120, 5 * 2 ** t)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers={'User-Agent': UA}), timeout=60) as r:
                res, after = json.load(r), r.headers.get('Retry-After', '')
            code = res.get('error', {}).get('code', '') if isinstance(res, dict) else ''
            if not code: return res
            if not (code in ('maxlag', 'ratelimited', 'readonly') or code.startswith('internal_api_error')) or t == 6:
                raise RuntimeError(f'API xatosi {code}: {res["error"].get("info", "")[:200]}')
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500 or t == 6: raise
            after = e.headers.get('Retry-After', '')
        except (OSError, http.client.HTTPException, ValueError):
            if t == 6: raise
            after = ''
        time.sleep(min(90, max(wait, int(after)) if after.isdigit() else wait))  # Retry-After juda katta bo'lsa ham 90 soniyadan ortiq kutilmaydi

def api(params):
    time.sleep(PAUSE)
    p = {**params, 'format': 'json', 'formatversion': 2, 'maxlag': 5}
    return get(API, urllib.parse.urlencode(p).encode())

def responses(params):
    cont = {}
    while True:
        r = api({**params, **cont}); yield r
        cont = r.get('continue')
        if not cont: return

def query_all(params):
    for r in responses(params):
        if 'query' in r: yield r['query']

# joy surati (bino, uy-muzey, haykal, qabr, ko'cha): Vikiombor turkumi yoki GPS belgisi bo'yicha
PLACE = re.compile(r'building|houses? in|historic house|house.museum|museums in|memorial|plaque|monument|statue|sculpture|busts? of|grave|tomb|cemeter|streets? in|architecture|facade|cultural heritage|churches|mosques|mausole|views of|railway station|theatres in', re.I)
def is_place(info):  # info: imageinfo yozuvi (iiprop=extmetadata)
    m = info.get('extmetadata') or {}
    return 'GPSLatitude' in m or bool(PLACE.search(str((m.get('Categories') or {}).get('value', ''))))
def batches(items, n=50):
    for i in range(0, len(items), n): yield items[i:i + n]

def merge(pages, p):  # bitta sahifaning turkumlari bir necha javobda kelishi mumkin
    old = pages.setdefault(p['title'], {'cats': set()})
    old['cats'].update(c['title'] for c in p.get('categories', []))
    old.update({k: v for k, v in p.items() if k != 'categories'})

def lookup(titles):
    """titles -> (topilgan sahifalar, so'ralgan nom -> haqiqiy nom). Yo'naltirishlar kuzatiladi"""
    pages, alias = {}, {}
    for n, part in enumerate(batches(titles)):
        try:
            step = {}
            for q in query_all({'action': 'query', 'titles': '|'.join(part), 'redirects': 1, 'prop': 'info|categories', 'cllimit': 'max'}):
                for x in q.get('normalized', []) + q.get('redirects', []): step[x['from']] = x['to']
                for p in q.get('pages', []):
                    if not p.get('missing') and not p.get('invalid') and p.get('ns') == 0: merge(pages, p)
            for t in part:
                x = step.get(t, t); x = step.get(x, x)
                if x in pages: alias[t] = x
        except Exception as e:
            print('XATO lookup', part[0], str(e)[:150], flush=True)
        if n % 10 == 9: print(f'  sahifa ma’lumoti {min(len(titles), (n + 1) * 50)}/{len(titles)}', flush=True)
    return pages, alias

def members(cat):
    """turkum -> (ns 0 sahifalar, ost turkum nomlari)"""
    found = {}
    try:
        for r in responses({'action': 'query', 'generator': 'categorymembers', 'gcmtitle': CAT + cat, 'gcmnamespace': '0|14',
                            'gcmlimit': min(200, LIMIT) if LIMIT else 200, 'prop': 'info|categories', 'cllimit': 'max'}):
            before = len(found)
            for p in r.get('query', {}).get('pages', []): merge(found, p)
            if len(found) // 500 > before // 500: print(f'  {cat}: {len(found)}', flush=True)
            if LIMIT and r.get('batchcomplete') and len(found) >= LIMIT: break
    except Exception as e:
        print('XATO turkum', cat, str(e)[:150], flush=True)
    if not found: print('Turkum bo‘sh yoki yo‘q:', cat, flush=True)
    return {t: p for t, p in found.items() if p.get('ns') == 0}, [t.removeprefix(CAT) for t, p in found.items() if p.get('ns') == 14]

def add(cands, title, page, genres):
    if is_do(title) or page.get('redirect'): return False
    c = cands.get(title)
    if c is None: c = cands[title] = {'len': 0, 'cats': set(), 'g': set()}
    c['len'] = page.get('length', c['len']); c['cats'] |= page['cats']; c['g'] |= genres
    return True

def harvest():
    cands, cache, exists = {}, {}, {}
    pending = collections.defaultdict(set)  # asar turkumi nomi -> janrlar
    for key, roots in GENRES.items():
        seen, queue = set(), [(c, 0) for c in roots]
        while queue:
            cat, depth = queue.pop(0)
            if cat in seen: continue
            seen.add(cat)
            if cat not in cache:
                pages, subs = members(cat)
                # ")" bilan tugamagan ost turkum nomida sahifa bormi: bo'lsa bu bitta asarning turkumi
                ask = [s for s in subs if not s.endswith(')') and s not in exists]
                if ask:
                    alias = lookup(ask)[1]
                    for s in ask: exists[s] = s in alias
                cache[cat] = pages, subs
            pages, subs = cache[cat]
            for t, p in pages.items(): add(cands, t, p, {key})
            for s in subs:
                if s.endswith(')') or exists.get(s): pending[s].add(key)
                elif depth < DEPTH: queue.append((s, depth + 1))
        print(f'{key}: {len(seen)} turkum, jami nomzod {len(cands)}, asar turkumi {len(pending)}', flush=True)
    ask = [t for t in pending if t not in cands and not is_do(t)]
    pages, alias = lookup(ask)
    for t, genres in pending.items():
        if t in cands: cands[t]['g'] |= genres
        elif t in alias: add(cands, alias[t], pages[alias[t]], genres)
    return cands

def parents_of(cats):
    pages = {}
    for part in batches(cats):
        try:
            for q in query_all({'action': 'query', 'titles': '|'.join(CAT + c for c in part), 'prop': 'categories', 'cllimit': 'max'}):
                for p in q.get('pages', []): merge(pages, p)
        except Exception as e:
            print('XATO muallif turkumi', part[0], str(e)[:150], flush=True)
    return {t.removeprefix(CAT): sorted(c.removeprefix(CAT) for c in p['cats']) for t, p in pages.items()}

def pageviews():
    views, day = collections.Counter(), datetime.datetime.now(datetime.timezone.utc).date()
    for _ in range(12):
        day = day.replace(day=1) - datetime.timedelta(days=1)
        try:
            for a in get(VIEWS % (day.year, day.month))['items'][0]['articles']:
                views[a['article'].replace('_', ' ').split('/')[0]] += a['views']
        except Exception as e:
            print('O‘qilishlar yo‘q', day.strftime('%Y-%m'), str(e)[:100], flush=True)
        time.sleep(PAUSE)
    return views

def wikitexts(titles):
    out = {}
    try:
        for q in query_all({'action': 'query', 'titles': '|'.join(titles), 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main'}):
            for p in q.get('pages', []):
                if p.get('revisions'): out[p['title']] = p['revisions'][0]['slots']['main'].get('content', '')
    except Exception as e:
        print('XATO matn', titles[0], str(e)[:150], flush=True)
    return out

def subpages(root):
    pages = {}
    for q in query_all({'action': 'query', 'generator': 'allpages', 'gapprefix': root + '/', 'gapnamespace': 0,
                        'gapfilterredir': 'nonredirects', 'gaplimit': 500, 'prop': 'info'}):
        for p in q.get('pages', []): pages[p['title']] = p.get('length', 0)
    return {t: n for t, n in pages.items() if not is_alt(root, t)}

def resolve(cands, views):
    """4-bosqich: kind, bytes, parts, first, sample (namuna olinadigan sahifa)"""
    order = lambda t: (-views[t.split('/')[0]], t)
    queue, done = sorted(cands, key=order), 0
    while queue:
        now, queue = queue, []
        for t in now: cands[t].update(kind='text', bytes=cands[t]['len'], parts=1, first='', sample=t, links=[])
        small = [t for t in now if cands[t]['len'] < SMALL or fields(cands[t]['cats'])['list']]
        editions = collections.defaultdict(set)
        for part in batches(small):
            texts = wikitexts(part)
            for t in part:
                c = cands[t]
                if t not in texts:  # matn olinmadi: turi noma'lum
                    c.update(kind='', sample=''); continue
                kind, links = classify(t, texts[t], fields(c['cats'])['list'])
                c.update(kind=kind, links=links)
                if kind == 'list':
                    c['sample'] = ''
                    for e in links: editions[e] |= c['g']
            done += len(part)
            if done % 500 < 50: print(f'  matn turi {done}', flush=True)
        for e, g in editions.items():
            if e in cands: cands[e]['g'] |= g
        pages, alias = lookup([e for e in editions if e not in cands])
        for e, x in alias.items():
            if x not in cands and add(cands, x, pages[x], editions[e]): queue.append(x)
            elif x in cands: cands[x]['g'] |= editions[e]
        if queue: print(f'Nashrlar ro‘yxatidan yana {len(queue)} nomzod', flush=True)
    tocs = sorted((t for t in cands if cands[t]['kind'] == 'toc'), key=order)
    print(f'Ko‘p qismli asarlar: {len(tocs)}', flush=True)
    for n, t in enumerate(tocs):
        c = cands[t]
        c.update(first=c['links'][0], sample=c['links'][0], bytes='', parts='')
        if late(): continue
        try:
            pages = subpages(t)
        except Exception as e:
            print('XATO qismlar', t, str(e)[:150], flush=True); continue
        c.update(bytes=sum(pages.values()), parts=len(pages))
        # birinchi havola yana mundarija yoki muqaddima bo'lsa, namunani kattaroq qismdan olamiz
        c['sample'] = next((x for x in [*c['links'], *sorted(pages)] if pages.get(x, 0) >= 3000), c['sample'])
        if n % 300 == 299: print(f'  hajm {n + 1}/{len(tocs)}', flush=True)

def extracts(titles, intro):
    """nom -> matn boshi; TextExtracts yo'q bo'lsa None. intro bo'lmasa API har so'rovda bittadan beradi"""
    p = {'action': 'query', 'titles': '|'.join(titles), 'prop': 'extracts', 'explaintext': 1, 'exchars': 1200, 'exlimit': 20}
    if intro: p['exintro'] = 1  # mantiqiy parametr: qiymatidan qat'i nazar, borligi "ha" degani
    out = {}
    for r in responses(p):
        w = json.dumps(r.get('warnings', {}))
        if 'Unrecognized value' in w and 'extracts' in w: return None
        for x in r.get('query', {}).get('pages', []):
            if x.get('extract'): out[x['title']] = x['extract']
    return out

def sample(cands, views):
    """5-bosqich: asl, asw, yat"""
    want = collections.defaultdict(list)  # namuna sahifasi -> nomzodlar
    for t in sorted(cands, key=lambda t: (-views[t.split('/')[0]], t)):
        if cands[t]['sample']: want[cands[t]['sample']].append(t)
    got, short, fails = {}, [], 0
    # avval 20 tadan (bo'limgacha bo'lgan matn), yetmaganini bittadan to'liq sahifadan
    for intro, todo, size in ((True, list(want), 20), (False, short, 1)):
        for n, part in enumerate(batches(todo, size)):
            if late(): print('Vaqt tugadi: matn namunalari to‘xtatildi', flush=True); return
            try:
                texts = extracts(part, intro)
            except Exception as e:
                print('XATO namuna', part[0], str(e)[:150], flush=True)
                fails += 1
                if fails >= 20 and not got: print('Matn namunalari o‘chirildi', flush=True); return
                continue
            if texts is None: print('TextExtracts yo‘q: asl/asw/yat bo‘sh qoladi', flush=True); return
            for s in part:
                m = metrics(texts.get(s, ''))
                if intro and m[0] == '': short.append(s)
                if s in texts:
                    got[s] = 1
                    for t in want[s]: cands[t].update(asl=m[0], asw=m[1], yat=m[2])
            if n * size % 1000 < size: print(f'  namuna {n * size}/{len(todo)}', flush=True)

def write(cands, authors, views):
    rows = []
    for t in sorted(cands):
        c = cands[t]; f = fields(c['cats'])
        row = {**c, **f, 'title': t, 'genres': ','.join(k for k in GENRES if k in c['g']), 'author': author_of(f['authors'], authors),
               'translator': translated(t), 'views': views[t.split('/')[0]]}
        rows.append({k: re.sub(r'[\t\r\n]+', ' ', str(row.get(k, ''))) for k in COLS})
    with open(TSV + '.tmp', 'w', encoding='utf-8') as f:
        f.write('# ' + '\t'.join(COLS) + '\n')
        f.writelines('\t'.join(r.values()) + '\n' for r in rows)
    os.replace(TSV + '.tmp', TSV)
    return rows

def summary(rows):
    count = lambda key: dict(collections.Counter(r[key] for r in rows).most_common())
    print('\nNomzodlar:', len(rows))
    print('Janrlar:', dict(collections.Counter(g for r in rows for g in r['genres'].split(',') if g).most_common()))
    print('Turlar:', count('kind'))
    print('Sifat:', count('quality'))
    print('Muallifi aniqlangan:', sum(bool(r['author']) for r in rows), '| eski imlo (yat=1):', sum(r['yat'] == '1' for r in rows),
          '| o‘lchangan:', sum(bool(r['asl']) for r in rows))
    print('\nEng ko‘p o‘qilgan 40:')
    for r in sorted(rows, key=lambda r: -int(r['views']))[:40]: print(f"{r['views']:>8}  {r['kind']:<4}  {r['title']}  [{r['author']}]")
    print('\nTasodifiy 15 qator:')
    for r in random.Random(1).sample(rows, min(15, len(rows))): print(' | '.join(f'{k}={v}' for k, v in r.items() if v != ''))

def main():
    cands = harvest()
    if not cands: raise SystemExit('Bitta ham nomzod yig‘ilmadi')
    views = pageviews()
    resolve(cands, views)
    cats = sorted({a for c in cands.values() for a in fields(c['cats'])['authors']})
    print(f'Muallif turkumlari: {len(cats)}', flush=True)
    authors = parents_of(cats)
    write(cands, authors, views)  # namuna bosqichi uzilib qolsa ham ro'yxat saqlangan bo'lsin
    sample(cands, views)
    rows = write(cands, authors, views)
    summary(rows)
    print(f'::notice::{len(rows)} nomzod, {(time.time() - START) / 60:.0f} daqiqa')

if __name__ == '__main__': main()
