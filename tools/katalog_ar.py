"""Arabcha katalog ro'yxati (catalog/ar.json). Ma'lumot fayllari va tanlov qoidalari: tools/ar/ (policy.md).
Kitob: [id, nom, muallif, janrlar biti, betlar (0: noma'lum), davr (1: klassik, 0: zamonaviy), o'qish yengilligi (0–100, null: noma'lum)]; id "hindawi:<raqam>" yoki "wikisource:<sahifa nomi>".
top.json dan farqi: id satr (manba shu oldqo'shimchadan bilinadi), 6-element davr, yengillik 7-elementda.
"cut": daraja chegaralari [boshlang'ich, o'rta] — yengillik bo'yicha yuqori 30% boshlang'ich, quyi 30% yuqori daraja. Tartib: janr va mualliflar navbatma-navbat (tavsiya tartibi).
Hindawi (Hindawi Foundation) kitoblari endi safahat.org da; EPUB: downloads.hindawi.org/books/<raqam>.epub. Yangi kitob qo'shish: tegishli txt ga "raqam|nom" qatori.
Betlar va yengillik: tools/ar/hajm.tsv dan (tools/ar/olchov.py yozadi, qiyinlik.md), yozuv bo'lmasa noma'lum.
Ishga tushirish: python3 tools/katalog_ar.py"""
import json, os, re
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ar')
G = [('ad', 'Adabiyot va romanlar'), ('hk', 'Hikoyalar'), ('sh', 'She’riyat'), ('fl', 'Falsafa'), ('tr', 'Tarix'), ('bio', 'Tarjimayi hollar'),
     ('ilm', 'Ilm-fan'), ('til', 'Til va adabiyotshunoslik'), ('aq', 'Din: aqida'), ('fq', 'Din: fiqh'), ('tf', 'Tafsir'), ('hd', 'Hadis'), ('sy', 'Siyrat'),
     ('ts', 'Tasavvuf va axloq'), ('bl', 'Bolalar uchun'), ('sf', 'Sayohat'), ('es', 'Esse')]
# Nomdagi diniy so'zlar (harakatsiz): bunday kitob faqat ruxsat.txt da bo'lsa kiradi
DIN = re.compile(r'إسلام|قرآن|الرسول|(?<!\w)النبي|حياة محمد|عبقرية|الصحاب|(?<!\w)(?:ال)?دين(?:ي|ية)?(?!\w)|(?<!\w)الفقه|الحديث النبوي|النبوية|عقيدة|عقائد|المسيح|يسوع|إبليس|'
                 r'(?<!\w)الله(?!\w)|السيرة|الوحي|المولد|الوعظ|الإيمان|المهدي|الصديق|الفاروق|عثمان(?!\w)|معاوية|الحسين|فاطمة|الشيخان|الفتنة الكبرى|عمرو بن العاص|الوعد الحق|السنوسية|(?<!\w)الأربعون|(?<!\w)أيها الولد')
bare = lambda t: re.sub(r'[\u064b-\u065f\u0670\u0640]', '', t)
def lines(name):
    return [l.strip() for l in open(os.path.join(D, name), encoding='utf-8') if l.strip() and not l.startswith('#')]
def read():
    for f in ('hindawi_mualliflar.txt', 'hindawi_bolimlar.txt'):
        who = genre = era = ''
        for l in lines(f):
            if l.startswith('@'):
                who, genre, era, _ = [x.strip() for x in l[1:].split('|')]; continue
            p = l.split('|') + [''] * 3
            yield 'hindawi:' + p[0], p[1], p[3] or who, p[2] or genre, p[4] or era
    for l in lines('vikimanba.txt'):
        t, a, g, e = l.split('|')
        yield 'wikisource:' + t, t, a, g, e
allow = {l.split('#')[0].strip() for l in lines('ruxsat.txt')}
deny = [l.split('|') for l in lines('taqiq.txt')]
size = {}  # id -> (betlar, yengillik yoki None)
if os.path.exists(os.path.join(D, 'hajm.tsv')):
    for l in open(os.path.join(D, 'hajm.tsv'), encoding='utf-8'):
        if l.strip() and not l.startswith('#'):
            p = l.rstrip('\n').split('\t'); size[p[0]] = (int(p[2]), int(p[3]) if p[3] else None)
books, review, seen = [], [], set()
for i, title, author, genre, era in read():
    if i in seen: continue
    seen.add(i)
    # "muallif" yoki "muallif|nom qismi" yoki aniq id
    if any(i == d[0] or (d[0] in author and (len(d) == 1 or d[1] in title)) for d in deny): review.append(('taqiq', i, title, author)); continue
    if i not in allow and DIN.search(bare(title)): review.append(('diniy', i, title, author)); continue
    pages, ease = size.get(i, (0, None))
    books.append([i, title, author, genre, pages, int(era == 'k'), ease])
# tartib: har muallif/bo'limning navbatdagi kitobi, shunda ro'yxat boshi rang-barang bo'ladi
turn, order = {}, []
for n, b in enumerate(books):
    k = b[2] or b[3]; turn[k] = turn.get(k, 0) + 1
    order.append(((turn[k], n), b))
books = [b for _, b in sorted(order, key=lambda x: x[0])]
used = [(k, t) for k, t in G if any(b[3] == k for b in books)]  # bo'sh janr tugmasi chiqmasin
bit = {k: 1 << n for n, (k, _) in enumerate(used)}
for b in books: b[3] = bit[b[3]]
root = os.path.dirname(os.path.dirname(D))
ease = sorted(b[6] for b in books if b[6] is not None)
cut = [ease[len(ease) * 7 // 10], ease[len(ease) * 3 // 10]] if ease else [80, 66]
with open(os.path.join(root, 'catalog', 'ar.json'), 'w', encoding='utf-8') as f:
    f.write(json.dumps({'v': 2, 'cut': cut, 'total': len(books), 'genres': [list(g) for g in used], 'books': books}, ensure_ascii=False, separators=(',', ':')))
with open(os.path.join(D, 'tekshirish.txt'), 'w', encoding='utf-8') as f:
    f.write('# Katalogga kirmagan kitoblar (tools/katalog_ar.py yozadi). Ma’qullanganini id bo‘yicha ruxsat.txt ga qo‘shing.\n')
    f.writelines(f'{why}\t{i}\t{t}\t{a}\n' for why, i, t, a in review)
print(len(books), 'kitob,', len(review), 'chiqarildi')
for k, t in used: print(t, sum(b[3] == bit[k] for b in books))
print('hindawi', sum(b[0].startswith('hindawi:') for b in books), 'wikisource', sum(b[0].startswith('wikisource:') for b in books), 'klassik', sum(b[5] for b in books))
