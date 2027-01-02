"""Ruscha katalog ro'yxati (catalog/ru.json): Vikiteka (ru.wikisource.org) dagi ruscha badiiy asarlar, hozirgi imloda.
Manba: tools/ru/vikiteka.tsv (tools/ru/vikiteka.py GitHub Actions'da yig'adi: .github/workflows/katalog-ru.yml). Bu skript tarmoqsiz ishlaydi.
Kitob: [id "vikiteka:<sahifa nomi>", nom, muallif, janrlar biti, betlar, tarjima (1: boshqa tildan ruschaga tarjima, 0: rus adabiyoti), o'qish yengilligi (0–100, null: noma'lum)].
Tanlov: eski imlodagi (ДО) nashrlar, nashrlar ro'yxati sahifalari va bir betga yetmaydigan matnlar kirmaydi; bir asarning bir nechta nashri bo'lsa, bittasi qoladi.
Yengillik: Flesch formulasining ruscha moslamasi (Oborneva): 206,835 − 1,3 × gapdagi so'zlar − 60,1 × so'zdagi bo'g'inlar; matn boshidagi namunadan, taxminiy.
"cut": daraja chegaralari [boshlang'ich, o'rta] — yengillik bo'yicha yuqori 30% boshlang'ich, quyi 30% yuqori daraja.
Tartib: Vikitekada eng ko'p o'qilganlari (12 oylik ko'rishlar), keyin mashhur mualliflar navbatma-navbat, keyin qolganlari.
Ishga tushirish: python3 tools/katalog_ru.py"""
import sys, json, os, re
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ru')
ROOT = os.path.dirname(os.path.dirname(D))
G = [('novel', 'Romanlar'), ('povest', 'Qissalar'), ('story', 'Hikoyalar'), ('drama', 'Pyesalar'), ('poem', 'Dostonlar'), ('tale', 'Ertaklar'), ('kids', 'Bolalar uchun'),
     ('scifi', 'Fantastika'), ('memoir', 'Xotiralar'), ('philosophy', 'Falsafa'), ('travel', 'Sayohat')]  # publitsistika (12 mingta gazeta maqolasi) kitob sanalmaydi
DENY = {'ЭСБЕ', 'МЭСБЕ', 'БСЭ1', 'ЕЭБЕ', 'Лука Мудищев', 'Русские заветные сказки', 'Барков'}  # qomuslar va behayo matnlar kirmaydi (nom yoki familiya)
PAGE = 3400  # bir bet (275 so'z) vikimatnda taxminan shuncha bayt: kirill harfi 2 bayt
MIN = 6000   # bundan kichik matn (ikki betgacha) kitob sanalmaydi
FOREIGN = set('Шекспир Гёте Гете Сервантес Диккенс Гюго Бальзак Верн Твен Лондон Дюма Дойль Конан-Дойль Уэллс Стивенсон Дефо Свифт Скотт Купер По Мопассан Флобер Золя Стендаль Мольер Шиллер Гофман Андерсен Уайльд Киплинг Генри Гейне Байрон Данте Гомер Джером Хаггард Рид Коллинз Ричардсон Сальгари Жаколио Берроуз Бичер-Стоу Рабле Апулей Франс Доде Гамсун Ибсен Стриндберг Сенкевич Мицкевич Шевченко Франко Тагор Вольтер Руссо Дидро Платон Аристотель Ницше Шопенгауэр Кант Гегель Спиноза Декарт Монтень Сенека Цицерон Плутарх Овидий Вергилий Гораций Софокл Еврипид Эсхил Аристофан Лафонтен Перро Гримм Гауф Кэрролл Теккерей Бронте Остин Элиот Готорн Мелвилл Ирвинг Лонгфелло Уитмен Метерлинк Роллан Пруст Цвейг Манн Ремарк Кафка Гашек Чапек Лагерлёф Банг Якобсен Брандес Экоут Рони Троллоп Беллами Стокер Д’Аннунцио Брэстед Крашевский'.split())  # chet el mualliflari: nomida tarjimon ko'rsatilmagan tarjimalar shundan taniladi
# Mashhur mualliflar (familiyasi): ko'rishlar soni bo'lmagan kitoblar shu tartibda oldinga chiqadi
FAMOUS = ('Пушкин Толстой Достоевский Чехов Гоголь Тургенев Лермонтов Булгаков Горький Куприн Бунин Лесков Гончаров Островский Салтыков-Щедрин Грибоедов Некрасов Грин Замятин '
          'Андреев Гаршин Короленко Платонов Зощенко Бабель Ильф Аверченко Тэффи Мамин-Сибиряк Карамзин Фонвизин Герцен Чернышевский Одоевский Аксаков Григорович Писемский Станюкович '
          'Гиляровский Сологуб Белый Мережковский Брюсов Блок Есенин Маяковский Цветаева Гумилёв Беляев Гайдар Бажов Житков Чарская Ершов Жуковский Крылов Даль Загоскин Лажечников '
          'Шекспир Гёте Сервантес Диккенс Гюго Бальзак Верн Твен Лондон Дюма Дойль Уэллс Стивенсон Дефо Свифт Скотт Купер По Мопассан Флобер Золя Стендаль Мольер Шиллер Гофман Андерсен Уайльд Киплинг Генри').split()
