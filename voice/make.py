"""Kitobxon: bobni Kokoro (Apache 2.0) ovozi bilan o'qib, har so'zning vaqtini yozadi.
python voice/make.py voice/src/alice.json <bob raqami> <chiqish papkasi>"""
import sys, json, re, subprocess, os
import numpy as np, soundfile as sf
from kokoro import KPipeline
SR, VOICE = 24000, 'am_michael'
letters = lambda t: sum(c.isalnum() for c in t)
def quotes(t):  # ‘gap’ -> “gap”, apostroflar o'z holicha
    o = ''
    for i, c in enumerate(t):
        a, b = t[i-1:i], t[i+1:i+2]
        if c == '‘': c = '“'
        elif c in "’'":
            if a.isalnum() and b.isalnum(): c = "'"
            elif (not a or a in ' —(“') and b.isalnum(): c = "'" if re.match(r"(tis|twas|em|til)\b", t[i+1:], re.I) else '“'
            elif a in 's' and a and '“' not in o[o.rfind('”')+1:]: c = "'"
            else: c = '”'
        o += c
    def caps(m):  # BOSH HARFLI so'z harflab o'qilmasin
        w = m[0]; h = w.split("'")[0]
        if len(w) > 1 and w.isupper(): return 'I'+w[1:].lower() if h == 'I' else w.lower()
        return w[:-2]+"'s" if w.endswith("'S") else w
    return re.sub(r"[A-Za-z]+(?:'[A-Za-z]+)?", caps, o)
def main(src, n, out):
    ch = json.load(open(src))[n]; pipe = KPipeline(lang_code='a', repo_id='hexgrad/Kokoro-82M')
    parts, O, T, at = [], [], [], 0
    def quiet(s):
        nonlocal at; k = int(s*SR); parts.append(np.zeros(k, np.float32)); at += k
    quiet(.3)
    for li, (off, text, head) in enumerate(ch['lines']):
        text = quotes(text); pos = off
        for r in pipe(text, voice=VOICE, speed=1, split_pattern=None):
            a = r.audio.numpy(); base = at/SR; last = base
            for k in r.tokens:
                m = letters(k.text)
                if m:
                    if k.start_ts is not None: last = max(last, base+k.start_ts)
                    O.append(pos); T.append(last); pos += m
            parts.append(a); at += len(a)
        want = off+letters(text)
        if pos != want: print('HARF FARQI', li, pos-want, text[:80])
        quiet(1 if head else .4 if text.rstrip('”"’\' )')[-1:] in '.!?*' else .15)
    a = np.concatenate(parts); a = a/np.abs(a).max()*.89
    os.makedirs(out, exist_ok=True); sf.write('x.wav', a, SR); f = f"{out}/{ch['hash']}"
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i','x.wav','-ac','1','-b:a','48k',f+'.mp3'], check=True)
    if n == 0:  # sozlamalarda ovozni eshitib ko'rish uchun
        sf.write('h.wav', np.concatenate([r.audio.numpy() for r in pipe('Hello! I will read this book to you.', voice=VOICE)]), SR)
        subprocess.run(['ffmpeg','-y','-loglevel','error','-i','h.wav','-b:a','48k',out+'/hello.mp3'], check=True)
    cs = [round(x*100) for x in T]; d = lambda l: [l[0]]+[b-c for c, b in zip(l, l[1:])]
    json.dump({'o': d(O), 't': d(cs), 'end': round(len(a)/SR-.05, 2), 'voice': VOICE}, open(f+'.json', 'w'), separators=(',', ':'))
    print(ch['hash'], 'daqiqa', round(len(a)/SR/60, 1), "so'z", len(O), 'xavfsiz', np.isfinite(a).all(), O == sorted(O), cs == sorted(cs))
    from faster_whisper import WhisperModel  # tekshiruv: ovozni qayta matnga o'girib solishtiradi
    import difflib
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i','x.wav','-ar','16000','-ac','1','x16.wav'], check=True)
    seg, _ = WhisperModel('base.en', compute_type='int8').transcribe(sf.read('x16.wav', dtype='float32')[0], word_timestamps=True)
    norm = lambda w: re.sub(r'[^a-z0-9]', '', w.lower()); H = [(norm(w.word), w.start) for s in seg for w in s.words]; H = [h for h in H if h[0]]
    R = []; k = 0
    al = ''.join(c for _, t, _ in ch['lines'] for c in t if c.isalnum()).lower()
    for i, o in enumerate(O): R.append(al[o:O[i+1] if i+1 < len(O) else None])
    M = difflib.SequenceMatcher(None, R, [h[0] for h in H], autojunk=False); er = []
    for x, y, z in M.get_matching_blocks():
        er += [abs(T[x+q]-H[y+q][1]) for q in range(z)]
    er.sort(); print('TEKSHIRUV mos %.1f%%' % (len(er)/len(R)*100), 'vaqt farqi: ortacha %.2f, 95%% %.2f, eng katta %.2f' % (er[len(er)//2], er[int(len(er)*.95)], er[-1]))
    for op, a1, a2, b1, b2 in M.get_opcodes():
        if op == 'delete' and a2-a1 > 4 or op == 'replace' and abs((a2-a1)-(b2-b1)) > 6: print('YOQ?', ' '.join(R[a1:a2])[:120], '|', ' '.join(h[0] for h in H[b1:b2])[:120])
main(sys.argv[1], int(sys.argv[2]), sys.argv[3])
