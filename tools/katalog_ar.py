"""Arabcha katalog ro'yxati (catalog/ar.json). Ma'lumot fayllari va tanlov qoidalari: tools/ar/ (policy.md).
Kitob: [id, nom, muallif, janrlar biti, betlar (0: noma'lum), davr (1: klassik, 0: zamonaviy), o'qish yengilligi (0–100, null: noma'lum)]; id "hindawi:<raqam>", "wikisource:<sahifa nomi>" yoki "openiti:<versionUri>".
openiti kitobida 8-element bo'lishi mumkin: fayl qo'shimchasi yoki to'liq yo'l (openiti.py).
top.json dan farqi: id satr (manba shu oldqo'shimchadan bilinadi), 6-element davr, yengillik 7-elementda.
"cut": daraja chegaralari [boshlang'ich, o'rta] — yengillik bo'yicha yuqori 30% boshlang'ich, quyi 30% yuqori daraja. Tartib (tavsiya): avval qo'lda tanlanganlar, mualliflar navbatma-navbat; keyin openiti.tsv, mashhurroqlari oldinroq.
Chiqarib tashlash faqat taqiq.txt bilan (policy.md).
Hindawi (Hindawi Foundation) kitoblari endi safahat.org da; EPUB: downloads.hindawi.org/books/<raqam>.epub. Yangi kitob qo'shish: tegishli txt ga "raqam|nom" qatori.
Betlar va yengillik: tools/ar/hajm.tsv dan (tools/ar/olchov.py yozadi, qiyinlik.md), yozuv bo'lmasa noma'lum.
Ishga tushirish: python3 tools/katalog_ar.py"""
import sys, json, os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ar')
G = [('ad', 'Adabiyot va romanlar'), ('hk', 'Hikoyalar'), ('sh', 'She’riyat'), ('fl', 'Falsafa'), ('tr', 'Tarix'), ('bio', 'Tarjimayi hollar'),
     ('ilm', 'Ilm-fan'), ('til', 'Til va adabiyotshunoslik'), ('aq', 'Din: aqida'), ('fq', 'Din: fiqh'), ('tf', 'Tafsir'), ('hd', 'Hadis'), ('sy', 'Siyrat'),
     ('ts', 'Tasavvuf va axloq'), ('bl', 'Bolalar uchun'), ('sf', 'Sayohat'), ('es', 'Esse'), ('bsh', 'Boshqa mavzular')]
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
deny = [l.split('#')[0].strip().split('|') for l in lines('taqiq.txt')]
size = {}  # id -> (betlar, yengillik yoki None)
if os.path.exists(os.path.join(D, 'hajm.tsv')):
    for l in open(os.path.join(D, 'hajm.tsv'), encoding='utf-8'):
        if l.strip() and not l.startswith('#'):
            p = l.rstrip('\n').split('\t'); size[p[0]] = (int(p[2]), int(p[3]) if p[3] else None)
books, new, review, seen = [], [], [], set()
def add(to, i, title, author, genre, pages, era, ease=None, *place):
    if i in seen: return
    seen.add(i)
    # "muallif" yoki "muallif|nom qismi", aniq id yoki "openiti:<muallif URI>." (shu muallifning hamma kitobi)
    if any(i == d[0] or d[0].endswith('.') and i.startswith(d[0]) or (d[0] in author and (len(d) == 1 or d[1] in title)) for d in deny): return review.append((i, title, author))
    pages, ease = size.get(i, (pages, ease))
    to.append([i, title, author, genre, pages, int(era == 'k'), ease, *place])
for i, title, author, genre, era in read():
    add(books, i, title, author, genre, 0, era)
# tartib: har muallif/bo'limning navbatdagi kitobi, shunda ro'yxat boshi rang-barang bo'ladi
turn, order = {}, []
for n, b in enumerate(books):
    k = b[2] or b[3]; turn[k] = turn.get(k, 0) + 1
    order.append(((turn[k], n), b))
books = [b for _, b in sorted(order, key=lambda x: x[0])]
# OpenITI: mashhurlik (nusxalar va kutubxonalar soni) yuqorisi oldin; bir muallifning keyingi kitoblari pastroqqa suriladi
fame = {}
for l in lines('openiti.tsv'):
    i, title, author, genre, era, pages, f, place = l.split('\t') if l.count('\t') == 7 else l.split('\t') + ['']
    fame[i] = int(f)
    add(new, i, title, author, genre, int(pages), era, None, *([place] if place else []))
turn, order = {}, []
for b in sorted(new, key=lambda b: (-fame[b[0]], b[0])):
    k = b[2] or b[0]; turn[k] = turn.get(k, 0) + 1
    order.append(((-(fame[b[0]] + 1) / turn[k] ** .5, b[0]), b))
books += [b for _, b in sorted(order, key=lambda x: x[0])]
used = [(k, t) for k, t in G if any(b[3] == k for b in books)]  # bo'sh janr tugmasi chiqmasin
bit = {k: 1 << n for n, (k, _) in enumerate(used)}
for b in books: b[3] = bit[b[3]]
root = os.path.dirname(os.path.dirname(D))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from takror import tozala, yuklangan
books, gone = tozala(books, 'ar', yuklangan('ar'))  # bir asar bir necha manbada bo'lsa, bittasi qoladi (tools/takror.py)
ease = sorted(b[6] for b in books if b[6] is not None)
cut = [ease[len(ease) * 7 // 10], ease[len(ease) * 3 // 10]] if ease else [80, 66]
with open(os.path.join(root, 'catalog', 'ar.json'), 'w', encoding='utf-8') as f:
    f.write(json.dumps({'v': 2, 'cut': cut, 'total': len(books), 'genres': [list(g) for g in used], 'books': books}, ensure_ascii=False, separators=(',', ':')))
with open(os.path.join(D, 'tekshirish.txt'), 'w', encoding='utf-8') as f:
    f.write('# taqiq.txt bo‘yicha katalogdan chiqarilgan kitoblar (tools/katalog_ar.py yozadi): id, nom, muallif. Xato chiqqan bo‘lsa, taqiq.txt dagi qatorni aniqlashtiring.\n')
    f.writelines(f'{i}\t{t}\t{a}\n' for i, t, a in sorted(review))
print(len(books), 'kitob,', len(review), 'chiqarildi')
for k, t in used: print(t, sum(b[3] == bit[k] for b in books))
print('hindawi', sum(b[0].startswith('hindawi:') for b in books), 'wikisource', sum(b[0].startswith('wikisource:') for b in books), 'openiti', sum(b[0].startswith('openiti:') for b in books), 'klassik', sum(b[5] for b in books))
