"""Bestsellerlar qatori (catalog/best.json): Kutubxona boshida har tilda chiqadigan saralangan ro'yxat.
Faqat katalogda bor (ochiq yoki litsenziyali) kitoblar kiradi; himoyadagi zamonaviy bestsellerlar kirmaydi.
Inglizcha: tarixdagi eng ko'p sotilgan va eng ko'p o'qilgan asarlar. Sotuv soni: Vikipediyadagi "List of best-selling books" (taxminiy, mln nusxa).
Arabcha: arab dunyosida eng ko'p o'qiladigan asarlar (Hindawi, Vikimanba, OpenITI). O'zbekcha qator ilovadagi UZ_TOP dan olinadi.
Ruscha: rus adabiyotining eng mashhur asarlari (Vikiteka): nomi va muallif familiyasi bo'yicha catalog/ru.json dan topiladi; katalogda yo'g'i tashlab ketiladi (ro'yxati chiqariladi).
Yozuv: en - katalog yozuvi + [sotuv, mln yoki 0]; ar, ru - id. Ishga tushirish: python3 tools/best.py"""
import json
EN = [(98, 200), (11, 100), (996, 0), (3155, 83), (46409, 50), (45, 50), (271, 50), (14838, 45), (17195, 40), (2600, 36), (500, 35), (64317, 30),
      (2145, 26), (289, 25), (76, 20), (1342, 20), (8800, 11), (58585, 11),
      1661, 1184, 135, 2554, 120, 70841, 55, 67098, 16, 236, 37106, 113, 345, 84, 1260, 174, 215, 164, 103, 35, 74, 203, 46, 1400, 1399, 28054, 5200, 78,
      67138, 75201, 75011, 69087, 77600, 2500, 132, 1232, 2680, 4507, 59844, 16317, 74878, 20203, 2274]
H, W, O = 'hindawi:', 'wikisource:', 'openiti:'
AR = [H+'29179502', H+'85847308', H+'18636847', H+'62575295', H+'85802403', H+'39429258', H+'96941592', H+'81514680', H+'85804642',  # Najib Mahfuz
      H+'62042949', H+'13052715', H+'37420520', H+'86402625', H+'46094724', H+'91827302', H+'29373683', H+'94061468', H+'74280904', H+'24684962',
      H+'15814636', H+'82068526', H+'72707304', H+'20604026', H+'28493759', H+'61379142', H+'79372917', H+'63950852', H+'90960795', H+'39482082',
      H+'13815802', H+'29061736', W+'مقدمة ابن خلدون', H+'90463596', O+'0449AbuCalaMacarri.RisalatGhufran.JK009234-ara1', O+'0255Jahiz.Bukhala.Shamela0010501-ara1',
      O+'0354Mutanabbi.Diwan.JK007610-ara1', O+'0779IbnBattuta.Rihla.Shamela0011769-ara1', O+'0505Ghazali.IhyaCulumDin.JK000001-ara1', O+'0505Ghazali.Munqidh.JK009330-ara1',
      W+'أيها الولد', O+'0676Nawawi.RiyadSalihin.Shamela0012014-ara1', O+'0709IbnCataAllahSikandari.HikamCataiyya.JK009323-ara1', H+'39571313']
