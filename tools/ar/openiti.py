"""OpenITI korpusidan arabcha kitoblar ro'yxati: tools/ar/openiti.tsv yozadi (katalog_ar.py shuni qo'shadi).
Manba: https://github.com/OpenITI (matnlar CC BY-NC-SA 4.0). Metama'lumot (~12 MB) repoga qo'shilmaydi. Fayl bor-yo'qligi git bilan tekshiriladi.
Tanlov: asosiy nusxa (pri), tekshirilmagan OCR emas, nomi arabcha, kamida 1000 so'z, juda katta emas; shia, zaydiy va ibodiy kutubxonalari kirmaydi.
Hindawi matnlari "hindawi:<raqam>" bo'lib chiqadi: server Hindawi'ning o'z EPUB faylini oladi. Qolganlari "openiti:<versionUri>": EPUB brauzerda yig'iladi.
Ustunlar: id, nom, muallif, janr, davr (k: klassik, z: zamonaviy), betlar, mashhurlik, manzil (openiti: fayl qo'shimchasi yoki, qoidaga tushmasa, to'liq yo'l).
Ishga tushirish: python3 tools/ar/openiti.py [metadata.tsv]"""
import collections, csv, io, os, re, subprocess, sys, tempfile, urllib.request
D = os.path.dirname(os.path.abspath(__file__))
META = 'https://raw.githubusercontent.com/OpenITI/kitab-metadata-automation/master/output/OpenITI_Github_clone_metadata_light.csv'
RAW = 'https://raw.githubusercontent.com/OpenITI/'
BANNED = re.compile(r'Shia|EShia|Rafed|Zaydiyya|ShamIbadiyya')  # policy.md: shia va ibodiy asarlar
SHIA_TAG = re.compile(r'(?<![\w@])(_SHICI|_TWELVERS)(?!\w)')  # _SHICI: shia (she'r esa _SHICR)
SHIA_CAT = re.compile('الشيعية|الإمامية|كتب الشيعة')
MAX_CHARS = 18_000_000  # ~45 MB matn, ~12 MB EPUB: server chegarasi (24 MB) va telefon xotirasiga zaxira bilan
PAGE = 250  # bir betdagi so'z (olchov.py bilan bir xil)
AR = re.compile('[\u0621-\u064a]')
# kutubxona turkumi (Shamela@, JK@, ...) -> janr; tartib muhim
CATS = [('sh', 'دواوين|الدواوين|الشعر|^جاهلي$|^أموي$|^عباسي$|^أندلسي$|^مخضرم$|^إسلامي$|^عثماني$|العروض'),
        ('ilm', 'العلوم والطب'), ('sf', 'البلدان|الرحلات|الجغرافيا'), ('tf', 'التفاسير|التفسير|القرآن|القراءات|التجويد|الناسخ والمنسوخ'),
        ('sy', 'السيرة|سيرة'), ('hd', 'الحديث|حديث|العلل|السؤالات|التخريج|المسانيد|الأربعين|المسندة|السنن|الصحاح|المصنفات|مصطلح|مصطح|الضعيفة|الضعفاء|الثقات|رواة|الأمالي'),
        ('til', 'النحو|الصرف|البلاغة والفصاحة|المعاجم|الغريب|اللغة|لغة|اللغوي|الإعراب|صناعة الكتابة|النحوية'),
        ('bio', 'التراجم|الطبقات|الأنساب|تراجم'), ('tr', 'التاريخ|تواريخ|تاريخية|التواريخ|التراث السياسي'),
        ('fq', 'فقه|الفقه|أصول|أصولية|الفتاوى|فقهية|القضاء'), ('aq', 'العقيدة|العقائد|عقدية|الفرق|الملل|الردود'),
        ('ts', 'الأخلاق|الرقاق|الآداب والأذكار|التزكية|التصوف|أبي الدنيا|تفسير الأحلام|الدعوة'),
        ('ad', 'الأدب|الطرائف|القصص|الأمثال')]