def short(name):  # "Иван Сергеевич Тургенев" -> "Иван Тургенев": otasining ismi tushiriladi
    w = name.split()
    if len(w) == 3 and re.search(r'(вич|ьич|вна|чна|ыч|оглы|кызы)$', w[1]): w = [w[0], w[2]]
    return ' '.join(w)
def split(title):  # "Нос (Гоголь)/1842 (СО)" -> asos, ko'rinadigan nom, qavs ichidagi familiya, nashr
    base, _, ed = title.partition('/')
    m = re.match(r'^(.*\S)\s*\(([^()]*)\)$', base)
    return base, (m.group(1) if m else base), (m.group(2).split(';')[0].strip() if m else ''), ed
def load():
    rows = []
    for l in open(os.path.join(D, 'vikiteka.tsv'), encoding='utf-8'):
        if l.startswith('#') or not l.strip(): continue
        p = l.rstrip('\n').split('\t') + [''] * 17
        rows.append(dict(zip('title bytes parts kind genres author translator year quality ru lib ed views asl asw yat first'.split(), p)))
    return rows
def ease(r):
    if not r['asl'] or not r['asw']: return None
    return max(0, min(100, round(206.835 - 1.3 * float(r['asl']) - 60.1 * float(r['asw']))))
def rank_ed(r):  # bir asarning nashrlari ichidan: hozirgi imlo belgisi, sifati, asosiy sahifa, yangiroq yil, kattaroq hajm
    ed = r['_ed']; y = re.search(r'(1[89]\d\d|20\d\d)', ed)
    return ('(СО)' in ed or not ed, int(r['quality'] or 0), not ed, int(y.group(1)) if y else 0, int(r['bytes'] or 0))
