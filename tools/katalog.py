"""Katalog ro'yxati (catalog/top.json va all.json): Project Gutenberg'ning ochiq katalogidan (CSV, ma'lumotlari umumiy mulk).
Kitob: [raqam, nom, muallif, janrlar biti, betlar (275 so'z), o'qish yengilligi]; oxirgi ikkitasi noma'lum bo'lsa yo'q.
Yengillik: Flesch bali (katta = oson). She'r va pyesada -15, 1700-yildan oldingi muallifda -15: formula ularni oson deb adashadi; uzun kitobga -12 gacha, bolalarnikiga +3.
rdf.tsv (raqam, bal, 30 kunlik yuklanishlar, matn, EPUB va rasmsiz EPUB hajmi baytda): Gutenberg'ning rdf-files.tar.bz2 arxividan, tools/rdf.py yig'adi.
Ishga tushirish: python3 tools/katalog.py catalogue.csv rdf.tsv
CSV: https://github.com/datasets/gutenberg-catalogue (data/catalogue.csv)."""
import csv, json, re, sys
csv.field_size_limit(10**9)
C = 'Category: '
G = [  # kalit, o'zbekcha nomi, Gutenberg bo'limlari
 ('novel', 'Romanlar', ['Novels']), ('adventure', 'Sarguzasht', ['Adventure']), ('crime', 'Detektiv', ['Crime, Thrillers and Mystery']),
 ('scifi', 'Fantastika', ['Science-Fiction & Fantasy']), ('kids', 'Bolalar uchun', ['Children & Young Adult Reading']), ('story', 'Hikoyalar', ['Short Stories']),
 ('philosophy', 'Falsafa', ['Philosophy & Ethics']), ('psych', 'Psixologiya', ['Psychiatry/Psychology']), ('myth', 'Afsona va ertaklar', ['Mythology, Legends & Folklore']),
 ('history', 'Tarix', None), ('bio', 'Tarjimayi hollar', ['Biographies']), ('romance', 'Muhabbat', ['Romance']), ('poetry', 'She’riyat', ['Poetry']),
 ('drama', 'Pyesalar', ['Plays/Films/Dramas']), ('humour', 'Hajviya', ['Humour']), ('russian', 'Rus adabiyoti', ['Russian Literature']),
 ('essay', 'Esse va nutqlar', ['Essays, Letters & Speeches']), ('travel', 'Sayohat', ['Travel Writing']), ('education', 'Ta’lim va tarbiya', ['Teaching & Education', 'Parenthood & Family Relations']),
 ('science', 'Ilm-fan', None), ('religion', 'Din va ma’naviyat', ['Religion/Spirituality'])]
def mask(shelves):
    m = 0
    for i, (k, _, names) in enumerate(G):
        pre = {'history': C + 'History - ', 'science': C + 'Science - '}.get(k)
        if any(s.startswith(pre) for s in shelves) if pre else any(C + n in shelves for n in names): m |= 1 << i
    return m
def author(a):  # "Austen, Jane, 1775-1817; ..." -> "Jane Austen"
    out = []
    for p in a.split(';'):
        if re.search(r'\[(?!author)', p, re.I): continue  # tarjimon, rassom, muharrir
        p = re.sub(r'\[.*?\]|\(.*?\)', '', p); p = re.sub(r',?\s*(?:active |approximately |-?\d{1,4}\??(?: BCE?)?\s*-|-?\d{3,4}).*$', '', p).strip(' ,')
        b = [x.strip() for x in p.split(',') if x.strip() and not re.fullmatch(r'(Sir|Baron(ess)?|Lord|Lady|Mrs\.?|graf|Count(ess)?|Saint|(Emperor|King|Queen|Pope|Bishop|Duke|Duchess|Archbishop).*)', x.strip(), re.I)]
        if len(b) > 1 and b[1].endswith(' ' + b[0]): b = [b[1]]
        if len(b) > 1 and b[1].startswith('of '): b = [b[0] + ' ' + b[1]]
        if b: out.append(' '.join([b[1], b[0], *b[2:]]) if len(b) > 1 else b[0])
    return ', '.join(out[:2])
def title(t):
    t = re.split(r'\s*[\r\n]+\s*', t.strip())[0]
    return re.sub(r'\s+', ' ', t)[:140].strip(' :;,')
stat, load = {}, {}
for l in open(sys.argv[2]):
    i, e, d, txt, _, ep = l.rstrip('\n').split('\t'); load[int(i)] = int(d)
    size = max(1500, int(txt) - 19500) if txt else int(ep) * 1.35 if ep else 0  # 19500: litsenziya matni
    if size and e: stat[int(i)] = (size / 6.35, float(e))  # so'z soni: bitta so'zga o'rtacha 6,35 bayt