TAGS = [('sh', '_SHICR'), ('tf', '_TAFSIR|_QURAN'), ('sy', '_SIRA|_NABI|_SHAMAIL'), ('hd', '_HADITH|_AJZA|_MUSTALAHAT|_CILAL|_SUALAT|_TAKHRIJ'),
        ('fq', '_FIQH|_USUL|_FATAWA|_MASAIL|_QADA|_QAWACID'), ('aq', '_CAQAID|_MILAL|_RUDUD'), ('ts', '_AKHLAQ|_RAQAIQ|_SULUK|_ADHKAR'),
        ('til', '_NAHW|_SARF|_BALAGHA|_LUGHA|_GHARIB|_MACAJIM'), ('sf', '_BULDAN|_JUGHRAFIYA'), ('bio', '_TARAJIM|_TABAQAT|_ASHAB'), ('tr', '_TARIKH'), ('ilm', '_TIBB'), ('ad', '_ADAB|_QISAS|_TARAIF')]
# nomdagi so'zlar: turkum ham, teg ham bo'lmasa (Hindawi va kichik to'plamlar)
TITLES = [('sh', '^ديوان|^شرح ديوان|معلقة|قصيدة|أرجوزة|منظومة|الشعر'), ('tf', 'تفسير|القرآن|القرءان'), ('sy', 'السيرة|سيرة (النبي|الرسول|رسول)'), ('sf', 'رحلة|الرحلة|البلدان'),
          ('ilm', r'(?<!\w)(ال)?(طب|حساب|فلك|هندسة|جبر|نبات|حيوان|كيمياء|أدوية|أغذية|فلاحة|نجوم)(?!\w)|العلمي|العلوم'), ('fl', 'فلسف|منطق|المنطق|الحكمة|أرسطو|أفلاطون|العقل'),
          ('tr', 'تاريخ|التاريخ|أخبار|فتوح'), ('bio', 'ترجمة|طبقات|معجم الشيوخ|مناقب|وفيات'), ('til', 'النحو|الصرف|اللغة|البلاغة|معجم'),
          ('hd', 'حديث|الأحاديث|مسند|الأربعون|أمالي|جزء'), ('fq', 'فقه|الفقه|فتاوى|أحكام'), ('aq', 'عقيدة|العقائد|التوحيد|الإيمان'), ('ts', 'الزهد|الأخلاق|التصوف|الأذكار|الدعاء'), ('ad', 'رواية|مسرحية|قصة|قصص|الأدب')]
FIRST = lambda s: ' '.join(s.split(' :: ')[0].replace('\u200f', '').replace('¶', ' ').split())

def author(s):
    p = [x for x in s.split(' :: ') if AR.search(x)]
    return re.sub(r'\s*\((المتوفى|ت)\b[^)]*\)', '', p[0]).replace('\u200f', '').strip() if p else ''

def genre(tags, title, modern_hindawi):
    cats = [t.split('@', 1)[1] for t in tags if re.match(r'(Shamela|JK|ShamAY|Sham19Y|Sham)@', t)]
    for c in cats:
        for g, rx in CATS:
            if re.search(rx, c): return g
    own = ' '.join(t for t in tags if t.startswith('_'))
    for g, rx in TAGS:
        if re.search(rx, own): return g
    bare = re.sub(r'[\u064b-\u065f\u0670\u0640]', '', title)
    for g, rx in TITLES:
        if re.search(rx, bare): return g
    return 'ad' if modern_hindawi else 'bsh'

def repo(name, tmp):
    """repodagi fayllar ro'yxati (fayllarning o'zi yuklanmaydi)"""
    d = os.path.join(tmp, name)
    c = subprocess.run(['git', 'clone', '-q', '--depth', '1', '--filter=blob:none', '--no-checkout', f'https://github.com/OpenITI/{name}.git', d],
                       capture_output=True, text=True, env={**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'LC_ALL': 'C'})
    if c.returncode:
        if re.search('not found|could not read Username', c.stderr): return set()  # bunday repo yo'q (masalan 9001AH)
        raise SystemExit(c.stderr)  # tarmoq xatosi: ro'yxat jimgina qisqarib qolmasin
    return set(subprocess.run(['git', '-C', d, '-c', 'core.quotePath=false', 'ls-tree', '-r', '--name-only', 'HEAD'], check=True, capture_output=True, text=True).stdout.split('\n'))

