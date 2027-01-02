"""Kitoblarning o'quvchilar bahosi (catalog/baho.json): Goodreads o'quvchilari qo'ygan o'rtacha baho va baholar soni.
Manba: goodbooks-10k ochiq to'plami (https://github.com/zygmuntz/goodbooks-10k, books.csv) - Goodreads'dagi eng ko'p baholangan 10 ming kitob, 2017-yil holati.
Katalogdagi kitobga nomi va muallifining familiyasi bir xil bo'lsa ulanadi. Yozuv: [Gutenberg raqami, baho x100, baholar soni].
catalog/baho-nom.json: nom|familiya -> [baho x100, soni] - yuklangan kitoblar (javon, umumiy kutubxona) shu bo'yicha topiladi.
Ishga tushirish: python3 tools/baho.py books.csv"""
import csv, json, re, sys, unicodedata
def norm(t):
    t = unicodedata.normalize('NFD', t); t = ''.join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"['’‘`]", '', t); t = re.sub(r'&', ' and ', t)
    return re.sub(r'[^a-z0-9]+', ' ', t).strip()
def tkey(t):  # asosiy nom: ikki nuqta, nuqtali vergul va qavsgacha; boshidagi artikl tashlanadi
    t = norm(re.split(r'[;:(]|, or\b|; or\b', t)[0])
    return re.sub(r'^(the|a|an) ', '', t)
def sur(a):  # birinchi muallifning familiyasi
    a = norm(re.split(r',|;', a)[0]).split()
    while a and a[-1] in ('jr', 'sr', 'ii', 'iii'): a.pop()
    return a[-1] if a else ''
gr = {}
for r in csv.DictReader(open(sys.argv[1], encoding='utf-8')):
    n = int(r['work_ratings_count'] or r['ratings_count'] or 0); v = round(float(r['average_rating']) * 100)
    if n < 1000: continue
    s = sur(r['authors'])
    for t in {tkey(r['title']), tkey(r['original_title'] or r['title'])}:
        if len(t) < 2 or not s: continue
        if n > gr.get((t, s), (0, 0))[1]: gr[(t, s)] = (v, n)
books = json.load(open('catalog/all.json'))['books']
out = []
for b in books:
    if not b[2]: continue
    k = (tkey(b[1]), sur(b[2])); g = gr.get(k)
    if not g and ',' in b[1]:  # "The Adventures of Tom Sawyer, Complete", "Narrative of the Life of Frederick Douglass, an American Slave"
        k2 = (tkey(b[1].split(',')[0]), k[1])
        if len(k2[0].split()) >= 3: g = gr.get(k2)
    if not g: continue
    # to'plam, parcha va jildlar asarning o'zi emas
    if re.search(r'\b(vol(ume)?|part|book|no|number|chapters?)\b\.?\s*[\divxlc]+\b|\bindex of\b|quotes and images|\bselections?\b', b[1], re.I): continue
    out.append([b[0], g[0], g[1]])
out.sort()
dump = lambda f, x: json.dump(x, open(f, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
dump('catalog/baho.json', {'v': 1, 'src': 'Goodreads', 'year': 2017, 'books': out})
# yuklangan kitoblar uchun: to'plamdagi hamma asar, nom|familiya bo'yicha
dump('catalog/baho-nom.json', {'v': 1, 'names': {t + '|' + a: list(g) for (t, a), g in sorted(gr.items())}})
print(len(out), 'kitob;', len(gr), 'nom')
