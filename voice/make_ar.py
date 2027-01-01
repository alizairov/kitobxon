"""Arabcha tayyor ovoz: Chatterbox Multilingual v3 (MIT) + sintetik namuna (Supertonic M1, haqiqiy odam emas).
  prep W            - bo'laklar, CATT tashkil, shardlar           refs W / pickref W - namuna ovozni tanlash
  shard W I         - bo'laklarni o'qish, Whisper bilan tekshirish, qayta urinish
  assemble W        - boblarni yig'ish (mp3 + so'z vaqtlari), hisobot
Sozlama: voice/ar-run.json, matn: voice/src-ar/*.json, natija: voice/ar/"""
import sys, os, re, json, glob, time, difflib, subprocess, shutil
import numpy as np

CFG = json.load(open('voice/ar-run.json'))
OUT, REF = 'voice/ar', 'voice/ar/ref.wav'
APPROVED = 'voice/ar-approved.mp3'          # ega tasdiqlagan namuna
VOICE = 'chatterbox-ar-m1'
REF_TEXT = "اَلْعِلْمُ نُورٌ يَهْدِي الْإِنْسَانَ إِلَى الْحَقِّ، وَالْحِكْمَةُ ضَالَّةُ الْمُؤْمِنِ."
HELLO = "مَرْحَبًا! سَأَقْرَأُ لَكَ هَذَا الْكِتَابَ."
MARKS = '\u064b-\u065f\u0670'
SEEDS = (7, 17, 27, 37)
MAXW = 22

bare = lambda t: re.sub(f'[{MARKS}\u0640]', '', t)
def norm(t):
    t = re.sub('[أإآٱ]', 'ا', bare(t)).replace('ى', 'ي').replace('ة', 'ه').replace('ؤ', 'و').replace('ئ', 'ي').replace('ء', '')
    return re.sub('[^\u0621-\u064a0-9]', '', t)
def jload(f): return json.load(open(f))
def jsave(x, f): json.dump(x, open(f, 'w'), ensure_ascii=False, indent=1)
def book(): return [c for f in sorted(glob.glob('voice/src-ar/*.json')) for c in jload(f)['chapters']]

# ---------- bo'laklar ----------
def tidy(t): return re.sub(r'\s+', ' ', re.sub('[\u200c-\u200f\u202a-\u202e\u2066-\u2069\u00ad]', '', t))

def split_block(words):
    """Gap oxirida, uzun gapda vergul/nuqtali vergulda bo'linadi; juda qisqa bo'laklar qo'shnisiga ulanadi."""
    sents, cur = [], []
    for w in words:
        cur.append(w)
        if re.search('[.!?؟]', w[2]): sents.append(cur); cur = []
    if cur: sents.append(cur)
    def cut(s):
        if len(s) <= MAXW: return [s]
        c = [i for i in range(5, len(s) - 4) if re.search('[،؛:—]', s[i - 1][2])]
        k = min(c, key=lambda i: abs(i - len(s) / 2)) if c else len(s) // 2
        return cut(s[:k]) + cut(s[k:])
    parts = [p for s in sents for p in cut(s)]
    out = []
    for p in parts:
        if out and (len(p) < 4 or len(out[-1]) < 4) and len(out[-1]) + len(p) <= MAXW + 3: out[-1] = out[-1] + p
        else: out.append(p)
    return out

def units_of(c):
    U, carry = [], []
    for bi, b in enumerate(c['blocks']):
        words = [[o, tidy(w), tidy(t)] for o, w, t in b['w']]
        if not words: continue
        if len(words) == 1 and len(bare(words[0][1])) == 1: carry += words; continue  # "(أ)" kabi raqamlash keyingisiga qo'shiladi
        head = bool(b['head']) or (bi == 0 and len(words) <= 3)
        parts = [words] if head else split_block(words)
        if carry: parts[0] = carry + parts[0]; carry = []
        for k, p in enumerate(parts):
            tail = p[-1][2]
            pause = 1.1 if head else .8 if k == len(parts) - 1 else .6 if re.search('[.!?؟]', tail) else .3 if re.search('[،؛:]', tail) else .2
            U.append({'id': f"{c['n']:02d}-{len(U):03d}", 'n': c['n'], 'hash': c['hash'], 'words': p, 'head': head, 'pause': pause})
    if carry and U: U[-1]['words'] += carry
    return U