def place(r, trees, tmp):
    """to'liq url -> brauzer yig'a oladigan eng qisqa ko'rinish; fayl repoda bo'lmasa None"""
    assert r['url'].startswith(RAW), r['url']
    name, _, path = r['url'][len(RAW):].split('/', 2)
    if name not in trees: trees[name] = repo(name, tmp)
    base = re.sub(r'\.(completed|mARkdown|inProgress)$', '', path)
    path = next((p for p in (path, base + '.mARkdown', base + '.completed', base, base + '.inProgress') if p in trees[name]), None)
    if not path: return None
    v = r['versionUri']; a = v.split('.')[0]
    u = f"data/{a}/{'.'.join(v.split('.')[:2])}/{v}"
    if name == f"{(int(v[:4]) + 24) // 25 * 25:04d}AH" and path in (u, u + '.completed', u + '.mARkdown', u + '.inProgress'): return path[len(u):]
    return f'{name}/master/{path}'

def curated():
    ids = set()
    for f in ('hindawi_mualliflar.txt', 'hindawi_bolimlar.txt'):
        ids |= {'hindawi:' + l.split('|')[0].strip() for l in open(os.path.join(D, f), encoding='utf-8') if l[:1].isdigit()}
    return ids

def main():
    if len(sys.argv) > 1: text = open(sys.argv[1], encoding='utf-8').read()
    else: text = urllib.request.urlopen(META, timeout=300).read().decode('utf-8')
    meta = list(csv.DictReader(io.StringIO(text), delimiter='\t', quoting=csv.QUOTE_NONE))
    versions = collections.Counter(r['book'] for r in meta)
    rows, drop, seen = {}, collections.Counter(), curated()
    trees, tmp = {}, tempfile.mkdtemp()
    for r in sorted(meta, key=lambda r: r['versionUri']):
        title = FIRST(r['title_ar']); tags = r['tags'].split(' :: '); tok = int(r['tok_length'] or 0)
        why = ('ikkilamchi nusxa' if r['status'] != 'pri' else 'OCR' if r['uncorrected_OCR'] != 'False' else 'arabcha nom yo‘q' if not AR.search(title)
               else 'qisqa' if tok < 1000 else 'juda katta' if int(r['char_length']) > MAX_CHARS
               else 'shia/zaydiy/ibodiy to‘plam' if BANNED.match(r['id']) else 'shia tegi' if any(map(SHIA_TAG.fullmatch, tags)) or SHIA_CAT.search(r['tags']) else None)
        if why: drop[why] += 1; continue
        h = re.match(r'Hindawi(\d+)', r['id'])
        i = f'hindawi:{int(h[1])}' if h else 'openiti:' + r['versionUri']
        if i in seen: drop['takror (qo‘lda tanlangan yoki bir xil raqam)'] += 1; continue
        path = '' if h else place(r, trees, tmp)
        if path is None: drop['fayl repoda yo‘q'] += 1; continue
        seen.add(i)
        date = int(r['date'])
        fame = 3 * (versions[r['book']] - 1) + sum(bool(re.match(r'(Shamela|JK|ShamAY|Sham19Y|Sham|GAL)@', t)) for t in tags)
        rows[i] = [i, title, author(r['author_ar']), genre(tags, title, bool(h) and date >= 1300), 'k' if date < 1300 else 'z',
                   str(max(1, round(tok / PAGE))), str(fame), path]
    with open(os.path.join(D, 'openiti.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('# tools/ar/openiti.py yozadi (OpenITI, CC BY-NC-SA 4.0): id nom muallif janr davr betlar mashhurlik manzil\n')
        f.writelines('\t'.join(re.sub(r'[\t\r\n]+', ' ', x) for x in rows[i]) + '\n' for i in sorted(rows))
    print(len(meta), 'yozuv,', len(rows), 'kitob tanlandi (hindawi', sum(i.startswith('hindawi:') for i in rows), ')')
    for k, n in drop.most_common(): print(' chiqarildi:', k, n)
    for k, n in collections.Counter(x[3] for x in rows.values()).most_common(): print(' janr:', k, n)

if __name__ == '__main__': main()