key = lambda b: (re.sub(r'\W+', '', re.split(r'[;:(]', b[1])[0].lower()).removeprefix('the'), b[2])
old, hard = {}, sum(1 << i for i, g in enumerate(G) if g[0] in ('poetry', 'drama'))
kids = sum(1 << i for i, g in enumerate(G) if g[0] == 'kids')
rows = []
src = [r for r in csv.DictReader(open(sys.argv[1], encoding='utf-8')) if r['type'] == 'Text' and r['language'] == 'en' and r['title'].strip()]
for r in src:
    i, s, a, t = int(r['id']), [x.strip() for x in r['bookshelves'].split(';')], author(r['authors']), title(r['title'])
    if a in ('Various', 'Anonymous', 'Unknown'): a = {'Various': 'Turli mualliflar'}.get(a, 'Muallifi noma’lum')
    if re.search('Project Gutenberg', t):  # faqat havolalar ro'yxati yoki loyihaning o'zi haqidagilar kerak emas, qolganining nomi tozalanadi
        if re.search(r'index|table of contents|newsletter|faq|manual|digitiz|\(19|erpanet|album|project gutenberg\W*$', t, re.I): continue
        t = re.sub(r'(?:the )?project gutenberg(?:\'s)? editions? of (?:the )?', 'the ', t, flags=re.I); t = re.sub(r'\s*Project Gutenberg(?:\'s)?(?: Editions?)?', '', t)
    t = re.sub(r'^The Gutenberg Webster', 'Webster', t); t = re.sub(r'\s+', ' ', t).strip(); t = t[:1].upper() + t[1:]; a = re.sub(r'^Project Gutenberg(, )?', '', a)
    old[i] = bool(re.search(r'BCE|, (?:active )?(?:approximately )?(?:\d{1,3}|1[0-6]\d\d)\??-', r['authors']))
    part = bool(re.search(r'\b(vol(ume)?|part|book|no|number|index|complete works|chapters?)\b\.?\s*[\divxlc]+|\bindex of\b|\bquotes and images\b', t, re.I))
    sc = 4 * (C + 'Classics of Literature' in s) + 5 * ('Best Books Ever Listings' in s) + 3 * ('Harvard Classics' in s) + (i < 6000) - 6 * part
    rows.append(((-load.get(i, 0), -sc, i), [i, t, a, mask(s)]))
rows.sort(key=lambda x: x[0])
books, seen, late = [], set(), []
for _, b in rows:  # bir asarning takror nashrlari oxiriga o'tadi
    k = key(b)
    (late if k in seen else books).append(b); seen.add(k)
dump = lambda f, x: open(f, 'w', encoding='utf-8').write(json.dumps(x, ensure_ascii=False, separators=(',', ':')))
top = books[:1000]; rest = books[1000:]
for g in range(len(G)):  # har bo'limda kamida 30 ta
    have = sum(b[3] >> g & 1 for b in top)
    add = [b for b in rest if b[3] >> g & 1][:max(0, 30 - have)]; top += add; ids = {b[0] for b in add}; rest = [b for b in rest if b[0] not in ids]
books = top + rest
twin = {}
for b in books + late:
    if b[0] in stat and b[2]: twin.setdefault(key(b), stat[b[0]])  # shu asarning boshqa nashri: hajmi va tili deyarli bir xil
for b in books + late:
    s = stat.get(b[0]) or twin.get(key(b))
    if s: b += [max(1, round(s[0] / 275)), max(0, min(100, round(s[1] - 15 * bool(b[3] & hard) - 15 * old[b[0]] + 3 * bool(b[3] & kids) - min(12, s[0] / 275 / 50))))]
sys.path.insert(0, __import__('os').path.dirname(__file__)); from takror import tozala, yuklangan
books, gone = tozala(books + late, 'en', yuklangan('en'))  # bir asar bitta qoladi: eng ko'p yuklangani (tools/takror.py)
ids = {b[0] for b in gone}; top = [b for b in top if b[0] not in ids]
n = len(books)
dump('catalog/top.json', {'v': 2, 'total': n, 'genres': [[k, t] for k, t, _ in G], 'books': top})
dump('catalog/all.json', {'books': books})
print(n, 'takror chiqarildi', len(gone))
for g, (k, t, _) in enumerate(G): print(t, sum(b[3] >> g & 1 for b in top), [b[1][:28] for b in top if b[3] >> g & 1][:5])
print([(b[1][:40], b[2]) for b in books[95:150]])
