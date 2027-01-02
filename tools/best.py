"""Bestsellerlar qatori (catalog/best.json): Kutubxona boshida har tilda chiqadigan saralangan ro'yxat.
Faqat katalogda bor (ochiq yoki litsenziyali) kitoblar kiradi; himoyadagi zamonaviy bestsellerlar kirmaydi.
Inglizcha: tarixdagi eng ko'p sotilgan va eng ko'p o'qilgan asarlar. Sotuv soni: Vikipediyadagi "List of best-selling books" (taxminiy, mln nusxa).
Arabcha: arab dunyosida eng ko'p o'qiladigan asarlar (Hindawi, Vikimanba, OpenITI). O'zbekcha qator ilovadagi UZ_TOP dan olinadi.
Yozuv: en - katalog yozuvi + [sotuv, mln yoki 0]; ar - id. Ishga tushirish: python3 tools/best.py"""
import json
EN = [(98, 200), (11, 100), (996, 0), (3155, 83), (46409, 50), (45, 50), (271, 50), (14838, 45), (17195, 40), (2600, 36), (500, 35), (64317, 30),
      (2145, 26), (289, 25), (76, 20), (1342, 20), (8800, 11), (58585, 11),
      1661, 1184, 135, 2554, 120, 70841, 55, 67098, 16, 236, 514, 113, 345, 84, 1260, 174, 215, 164, 103, 35, 74, 203, 46, 1400, 1399, 28054, 5200, 78,
      67138, 75201, 75011, 69087, 77600, 2500, 132, 1232, 2680, 4507, 59844, 16317, 74878, 20203, 2274]
H, W, O = 'hindawi:', 'wikisource:', 'openiti:'
AR = [H+'29179502', H+'85847308', H+'18636847', H+'62575295', H+'85802403', H+'39429258', H+'96941592', H+'81514680', H+'85804642',  # Najib Mahfuz
      H+'62042949', H+'13052715', H+'37420520', H+'86402625', H+'46094724', H+'91827302', H+'29373683', H+'94061468', H+'74280904', H+'24684962',
      H+'15814636', H+'82068526', H+'72707304', H+'20604026', H+'28493759', H+'61379142', H+'79372917', H+'63950852', H+'90960795', H+'39482082',
      H+'13815802', W+'كليلة ودمنة', W+'مقدمة ابن خلدون', H+'90463596', O+'0449AbuCalaMacarri.RisalatGhufran.JK009234-ara1', O+'0255Jahiz.Bukhala.Shamela0010501-ara1',
      O+'0354Mutanabbi.Diwan.JK007610-ara1', O+'0779IbnBattuta.Rihla.Shamela0011769-ara1', O+'0505Ghazali.IhyaCulumDin.JK000001-ara1', O+'0505Ghazali.Munqidh.JK009330-ara1',
      W+'أيها الولد', O+'0676Nawawi.RiyadSalihin.Shamela0012014-ara1', O+'0709IbnCataAllahSikandari.HikamCataiyya.JK009323-ara1', H+'39571313']
en = {b[0]: b for b in json.load(open('catalog/all.json'))['books']}
ar = {b[0] for b in json.load(open('catalog/ar.json'))['books']}
out = {'v': 1, 'en': [], 'ar': []}
for x in EN:
    i, n = x if isinstance(x, tuple) else (x, 0)
    out['en'].append((en[i] + [None, None])[:6] + [n])  # katalogda yo'q raqam xato beradi; 6-o'rin: o'qish yengilligi (noma'lum bo'lsa null)
for i in AR:
    assert i in ar, i
    out['ar'].append(i)
assert len({b[0] for b in out['en']}) == len(out['en']) and len(set(AR)) == len(AR)
json.dump(out, open('catalog/best.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(out['en']), 'inglizcha;', len(out['ar']), 'arabcha')
