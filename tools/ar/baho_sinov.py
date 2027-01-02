"""Sinov: arabcha katalog kitoblariga ochiq manbalarda (Open Library, Google Books) baho bormi. Natija faqat logga chiqadi."""
import json, random, re, time, urllib.parse, urllib.request
b = json.load(open('catalog/ar.json', encoding='utf-8'))['books']
random.seed(7)
S = b[:60] + random.sample([x for x in b[60:] if x[0].startswith('hindawi')], 50) + random.sample([x for x in b if x[0].startswith('openiti')], 40)
bare = lambda t: re.sub(r'[\u064b-\u065f\u0670\u0640]', '', t)
def get(u):
    err = ''
    for i in range(3):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'sarvaraq-katalog-sinov/1.0'}), timeout=40))
        except Exception as e:
            err = e; time.sleep(3 + 4 * i)
    return {'err': str(err)}
ol = gb = olr = errs = 0
for x in S:
    t = bare(x[1]).split(':')[0].strip(); a = bare(x[2]).split('،')[0].strip()
    j = get('https://openlibrary.org/search.json?' + urllib.parse.urlencode({'title': t, 'author': a, 'fields': 'title,author_name,ratings_average,ratings_count,readinglog_count', 'limit': 5}))
    d = j.get('docs') or []; errs += 'err' in j
    r = max(d, key=lambda y: y.get('ratings_count') or 0) if d else {}
    ol += bool(d); olr += bool(r.get('ratings_count'))
    g = get('https://www.googleapis.com/books/v1/volumes?' + urllib.parse.urlencode({'q': f'intitle:"{t}" inauthor:"{a}"', 'maxResults': 5, 'fields': 'items(volumeInfo(title,authors,averageRating,ratingsCount))'}))
    gi = [v['volumeInfo'] for v in g.get('items') or [] if v['volumeInfo'].get('ratingsCount')]; errs += 'err' in g
    gb += bool(gi)
    print(x[0][:28], '|', t[:30], '|', a[:20], '| OL', len(d), r.get('ratings_average'), r.get('ratings_count'), r.get('readinglog_count'), '| GB', [(v.get('averageRating'), v.get('ratingsCount')) for v in gi[:2]], j.get('err', '') or g.get('err', ''), flush=True)
    time.sleep(1)
print('JAMI', len(S), 'OL topildi', ol, 'OL baholi', olr, 'GB baholi', gb, 'xato', errs)
