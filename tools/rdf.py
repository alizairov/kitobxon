"""Gutenberg RDF arxividan har bir inglizcha kitob: raqam, o'qish yengilligi bali, yuklanishlar soni, matn hajmi (bayt), EPUB hajmi (rasmli, rasmsiz)."""
import re, sys, tarfile
n = 0
with tarfile.open(sys.argv[1], 'r|bz2') as t, open(sys.argv[2], 'w') as out:
    for m in t:
        k = re.search(r'pg(\d+)\.rdf$', m.name)
        if not k: continue
        x = t.extractfile(m).read().decode('utf-8', 'replace')
        if '>en</rdf:value>' not in x: continue
        sc = re.search(r'Reading ease score:\s*(-?[\d.]+)', x); dl = re.search(r'<pgterms:downloads[^>]*>(\d+)<', x)
        size = {}
        for u, f in re.findall(r'<pgterms:file rdf:about="([^"]+)">(.*?)</pgterms:file>', x, re.S):
            e = re.findall(r'<dcterms:extent[^>]*>(\d+)<', f)
            if e: size[u] = int(e[0])
        pick = lambda *p: next((v for q in p for u, v in size.items() if re.search(q, u)), '')
        out.write('\t'.join(map(str, [k[1], sc[1] if sc else '', dl[1] if dl else 0, pick(r'\.txt\.utf-8$', r'-0\.txt$', r'-8\.txt$', r'\.txt$'),
            pick(r'\.epub3\.images$', r'\.epub\.images$'), pick(r'\.epub\.noimages$')])) + '\n'); n += 1
print(n)
