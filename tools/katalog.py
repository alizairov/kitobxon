"""Katalog ro'yxati (catalog/top.json va all.json): Project Gutenberg'ning ochiq katalogidan (CSV, ma'lumotlari umumiy mulk).
Kitob: [raqam, nom, muallif, janrlar biti, betlar (275 so'z), o'qish yengilligi]; oxirgi ikkitasi noma'lum bo'lsa yo'q.
Yengillik: Flesch bali (katta = oson). She'r va pyesada -15, 1700-yildan oldingi muallifda -15: formula ularni oson deb adashadi; uzun kitobga -12 gacha, bolalarnikiga +3.
tools/olchov.tsv (raqam, so'z soni, bal): CORGIS Classics to'plamidan (github.com/corgis-edu/corgis).
Ishga tushirish: python3 tools/katalog.py catalogue.csv
CSV: https://github.com/datasets/gutenberg-catalogue (data/catalogue.csv). TOP: gutenberg.org/browse/scores/top, 2027-01-02."""
import csv, json, re, sys
csv.field_size_limit(10**9)
TOP = """1342 11 2701 84 1661 46 2600 100 1184 345 98 145 55 28054 1260 135 174 205 2680 45 2554 1400 36 1513 64317 1399 1232 5200 996 8492 7256 35 37106 120 74 2641 829 2148 10 768 236 1727 25344 76 43 164 1257 3207 3300 67979 4300 6593 514 158 16389 1497 10007 394 1952 1259 583 2591 2147 41 155 204 110 1998 5230 175 1228 2160 132 203 4085 6761 20203 5197 541 2413 18857 159 4276 146 16 844 6133 139 3296 128 34901 1080 161 558 4517 131 105 3600 7164
48155 60 7213 708 1448 1450 157 2226 778 1441 7166 45109 216 284 29090""".split()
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
stat = {int(a): (int(b), int(c)) for a, b, c in (l.rstrip('\n').split('\t') for l in open('tools/olchov.tsv'))}
key = lambda b: (re.sub(r'\W+', '', re.split(r'[;:(]', b[1])[0].lower()).removeprefix('the'), b[2])
old, hard = {}, sum(1 << i for i, g in enumerate(G) if g[0] in ('poetry', 'drama'))
kids = sum(1 << i for i, g in enumerate(G) if g[0] == 'kids')
rank = {int(x): i for i, x in enumerate(dict.fromkeys(TOP))}
rows, big = [], {}
src = [r for r in csv.DictReader(open(sys.argv[1], encoding='utf-8')) if r['type'] == 'Text' and r['language'] == 'en' and r['title'].strip()]
for r in src:
    if int(r['id']) in rank: big[author(r['authors'])] = 1  # mashhur muallifning boshqa asarlari ham oldinroqda
big.pop('', 0)
for r in src:
    i, s, a, t = int(r['id']), [x.strip() for x in r['bookshelves'].split(';')], author(r['authors']), title(r['title'])
    if a in ('Various', 'Anonymous', 'Unknown'): a = {'Various': 'Turli mualliflar'}.get(a, 'Muallifi noma’lum')
    old[i] = bool(re.search(r'BCE|, (?:active )?(?:approximately )?(?:\d{1,3}|1[0-6]\d\d)\??-', r['authors']))
    part = bool(re.search(r'\b(vol(ume)?|part|book|no|number|index|complete works|chapters?)\b\.?\s*[\divxlc]+|\bindex of\b|\bquotes and images\b', t, re.I))
    sc = 4 * (C + 'Classics of Literature' in s) + 5 * ('Best Books Ever Listings' in s) + 3 * ('Harvard Classics' in s) + 3 * (a in big) + (i < 6000) - 6 * part
    rows.append(((0, rank[i]) if i in rank else (1, -sc, i), [i, t, a, mask(s)]))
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
n = len(books) + len(late)
dump('catalog/top.json', {'v': 2, 'total': n, 'genres': [[k, t] for k, t, _ in G], 'books': top})
dump('catalog/all.json', {'books': books + late})
print(n, 'takror', len(late))
for g, (k, t, _) in enumerate(G): print(t, sum(b[3] >> g & 1 for b in top), [b[1][:28] for b in top if b[3] >> g & 1][:5])
print([(b[1][:40], b[2]) for b in books[95:150]])
