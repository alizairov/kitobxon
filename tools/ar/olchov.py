"""Arabcha kitoblarning hajmi va qiyinligi: EPUB'larni yuklab o'lchaydi, tools/ar/hajm.tsv yozadi (formula: tools/ar/qiyinlik.md).
GitHub Actions'da ishlaydi (.github/workflows/katalog-ar.yml). Kitoblar ro'yxati catalog/ar.json dan olinadi.
O'lchangan (kam uchraydigan so'zlar ulushi bor) kitob qayta yuklanmaydi. "openiti:" kitoblari yuklanmaydi. Hammasini qayta o'lchash: hajm.tsv va chastota.txt ni o'chiring."""
import collections, io, json, os, posixpath, re, statistics, time, urllib.error, urllib.parse, urllib.request, zipfile
from html.parser import HTMLParser
D = os.path.dirname(os.path.abspath(__file__))
TSV, FREQ = os.path.join(D, 'hajm.tsv'), os.path.join(D, 'chastota.txt')
CATALOG = os.path.join(os.path.dirname(os.path.dirname(D)), 'catalog', 'ar.json')
COLS = ['id', 'words', 'pages', 'score', 'sent', 'wlen', 'rare', 'ttr', 'long']
WEIGHTS = {'sent': .3, 'rare': .3, 'wlen': .15, 'ttr': .15, 'long': .1}  # hammasida katta qiymat = qiyinroq
PAGE = 250  # bir betdagi so'z: inglizchada 275, arabcha so'z zichroq (artikl, bog'lovchi va olmoshlar qo'shib yoziladi)
TOP, MIN_CORPUS, DELAY, DEADLINE = 5000, 100, 1.0, 5 * 3600
MARKS = re.compile(r'[\u0610-\u061a\u064b-\u065f\u0670\u0640\u06d6-\u06ed\u200c-\u200f]')  # harakat va cho'zgich
WORD = re.compile(r'[\u0621-\u064a\u0671-\u06d3]+')
END = re.compile(r'[.!?؟۔\n]+')

class Text(HTMLParser):  # faqat matn; yangi qator faqat abzas chegarasida (manbadagi qator bo'linishi gapni bo'lmaydi)
    BLOCK = {'p', 'div', 'br', 'li', 'tr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote', 'section'}
    SKIP = {'head', 'script', 'style', 'nav', 'sup'}
    def __init__(self):
        super().__init__(); self.out, self.skip = [], 0
    def handle_starttag(self, t, a):
        self.skip += t in self.SKIP
        if t in self.BLOCK: self.out.append('\n')
    def handle_startendtag(self, t, a):
        if t in self.BLOCK: self.out.append('\n')
    def handle_endtag(self, t):
        if t in self.SKIP and self.skip: self.skip -= 1
        if t in self.BLOCK: self.out.append('\n')
    def handle_data(self, d):
        if not self.skip: self.out.append(re.sub(r'\s+', ' ', d))

def epub_text(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    read = lambda n: z.read(n).decode('utf-8', 'replace') if z.getinfo(n).file_size < 20_000_000 else ''
    opf = re.search(r'full-path=["\']([^"\']+)', read('META-INF/container.xml')).group(1)
    x = read(opf); items = {}
    for tag in re.findall(r'<(?:\w+:)?item\b[^>]*>', x):
        a = dict(re.findall(r'([\w-]+)\s*=\s*"([^"]*)"', tag))
        if 'nav' not in a.get('properties', '') and 'html' in a.get('media-type', ''): items[a.get('id')] = a.get('href', '')
    out = []
    for ref in re.findall(r'<(?:\w+:)?itemref\b[^>]*?idref\s*=\s*["\']([^"\']+)', x):
        if ref not in items: continue
        name = posixpath.normpath(posixpath.join(posixpath.dirname(opf), urllib.parse.unquote(items[ref].split('#')[0])))
        if name in z.namelist():
            p = Text(); p.feed(read(name)); p.close(); out.append(''.join(p.out))
    return '\n'.join(out)

def stem(w):  # faqat oddiy holatlar: alif shakllari bittaga, "ال" li birikmalar va bosh و/ف olinadi
    w = re.sub('[أإآٱ]', 'ا', w)
    for p in ('وال', 'فال', 'بال', 'كال', 'لل', 'ال', 'و', 'ف'):
        if w.startswith(p) and len(w) - len(p) >= 3: return w[len(p):]
    return w

def measure(text):
    """(o'lchovlar, so'z o'zaklari sanog'i)"""
    text = MARKS.sub('', text)
    sents = [n for n in (len(WORD.findall(s)) for s in END.split(text)) if n]
    words = WORD.findall(text)
    if not words: return None, None
    stems = [stem(w) for w in words]
    # TTR qisqa kitobda o'z-o'zidan katta chiqadi, shuning uchun birinchi 20 ming so'zning har 1000 talik bo'lagida o'lchab, o'rtachasi olinadi
    head = stems[:20000]; parts = [head[i:i + 1000] for i in range(0, len(head) - 999, 1000)] or [head]
    return {'words': len(words), 'pages': max(1, round(len(words) / PAGE)),
            'sent': len(words) / len(sents), 'wlen': sum(map(len, words)) / len(words),
            'ttr': statistics.mean(len(set(p)) / len(p) for p in parts), 'long': sum(len(w) >= 9 for w in words) / len(words)}, collections.Counter(stems)

def url(i):
    kind, n = i.split(':', 1)
    if kind == 'hindawi': return f'https://downloads.hindawi.org/books/{n}.epub'
    return 'https://ws-export.wmcloud.org/?lang=ar&format=epub&page=' + urllib.parse.quote(n)

def fetch(i):
    for t in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url(i), headers={'User-Agent': 'Sarvaraq/1.0 (+https://sarvaraq.uz)'}), timeout=180 if i.startswith('wikisource:') else 60) as r:
                return r.read(80_000_000)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or t == 2: raise
        except OSError:
            if t == 2: raise
        time.sleep(30 * (t + 1))