# ---------- tashkil ----------
def letters_marks(w):
    L = []
    for ch in w.replace('\u0640', ''):
        if re.match(f'[{MARKS}]', ch) and L: L[-1][1] += ch
        else: L.append([ch, ''])
    return L
def merge(printed, auto):
    """Kitobda bosilgan harakat saqlanadi, qolgani CATT'dan."""
    p, a = letters_marks(printed), letters_marks(auto)
    if [x[0] for x in p] != [x[0] for x in a]: return printed
    out = ''
    for (c, pm), (_, am) in zip(p, a):
        vowel = lambda m: m.replace('\u0651', '')
        sh = '\u0651' if '\u0651' in pm + am else ''
        out += c + sh + (vowel(pm) or vowel(am))
    return out
def vocalize(U, model):
    n = 0
    for u in U:
        W, i, new = u['words'], 0, []
        while i < len(W):
            j = i + 1
            while j < len(W) and not W[j - 1][2].strip(): j += 1
            src = [bare(w[1]) for w in W[i:j]]
            got = model.do_tashkeel(' '.join(src), verbose=False).split() if all(re.fullmatch('[\u0621-\u064a]+', s) for s in src) else []
            if len(got) != len(src): got = [w[1] for w in W[i:j]]; n += 1
            new += [merge(w[1], g) for w, g in zip(W[i:j], got)]
            i = j
        u['tts'] = new
    return n

def prep(work):
    os.makedirs(work, exist_ok=True)
    chapters = book()
    if CFG['mode'] == 'pilot': chapters = [c for c in chapters if c['n'] in CFG['pilot_chapters']]
    U = [u for c in chapters for u in units_of(c)]
    variants = ['catt', 'printed'] if CFG['mode'] == 'pilot' else [CFG['variant']]
    jobs = []
    for v in variants:
        V = json.loads(json.dumps(U))
        if v == 'catt':
            from catt_tashkeel import CATTEncoderOnly
            print('CATT qo‘llanmagan bo‘laklar soni:', vocalize(V, CATTEncoderOnly()))
        else:
            for u in V: u['tts'] = [w[1] for w in u['words']]
        for u in V: u['variant'] = v
        jobs += V
    if CFG['mode'] != 'pilot' and not os.path.exists(OUT + '/hello.mp3'):
        jobs.append({'id': 'hello', 'n': -1, 'hash': 'hello', 'variant': variants[0], 'head': False, 'pause': .3,
                     'words': [[i, bare(w), ' '] for i, w in enumerate(HELLO.split())], 'tts': HELLO.split()})
    N = CFG['shards']
    load, shards = [0] * N, [[] for _ in range(N)]
    for u in sorted(jobs, key=lambda u: -sum(len(bare(w[1])) + 1 for w in u['words'])):
        k = load.index(min(load)); shards[k].append(u); load[k] += sum(len(bare(w[1])) + 1 for w in u['words']) + 12
    jsave(shards, work + '/shards.json')
    print('bo‘laklar', len(jobs), 'shardlar', N, 'harf yuklamasi', min(load), max(load))

# ---------- namuna ovoz ----------
def refs(work):
    import soundfile as sf
    from supertonic import TTS
    tts = TTS(auto_download=True); st = tts.get_voice_style(voice_name='M1')
    for k in range(4):
        np.random.seed(k)
        w = tts.synthesize(REF_TEXT, voice_style=st, lang='ar', total_steps=12, speed=1.0)[0]
        sf.write(f'{work}/ref-st{k}.wav', np.asarray(w).reshape(-1), tts.sample_rate)

def load_tts():
    import torch
    from huggingface_hub import snapshot_download, HfApi
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS as C
    torch.set_num_threads(os.cpu_count())
    rev = CFG.get('revision') or HfApi().model_info('ResembleAI/chatterbox').sha
    d = snapshot_download('ResembleAI/chatterbox', revision=rev, allow_patterns=['ve.pt', 't3_mtl23ls_v3.safetensors', 's3gen.pt', 'grapheme_mtl_merged_expanded_v1.json', 'conds.pt', 'Cangjie5_TC.json'])
    print('model reviziyasi', rev)
    return C.from_local(__import__('pathlib').Path(d), 'cpu', t3_model='v3'), rev

def whisper():
    from faster_whisper import WhisperModel
    return WhisperModel('medium', compute_type='int8', cpu_threads=os.cpu_count())