def main():
    rows, works, drop = load(), {}, {'tur': 0, 'imlo': 0, 'kichik': 0, 'janr': 0, 'taqiq': 0}
    for r in rows:
        r['_base'], r['_name'], r['_sur'], r['_ed'] = split(r['title'])
        if r['kind'] not in ('text', 'toc'): drop['tur'] += 1; continue
        if r['yat'] == '1' or re.search(r'(^|[ (/])ДО\)?$', r['title']): drop['imlo'] += 1; continue
        if int(r['bytes'] or 0) < MIN and r['kind'] != 'toc': drop['kichik'] += 1; continue
        if not any(g in dict(G) for g in r['genres'].split(',')): drop['janr'] += 1; continue
        if r['_name'] in DENY or r['_sur'] in DENY or re.match(r'(Словарь|Энциклопеди|Указатель|Список)', r['_name']): drop['taqiq'] += 1; continue
        works.setdefault(r['_base'], []).append(r)
    full = {}  # familiya -> to'liq ism (faqat bitta muallifga tegishli familiyalar): muallifi yozilmagan sahifalarda ism shundan olinadi
    for r in rows:
        if r['author'] and r['_sur']: full.setdefault(r['_sur'].split(' и ')[0], set()).add(short(r['author']))
    full = {k: next(iter(v)) for k, v in full.items() if len(v) == 1 and next(iter(v)).split()[-1].replace('ё', 'е') == k.replace('ё', 'е')}
    full['Шишков'] = 'Вячеслав Шишков'  # yagona to'liq yozilgan Шишков (Александр) boshqa odam
    bit = {k: 1 << n for n, (k, _) in enumerate(G)}
    books = []
    for base, eds in works.items():
        r = max(eds, key=rank_ed)
        author = short(r['author']) if r['author'] else full.get(r['_sur']) or ('' if re.fullmatch(r'[а-яё ]+|\d+.*', r['_sur']) else r['_sur'].replace(' и ', ', '))  # kichik harfli qavs (опера, сказка) muallif emas
        size = int(r['bytes'] or 0); parts = int(r['parts'] or 1) or 1
        genres = {g for e in eds for g in e['genres'].split(',') if g in bit}
        views = max(int(e['views'] or 0) for e in eds)
        books.append({'id': 'vikiteka:' + r['title'], 't': r['_name'], 'a': author, 'g': sum(bit[g] for g in genres), 'p': 0 if r['kind'] == 'toc' and size / parts < 1500 else max(1, round(size / PAGE)),  # boblari boshqa sahifadan ulanadigan asar: hajmi noma'lum
                      'tr': int(r['translator'] == '1' or r['_sur'].split(' и ')[0] in FOREIGN), 'e': ease(r), 'v': views, 'q': int(r['quality'] or 0), 'sur': r['_sur'].split(' и ')[0]})
    fame = {s: n for n, s in enumerate(FAMOUS)}
    top = sorted((b for b in books if b['v'] > 0), key=lambda b: (-b['v'], b['id']))
    rest = [b for b in books if b['v'] <= 0]
    # mashhur mualliflar navbatma-navbat (har muallifning kattaroq va sifatliroq asari oldin), keyin qolganlari sifati va hajmi bo'yicha
    turn, order = {}, []
    for b in sorted(rest, key=lambda b: (-b['q'], -min(b['p'], 400), b['id'])):
        k = b['sur']; turn[k] = turn.get(k, 0) + 1
        order.append(((0 if k in fame else 1, turn[k] if k in fame else 0, fame.get(k, 0), -b['q'], -min(b['p'], 400), b['id']), b))
    books = top + [b for _, b in sorted(order, key=lambda x: x[0])]
    if sum(b['e'] is not None for b in books) < len(books) / 2:  # namuna kam kitobdan olingan bo'lsa, daraja ko'rsatilmaydi
        for b in books: b['e'] = None
    es = sorted(b['e'] for b in books if b['e'] is not None)
    cut = [es[len(es) * 7 // 10], es[len(es) * 3 // 10]] if es else [60, 45]
    used = [(k, t) for k, t in G if any(b['g'] & bit[k] for b in books)]
    new = {k: 1 << n for n, (k, _) in enumerate(used)}
    remap = lambda m: sum(new[k] for k, _ in used if m & bit[k])
    out = [[b['id'], b['t'], b['a'], remap(b['g']), b['p'], b['tr'], b['e']] for b in books]
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from takror import tozala, yuklangan
    out, gone = tozala(out, 'ru', yuklangan('ru'))  # bir asarning turli tarjima va nashrlaridan bittasi qoladi (tools/takror.py)
    with open(os.path.join(ROOT, 'catalog', 'ru.json'), 'w', encoding='utf-8') as f:
        f.write(json.dumps({'v': 2, 'cut': cut, 'total': len(out), 'genres': [list(g) for g in used], 'books': out}, ensure_ascii=False, separators=(',', ':')))
    print(len(out), 'kitob;', 'chiqarildi:', drop, '; daraja chegarasi', cut, '; ko‘rishlari bor', len(top), '; tarjima', sum(b[5] for b in out), '; muallifsiz', sum(not b[2] for b in out))
    for k, t in used: print(t, sum(1 for b in out if b[3] & new[k]))
    print([(b[1][:30], b[2]) for b in out[:60]])
if __name__ == '__main__': main()