def load():
    if not os.path.exists(TSV): return {}
    rows = [l.rstrip('\n').split('\t') for l in open(TSV, encoding='utf-8') if l.strip() and not l.startswith('#')]
    return {r[0]: dict(zip(COLS[1:], (float(v) if v else None for v in r[1:]))) for r in rows}

def score(rows, books):
    """0–100, katta = oson. books: id -> (janr kalitlari, klassikmi)"""
    full = {i: r for i, r in rows.items() if r.get('rare') is not None}
    for r in rows.values(): r['score'] = None
    if not full: return
    norm = {k: (statistics.mean(r[k] for r in full.values()), statistics.pstdev(r[k] for r in full.values()) or 1) for k in WEIGHTS}
    for i, r in full.items():
        z = sum(w * max(-3, min(3, (r[k] - norm[k][0]) / norm[k][1])) for k, w in WEIGHTS.items())  # ±3: g'alati matn hammasini surib ketmasin
        genres, classic = books.get(i, ((), False))
        r['score'] = max(0, min(100, round(50 - 20 * z - 15 * ('sh' in genres) - 10 * classic + 5 * ('bl' in genres))))

def main():
    cat = json.load(open(CATALOG, encoding='utf-8'))
    books = {b[0]: ([g[0] for n, g in enumerate(cat['genres']) if b[3] >> n & 1], bool(b[5])) for b in cat['books']}
    rows = load()
    top = set(open(FREQ, encoding='utf-8').read().split()) if os.path.exists(FREQ) else None
    todo = [i for i in books if not i.startswith('openiti:') and rows.get(i, {}).get('rare') is None]  # OpenITI (minglab fayl) o'lchanmaydi: betlari openiti.tsv da, darajasi noma'lum
    print(len(books), 'kitob,', len(todo), 'tasi o‘lchanadi', flush=True)
    counts, fails, streak, start = {}, [], collections.Counter(), time.time()
    for n, i in enumerate(todo):
        host = i.split(':')[0]
        if streak[host] >= 10: fails.append((i, 'manba javob bermayapti')); continue  # ketma-ket 10 xato: bu manbani keyingi safarga qoldiramiz
        if time.time() - start > DEADLINE: fails.append((i, 'vaqt tugadi')); continue
        try:
            data = fetch(i)
        except Exception as e:
            fails.append((i, str(e)[:80])); streak[host] += 1; print('XATO', i, str(e)[:120], flush=True); time.sleep(DELAY); continue
        streak[host] = 0
        try:
            m, c = measure(epub_text(data))
            if not m or m['words'] < (1000 if host == 'wikisource' else 50): raise ValueError('matn juda qisqa')  # Vikimanbada faqat mundarija sahifasi bo'lishi mumkin
            rows[i] = m; counts[i] = c
        except Exception as e:
            fails.append((i, str(e)[:80])); print('XATO', i, str(e)[:120], flush=True)
        if n % 25 == 0: print(f'{n + 1}/{len(todo)}', flush=True)
        time.sleep(DELAY)
    # ko'p uchraydigan so'zlar ro'yxati birinchi katta yig'ishda tuziladi va saqlanadi: keyin qo'shilgan kitoblar ham shunga solishtiriladi
    if top is None and len(counts) >= MIN_CORPUS:
        total = collections.Counter()
        for c in counts.values(): total.update(c)
        words = [w for w, _ in sorted(total.items(), key=lambda x: (-x[1], x[0]))[:TOP]]; top = set(words)
        open(FREQ, 'w', encoding='utf-8').write('\n'.join(words) + '\n')
    for i, c in counts.items():
        rows[i]['rare'] = sum(v for w, v in c.items() if w not in top) / rows[i]['words'] if top else None
    score(rows, books)
    fmt = lambda k, v: '' if v is None else str(int(v)) if k in ('words', 'pages', 'score') else f'{v:.4f}'
    with open(TSV, 'w', encoding='utf-8') as f:
        f.write('# tools/ar/olchov.py yozadi: ' + ' '.join(COLS) + '\n')
        f.writelines('\t'.join([i, *(fmt(k, rows[i].get(k)) for k in COLS[1:])]) + '\n' for i in sorted(rows))
    why = collections.Counter(w for _, w in fails)
    msg = f'o‘lchandi {len(counts)}, jami {len(rows)}/{len(books)}, xato {len(fails)} (Vikimanba {sum(i.startswith("wikisource:") for i, _ in fails)}): {why.most_common(3)}'
    print('::notice::' + msg.replace('\n', ' '))
    if not rows: raise SystemExit('Bitta ham kitob o‘lchanmadi')

if __name__ == '__main__': main()
