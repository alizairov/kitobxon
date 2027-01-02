"""Kutubxona ro'yxatlaridagi takrorlarni olib tashlaydi: bir asar bitta qoladi — ro'yxatda oldin turgani (eng ommabopi).
Ro'yxatlar allaqachon ommaboplik bo'yicha terilgan (inglizcha: yuklanishlar, ruscha: ko'rishlar, arabcha: mashhurlik), shuning uchun tartib saqlanadi.

Nima takror sanaladi:
- inglizcha: nomi (";", ":", "(" gacha) va birinchi muallif familiyasi bir xil, hajmi yaqin (kichigi kattasining kamida 80 foizi) nashrlar.
  Jild, qism va sonli nashrlar (Vol. 2, Part III, No. 15) hamda muallifsiz to'plamlar va jurnallar faqat to'liq nomi bir xil bo'lsa;
- ruscha: nomi bir xil va Vikiteka sahifasi nomidagi qavsning boshi (muallif) bir xil: turli tarjimon, nashr va "Версия 2" lar;
- arabcha: nomi va muallifi bir xil, manbasi boshqa (Hindawi, Vikimanba, OpenITI) yoki OpenITI'dagi o'sha asarning boshqa nusxasi.
  Bir umumiy nom ostidagi turli risolalar ("رسائل الجاحظ") takror emas;
- saytga qo'shilgan (hammaga ochiq) kitoblar: tools/yuklangan.tsv dagi (til, nom, muallif) katalogdan chiqariladi, yuklangan nusxasi qoladi.

Katalog skriptlari (katalog.py, katalog_ru.py, katalog_ar.py) oxirida shu yerdagi tozala() ni chaqiradi.
Mavjud fayllarni joyida tozalash: python3 tools/takror.py  (keyin python3 tools/best.py va npm run build)."""
import json, os, re, sys, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PART = re.compile(r'\b(vol(ume)?s?|parts?|books?|no|nos|numbers?|series|chapters?|cantos?|acts?|tome)\b\.?\s*[\divxlc]+\b|\b\d{1,4}\b|\b(first|second|third|fourth|fifth|sixth) (series|part|book|volume)\b|\bindex\b|complete works', re.I)
NOAU = {'', 'turli mualliflar', 'muallifi nomalum'}
def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '').lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[ʻʼ’‘'`´\u0640]", '', s).replace('ё', 'е')
    return ' '.join(re.sub(r'[^\w\s]', ' ', s).split())
def sur(a, lang):  # birinchi muallifning familiyasi (arabchada ismning oxirgi bo'lagi)
    a = re.split(r',|،| и ', str(a or ''))[0]
    n = norm(a)
    return n.split(' ')[-1] if n else ''
def article(n): return re.sub(r'^(the|a|an) ', '', n)
def key(b, lang):
    t, a = str(b[1] or ''), sur(b[2], lang)
    full = article(norm(t))
    if lang == 'en':
        if not a or norm(b[2]) in NOAU: return None
        if PART.search(t): return ('f', full, a)
        short = article(norm(re.split(r'[;:(]', t)[0]))
        return ('s', short if len(short) > 3 else full, a)
    if lang == 'ru':
        m = re.match(r'^vikiteka:(.*?)(?:/.*)?$', str(b[0])); base = m.group(1) if m else ''
        p = re.search(r'\(([^()]*)\)\s*$', base)
        who = norm(p.group(1).split(';')[0]) if p else ''
        return ('r', full, who or a) if (who or a) else None
    return ('a', full, a) if a else None
def src(b): return str(b[0]).split(':')[0]
def work(b):  # OpenITI: "0255Jahiz.JaddWaHazl.Shamela...-ara1" -> muallif va asar
    return '.'.join(str(b[0]).split(':', 1)[-1].split('.')[:2])
def same(x, y, lang):
    if lang == 'en':
        p, q = (x[4] if len(x) > 4 else 0), (y[4] if len(y) > 4 else 0)
        return not p or not q or min(p, q) >= .8 * max(p, q)
    if lang == 'ar': return src(x) != src(y) or (src(x) == 'openiti' and work(x) == work(y))
    return True
def tozala(books, lang, taken=()):
    """books: katalog qatorlari ([id, nom, muallif, ...]), ommaboplik tartibida. Qaytaradi: (qolganlari, chiqarilganlari)."""
    taken = {k for k in taken}
    keep, out, seen = [], [], {}
    for b in books:
        if ykey(b[1], b[2], lang) in taken: out.append(b); continue
        k = key(b, lang)
        if k is None: keep.append(b); continue
        if any(same(x, b, lang) for x in seen.get(k, ())): out.append(b); continue
        seen.setdefault(k, []).append(b); keep.append(b)
    return keep, out
def ykey(t, a, lang): return (article(norm(re.split(r'[;:(]', str(t or ''))[0])) or article(norm(t)), sur(a, lang))
def yuklangan(lang):
    p, out = os.path.join(ROOT, 'tools', 'yuklangan.tsv'), set()
    if os.path.exists(p):
        for l in open(p, encoding='utf-8'):
            c = l.rstrip('\n').split('\t')
            if len(c) >= 3 and c[0] == lang and not l.startswith('#'): out.add(ykey(c[1], c[2], lang))
    return out
def main():
    dump = lambda f, x: open(f, 'w', encoding='utf-8').write(json.dumps(x, ensure_ascii=False, separators=(',', ':')))
    C = os.path.join(ROOT, 'catalog')
    allp, topp = os.path.join(C, 'all.json'), os.path.join(C, 'top.json')
    a, t = json.load(open(allp, encoding='utf-8')), json.load(open(topp, encoding='utf-8'))
    keep, out = tozala(a['books'], 'en', yuklangan('en')); gone = {b[0] for b in out}
    a['books'] = keep; t['books'] = [b for b in t['books'] if b[0] not in gone]; t['total'] = len(keep)
    dump(allp, a); dump(topp, t); print('inglizcha:', len(keep), 'qoldi,', len(out), 'chiqarildi')
    for lang in ('ru', 'ar'):
        p = os.path.join(C, lang + '.json'); d = json.load(open(p, encoding='utf-8'))
        keep, out = tozala(d['books'], lang, yuklangan(lang)); d['books'] = keep; d['total'] = len(keep)
        dump(p, d); print({'ru': 'ruscha:', 'ar': 'arabcha:'}[lang], len(keep), 'qoldi,', len(out), 'chiqarildi')
if __name__ == '__main__': main()