RU = [('Преступление и наказание', 'Достоевский'), ('Война и мир', 'Толстой'), ('Анна Каренина', 'Толстой'), ('Мастер и Маргарита', 'Булгаков'), ('Евгений Онегин', 'Пушкин'), ('Герой нашего времени', 'Лермонтов'),
      ('Мёртвые души', 'Гоголь'), ('Отцы и дети', 'Тургенев'), ('Братья Карамазовы', 'Достоевский'), ('Идиот', 'Достоевский'), ('Капитанская дочка', 'Пушкин'), ('Обломов', 'Гончаров'),
      ('Двенадцать стульев', 'Ильф'), ('Золотой телёнок', 'Ильф'), ('Собачье сердце', 'Булгаков'), ('Белая гвардия', 'Булгаков'), ('Мы', 'Замятин'), ('Ревизор', 'Гоголь'), ('Горе от ума', 'Грибоедов'),
      ('Вишнёвый сад', 'Чехов'), ('Палата № 6', 'Чехов'), ('Тарас Бульба', 'Гоголь'), ('Шинель', 'Гоголь'), ('Пиковая дама', 'Пушкин'), ('Дубровский', 'Пушкин'), ('Муму', 'Тургенев'), ('Гроза', 'Островский'),
      ('Бесы', 'Достоевский'), ('Воскресение', 'Толстой'), ('Детство', 'Толстой'), ('Хаджи-Мурат', 'Толстой'), ('Алые паруса', 'Грин'), ('Гранатовый браслет', 'Куприн'), ('Олеся', 'Куприн'), ('Яма', 'Куприн'),
      ('На дне', 'Горький'), ('Мать', 'Горький'), ('Левша', 'Лесков'), ('Очарованный странник', 'Лесков'), ('Господа Головлёвы', 'Салтыков-Щедрин'), ('История одного города', 'Салтыков-Щедрин'),
      ('Что делать?', 'Чернышевский'), ('Записки из подполья', 'Достоевский'), ('Белые ночи', 'Достоевский'), ('Игрок', 'Достоевский'), ('Демон', 'Лермонтов'), ('Мцыри', 'Лермонтов'), ('Вий', 'Гоголь'), ('Нос', 'Гоголь'),
      ('Дама с собачкой', 'Чехов'), ('Каштанка', 'Чехов'), ('Три сестры', 'Чехов'), ('Чайка', 'Чехов'), ('Дядя Ваня', 'Чехов'), ('Человек в футляре', 'Чехов'), ('Кому на Руси жить хорошо', 'Некрасов'),
      ('Конёк-горбунок', 'Ершов'), ('Аэлита', 'Толстой'), ('Бегущая по волнам', 'Грин'), ('Поединок', 'Куприн'), ('Дворянское гнездо', 'Тургенев'), ('Ася', 'Тургенев'), ('Записки охотника', 'Тургенев'),
      ('Смерть Ивана Ильича', 'Толстой'), ('Крейцерова соната', 'Толстой'), ('Казаки', 'Толстой'), ('Роковые яйца', 'Булгаков'), ('Недоросль', 'Фонвизин'), ('Бедная Лиза', 'Карамзин'), ('Бесприданница', 'Островский'),
      ('Медный всадник', 'Пушкин'), ('Руслан и Людмила', 'Пушкин'), ('Повести Белкина', 'Пушкин'), ('Вечера на хуторе близ Диканьки', 'Гоголь'), ('Обыкновенная история', 'Гончаров'), ('Детство', 'Горький')]
en = {b[0]: b for b in json.load(open('catalog/all.json'))['books']}
ar = {b[0] for b in json.load(open('catalog/ar.json'))['books']}
nr = lambda t: t.lower().replace('ё', 'е').replace('№ ', '№').strip()
ru, miss, skip = {}, [], []
for b in json.load(open('catalog/ru.json', encoding='utf-8'))['books']: ru.setdefault((nr(b[1]), nr(b[2]).split(',')[0].split(' ')[-1]), b[0])  # (nom, birinchi muallif familiyasi) -> id; ro'yxatda oldin turgani
out = {'v': 1, 'en': [], 'ar': [], 'ru': []}
for t, a in RU:
    i = ru.get((nr(t), nr(a)))
    if i and i not in out['ru']: out['ru'].append(i)
    else: miss.append(t + ' (' + a + ')')
for x in EN:
    i, n = x if isinstance(x, tuple) else (x, 0)
    if i not in en: skip.append(i); continue  # saytga yuklangan nusxasi bor kitob katalogdan chiqarilgan (tools/takror.py): u «Saytga qo‘shilgan kitoblar»da turadi
    out['en'].append((en[i] + [None, None])[:6] + [n])  # katalogda yo'q raqam xato beradi; 6-o'rin: o'qish yengilligi (noma'lum bo'lsa null)
for i in AR:
    if i not in ar: skip.append(i); continue
    out['ar'].append(i)
assert len({b[0] for b in out['en']}) == len(out['en']) and len(set(AR)) == len(AR)
json.dump(out, open('catalog/best.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(out['en']), 'inglizcha;', len(out['ar']), 'arabcha;', len(out['ru']), 'ruscha; ruscha katalogda topilmadi:', miss, '; katalogda yo‘q (yuklangan nusxasi bor):', skip)