def speaker(m, wav, sr):
    import librosa
    e = m.ve.embeds_from_wavs([librosa.resample(np.asarray(wav, np.float32), orig_sr=sr, target_sr=16000)], sample_rate=16000).mean(axis=0)
    return e / np.linalg.norm(e)

def gen(m, text, seed):
    import torch
    torch.manual_seed(seed)
    return m.generate(text, language_id='ar', exaggeration=0.4, cfg_weight=0.5, temperature=0.7).numpy().reshape(-1)

def pickref(work):
    """Tasdiqlangan namunaning asl 'ref' fayli saqlanmagan. Bir necha nomzoddan ovozi tasdiqlanganiga eng yaqini tanlanadi."""
    import librosa, soundfile as sf
    m, rev = load_tts(); whisper()  # keshni to'ldiradi
    ap = librosa.load(APPROVED, sr=m.sr)[0]
    sf.write(f'{work}/ref-approved.wav', ap[:int(11 * m.sr)], m.sr)
    target = speaker(m, ap, m.sr)
    f0 = lambda a: float(np.nanmedian(librosa.pyin(librosa.resample(a, orig_sr=m.sr, target_sr=16000), fmin=60, fmax=400, sr=16000)[0]))
    text = "الْمَوْجُودُ الْأَوَّلُ هُوَ السَّبَبُ الْأَوَّلُ لِوُجُودِ سَائِرِ الْمَوْجُودَاتِ كُلِّهَا، وَهُوَ بَرِيءٌ مِنْ جَمِيعِ أَنْحَاءِ النَّقْصِ."
    res = {'approved_f0': round(f0(ap)), 'approved_halves_sim': round(float(speaker(m, ap[:len(ap) // 2], m.sr) @ speaker(m, ap[len(ap) // 2:], m.sr)), 3)}
    default = m.conds
    res['default_voice_sim'] = round(float(speaker(m, gen(m, text, 7), m.sr) @ target), 3)
    for f in sorted(glob.glob(f'{work}/ref-*.wav')):
        m.prepare_conditionals(f, exaggeration=0.4)
        a = [gen(m, text, s) for s in (7, 17)]
        res[os.path.basename(f)] = {'sim': round(float(np.mean([speaker(m, x, m.sr) @ target for x in a])), 3), 'f0': round(float(np.mean([f0(x) for x in a])))}
    # asl usul (Supertonic klipi) ustun; tasdiqlangan namunadan olingan klip faqat sezilarli yaqinroq bo'lsa
    score = lambda k: res[k]['sim'] - abs(res[k]['f0'] - res['approved_f0']) / 400
    names = [k for k in res if k.startswith('ref-')]
    best = max(names, key=score); st = max((k for k in names if k.startswith('ref-st')), key=score)
    if score(best) - score(st) < .02: best = st
    res['chosen'] = best; res['revision'] = rev
    os.makedirs(OUT, exist_ok=True); shutil.copyfile(f'{work}/{best}', REF)
    jsave(res, OUT + '/ref.json'); shutil.copyfile(REF, work + '/ref.wav'); print('REF', json.dumps(res))

# ---------- o'qish va tekshirish ----------
def trim(a, sr):
    f = int(sr * .02); n = len(a) // f
    e = np.sqrt((a[:n * f].reshape(n, f) ** 2).mean(axis=1))
    on = np.where(e > max(e.max() * .03, 1e-4))[0]
    if not len(on): return a[:0]
    keep, last = [], None
    for i in on:
        if last is not None:
            gap = i - last - 1
            if gap > 35: keep += list(range(last + 1, last + 14)) + list(range(i - 13, i))  # 0.7 s dan uzun jimlik qisqaradi
            else: keep += list(range(last + 1, i))
        keep.append(i); last = i
    head = a[max(0, on[0] * f - int(.03 * sr)):on[0] * f]
    tail = a[(on[-1] + 1) * f:(on[-1] + 1) * f + int(.08 * sr)]
    return np.concatenate([head] + [a[i * f:(i + 1) * f] for i in keep] + [tail])

def fade(a, sr):
    k = min(int(.012 * sr), len(a) // 2); r = np.linspace(0, 1, k, dtype=np.float32)
    a = a.copy(); a[:k] *= r; a[-k:] *= r[::-1]; return a

def level(a, sr):  # hamma bo'lak bir xil balandlikda
    f = int(sr * .02); n = len(a) // f
    e = np.sqrt((a[:n * f].reshape(n, f) ** 2).mean(axis=1)); v = e[e > e.max() * .1]
    return a * min(.095 / max(float(np.sqrt((v ** 2).mean())), 1e-5), .97 / max(float(np.abs(a).max()), 1e-5))

def lev(a, b):
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1): p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[-1]

def check(wm, a, sr, words):
    import librosa
    seg, _ = wm.transcribe(librosa.resample(a, orig_sr=sr, target_sr=16000), language='ar', beam_size=5, word_timestamps=True, condition_on_previous_text=False)
    H = [(norm(w.word), w.start, w.end) for s in seg for w in s.words]; H = [h for h in H if h[0]]
    S = [norm(w) for w in words]
    sc, hc = ''.join(S), ''.join(h[0] for h in H)
    times = [(s + (e - s) * k / len(w)) for w, s, e in H for k in range(len(w))]
    pos = {}
    for x, y, z in difflib.SequenceMatcher(None, sc, hc, autojunk=False).get_matching_blocks():
        for q in range(z): pos[x + q] = y + q
    at, missing, start, ends = 0, [], [], []
    for i, w in enumerate(S):
        got = [k for k in range(at, at + len(w)) if k in pos]
        if w and len(got) / len(w) < .5: missing.append(i)
        if got and len(got) / len(w) >= .5:
            start.append(max(0.0, times[pos[got[0]]] - (got[0] - at) * .07))
            k = pos[got[-1]]
            for hw in H:
                if k < len(hw[0]): ends.append(hw[2]); break
                k -= len(hw[0])
        else: start.append(None); ends.append(None)
        at += len(w)
    edits = lev(sc, hc)
    wer = lev(S, [h[0] for h in H])
    ok = not missing and edits <= max(2, round(.10 * len(sc)))
    return {'ok': ok, 'missing': missing, 'cer': round(edits / max(len(sc), 1), 3), 'werr': wer, 'start': start,
            'last_end': ends[-1] if ends else None, 'heard': ' '.join(h[0] for h in H)}

def say_one(m, wm, sr, words, tts_words, tails):
    """4 tagacha urug' (seed); eng yaxshisi qaytadi."""
    text = ''.join(w + t for w, t in zip(tts_words, tails)).strip()
    best, tries, first = None, 0, None
    for seed in SEEDS:
        t0 = time.time()
        a = level(trim(gen(m, text, seed), sr), sr)
        gen_s = time.time() - t0
        r = check(wm, a, sr, words) if len(a) > sr // 4 else {'ok': False, 'missing': list(range(len(words))), 'cer': 1, 'werr': len(words), 'start': [None] * len(words), 'last_end': None, 'heard': ''}
        tries += 1
        if r['last_end'] and (len(words) - 1) not in r['missing'] and len(a) / sr - r['last_end'] > .7:
            a = a[:int((r['last_end'] + .35) * sr)]  # oxiridagi ortiqcha tovush
        r.update(seed=seed, gen_s=round(gen_s, 1), dur=round(len(a) / sr, 2))
        first = first or {k: r[k] for k in ('cer', 'werr', 'ok')} | {'missing': len(r['missing'])}
        key = (not r['ok'], len(r['missing']), r['cer'])
        if best is None or key < best[0]: best = (key, a, r)
        print(f"  seed {seed} ok={r['ok']} tushgan={len(r['missing'])} cer={r['cer']} {r['dur']}s", flush=True)
        if r['ok']: break
    return best[1], best[2], tries, first

def say_unit(m, wm, sr, u, depth=0):
    words = [w[1] for w in u['words']]; tails = [w[2] for w in u['words']]; tw = u['tts']
    a, r, tries, first = say_one(m, wm, sr, words, tw, tails)
    if r['ok'] or depth or len(words) < 8: return a, r, tries, first
    c = [i for i in range(3, len(words) - 2) if tails[i - 1].strip()]
    k = min(c, key=lambda i: abs(i - len(words) / 2)) if c else len(words) // 2
    parts = [say_one(m, wm, sr, words[i:j], tw[i:j], tails[i:j]) for i, j in ((0, k), (k, len(words)))]
    tries += sum(p[2] for p in parts)
    miss = parts[0][1]['missing'] + [k + i for i in parts[1][1]['missing']]
    n = [len(''.join(map(norm, words[:k]))), len(''.join(map(norm, words[k:])))]
    cer = round(sum(p[1]['cer'] * x for p, x in zip(parts, n)) / max(sum(n), 1), 3)
    if (len(miss), cer) >= (len(r['missing']), r['cer']): return a, r, tries, first
    gap = np.zeros(int(sr * .18), np.float32); off = len(parts[0][0]) / sr + .18
    A = np.concatenate([fade(parts[0][0], sr), gap, fade(parts[1][0], sr)])
    R = {'ok': all(p[1]['ok'] for p in parts), 'missing': miss, 'cer': cer, 'werr': sum(p[1]['werr'] for p in parts),
         'start': parts[0][1]['start'] + [None if x is None else x + off for x in parts[1][1]['start']], 'split': True,
         'seed': [p[1]['seed'] for p in parts], 'gen_s': sum(p[1]['gen_s'] for p in parts), 'dur': round(len(A) / sr, 2),
         'heard': ' / '.join(p[1]['heard'] for p in parts)}
    return A, R, tries, first

def word_times(start, words, dur):
    """Topilmagan so'zlar vaqti harf soniga mutanosib bo'lib to'ldiriladi; vaqtlar doim o'sadi."""
    n = [max(len(norm(w)), 1) for w in words]; cum = np.concatenate([[0], np.cumsum(n)])
    X, Y = [0], [0.0]
    for i, t in enumerate(start):
        if t is not None and t >= Y[-1] and t < dur and cum[i] > X[-1]: X.append(cum[i]); Y.append(t)
        elif t is not None and i == 0: Y[0] = min(t, dur)
    X.append(cum[-1]); Y.append(max(dur - .05, Y[-1]))
    T = np.interp(cum[:-1], X, Y)
    for i in range(1, len(T)): T[i] = max(T[i], T[i - 1] + .02)
    return [round(float(x), 3) for x in T]

def shard(work, I):
    import soundfile as sf
    units = jload(work + '/shards.json')[int(I)]
    units.sort(key=lambda u: (u['variant'], u['id']))
    os.makedirs('out', exist_ok=True)
    m, _ = load_tts(); wm = whisper(); sr = m.sr
    m.prepare_conditionals(REF if os.path.exists(REF) else work + '/ref.wav', exaggeration=0.4)
    import librosa
    target = speaker(m, librosa.load(APPROVED, sr=sr)[0], sr)
    t0 = time.time()
    for k, u in enumerate(units):
        if time.time() - t0 > 5.2 * 3600: print('VAQT TUGADI, qolgan bo‘laklar:', len(units) - k); break
        print(f"[{k + 1}/{len(units)}] {u['variant']} {u['id']} {len(u['words'])} so'z", flush=True)
        a, r, tries, first = say_unit(m, wm, sr, u)
        a = fade(a, sr); words = [w[1] for w in u['words']]
        r.update(tries=tries, first=first, times=word_times(r.pop('start'), words, len(a) / sr))
        r['sim'] = round(float(speaker(m, a, sr) @ target), 3) if len(a) > sr else None
        f = f"out/{u['variant']}_{u['id']}"
        sf.write(f + '.flac', a, sr)
        jsave(dict(u, **r), f + '.json')

# ---------- yig'ish ----------
def assemble(work):
    import soundfile as sf, librosa
    shards = jload(work + '/shards.json')
    all_units = [u for s in shards for u in s]
    pilot = CFG['mode'] == 'pilot'
    done = {}
    for f in glob.glob('out/*.json'):  # to'xtatilgan ishdan chala fayl qolsa, hisobga olinmaydi
        try: jload(f); sf.info(f[:-5] + '.flac'); done[os.path.basename(f)[:-5]] = f
        except Exception as e: print('chala bo‘lak', f, e)
    groups = {}
    for u in all_units: groups.setdefault((u['variant'], u['n'], u['hash']), []).append(u)
    report, failed = [], []
    for (v, n, h), U in sorted(groups.items()):
        U.sort(key=lambda u: u['id'])
        out = f'voice/ar-pilot/{v}' if pilot else OUT
        os.makedirs(out, exist_ok=True)
        lost = [u['id'] for u in U if f"{v}_{u['id']}" not in done]
        if lost: failed.append({'chapter': n, 'variant': v, 'reason': 'o‘qilmagan bo‘laklar', 'done_units': len(U) - len(lost), 'all_units': len(U), 'units': lost}); continue
        R = [jload(done[f"{v}_{u['id']}"]) for u in U]
        parts, O, T, at = [], [], [], 0
        sr = sf.info(done[f"{v}_{U[0]['id']}"][:-5] + '.flac').samplerate
        def quiet(s):
            nonlocal at; k = int(s * sr); parts.append(np.zeros(k, np.float32)); at += k
        quiet(.3)
        for r in R:
            a = sf.read(done[f"{v}_{r['id']}"][:-5] + '.flac', dtype='float32')[0]
            O += [w[0] for w in r['words']]; T += [at / sr + t for t in r['times']]
            parts.append(a); at += len(a); quiet(r['pause'])
        a = np.concatenate(parts)
        words = sum(len(r['words']) for r in R)
        miss = sum(len(r['missing']) for r in R)
        row = {'chapter': n, 'variant': v, 'hash': h, 'words': words, 'units': len(R), 'duration_s': round(len(a) / sr, 1),
               'wer_pct': round(100 * sum(r['werr'] for r in R) / words, 2), 'missing_words': miss, 'missing_pct': round(100 * miss / words, 2),
               'failed_units': [{'id': r['id'], 'cer': r['cer'], 'missing': [r['words'][i][1] for i in r['missing']], 'text': ' '.join(w[1] for w in r['words']), 'heard': r['heard']} for r in R if not r['ok']],
               'retries': sum(r['tries'] - 1 for r in R), 'split_units': sum(bool(r.get('split')) for r in R),
               'aligned_pct': round(100 * (words - miss) / words, 1),
               'first_try': {'wer_pct': round(100 * sum(r['first']['werr'] for r in R) / words, 2), 'missing_words': sum(r['first']['missing'] for r in R), 'ok_units': sum(r['first']['ok'] for r in R)},
               'speaker_sim_mean': round(float(np.mean([r['sim'] for r in R if r['sim'] is not None] or [0])), 3),
               'speaker_sim_min': min([r['sim'] for r in R if r['sim'] is not None] or [0]),
               'gen_s': round(sum(r['gen_s'] for r in R))}
        report.append(row)
        if n < 0:  # ovoz tanlashda eshittiriladigan salom
            sf.write('x.wav', a, sr)
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'x.wav', '-ac', '1', '-b:a', '48k', out + '/hello.mp3'], check=True)
            continue
        if not pilot and row['missing_pct'] > 2:
            failed.append({'chapter': n, 'variant': v, 'reason': f"tushgan so‘z {row['missing_pct']}% > 2%"}); continue
        sf.write('x.wav', a, sr)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'x.wav', '-ac', '1', '-b:a', '48k', f'{out}/{h}.mp3'], check=True)
        cs = [round(x * 100) for x in T]; d = lambda l: [l[0]] + [y - x for x, y in zip(l, l[1:])]
        assert O == sorted(O) and cs == sorted(cs)
        json.dump({'o': d(O), 't': d(cs), 'end': round(len(a) / sr - .05, 2), 'voice': VOICE}, open(f'{out}/{h}.json', 'w'), separators=(',', ':'))
    if not pilot:  # ilova shu ro'yxatda bor boblarnigina so'raydi
        json.dump(sorted(os.path.basename(f)[:-5] for f in glob.glob(OUT + '/*.json') if re.fullmatch('[0-9a-f]{16}', os.path.basename(f)[:-5])), open(OUT + '/index.json', 'w'), separators=(',', ':'))
    name = 'voice/ar-pilot/report.json' if pilot else OUT + '/report.json'
    jsave({'chapters': report, 'failed': failed}, name)
    for r in report: print('BOB', r['variant'], r['chapter'], 'so‘z', r['words'], 'daq', round(r['duration_s'] / 60, 1), 'WER', r['wer_pct'], 'tushgan', r['missing_words'], 'qayta', r['retries'], 'birinchi', r['first_try'], 'sim', r['speaker_sim_mean'], r['speaker_sim_min'], 'gen_s', r['gen_s'])
    print('YIQILGAN', json.dumps(failed, ensure_ascii=False))

if __name__ == '__main__':
    cmd = sys.argv[1]; globals()[cmd](*sys.argv[2:])
