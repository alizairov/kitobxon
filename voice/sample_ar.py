"""Arabcha ovoz namunalari (faqat sinov uchun, ilovaga ulanmagan).
python voice/sample_ar.py prep|supertonic|piper|chatterbox|silma|ref|evaluate <chiqish papkasi>"""
import sys, os, re, json, time, glob, subprocess, difflib, resource
import numpy as np

PRINTED = ("القول في الموجود الأول. الموجود الأول هو السبب الأول لوجود سائر الموجودات كلِّها، وهو بريء من جميع أنحاء النقص، "
    "وكلُّ ما سواه فليس يخلو من أن يكون فيه شيء من أنحاء النقص، إمَّا واحدًا وإمَّا أكثر من واحد. وأما الأول فهو خلو من أنحائها كلِّها، "
    "فوجوده أفضل الوجود، وأقدم الوجود، ولا يمكن أن يكون وجودٌ أفضل ولا أقدم من وجوده. وهو من فضيلة الوجود في أعلى أنحائه، "
    "ومن كمال الوجود في أرفع المراتب، ولذلك لا يمكن أن يشوب وجودَهُ وجوهرَهُ عَدَمٌ أصلًا.")
HAND = ("اَلْقَوْلُ فِي الْمَوْجُودِ الْأَوَّلِ. الْمَوْجُودُ الْأَوَّلُ هُوَ السَّبَبُ الْأَوَّلُ لِوُجُودِ سَائِرِ الْمَوْجُودَاتِ كُلِّهَا، وَهُوَ بَرِيءٌ مِنْ جَمِيعِ أَنْحَاءِ النَّقْصِ، "
    "وَكُلُّ مَا سِوَاهُ فَلَيْسَ يَخْلُو مِنْ أَنْ يَكُونَ فِيهِ شَيْءٌ مِنْ أَنْحَاءِ النَّقْصِ، إِمَّا وَاحِدًا وَإِمَّا أَكْثَرَ مِنْ وَاحِدٍ. وَأَمَّا الْأَوَّلُ فَهُوَ خِلْوٌ مِنْ أَنْحَائِهَا كُلِّهَا، "
    "فَوُجُودُهُ أَفْضَلُ الْوُجُودِ، وَأَقْدَمُ الْوُجُودِ، وَلَا يُمْكِنُ أَنْ يَكُونَ وُجُودٌ أَفْضَلُ وَلَا أَقْدَمُ مِنْ وُجُودِهِ. وَهُوَ مِنْ فَضِيلَةِ الْوُجُودِ فِي أَعْلَى أَنْحَائِهِ، "
    "وَمِنْ كَمَالِ الْوُجُودِ فِي أَرْفَعِ الْمَرَاتِبِ، وَلِذَلِكَ لَا يُمْكِنُ أَنْ يَشُوبَ وُجُودَهُ وَجَوْهَرَهُ عَدَمٌ أَصْلًا.")
MARKS = '\u064b-\u065f\u0670'
REF_TEXT = "اَلْعِلْمُ نُورٌ يَهْدِي الْإِنْسَانَ إِلَى الْحَقِّ، وَالْحِكْمَةُ ضَالَّةُ الْمُؤْمِنِ."
bare = lambda t: re.sub(f'[{MARKS}\u0640]', '', t)

def words(t):
    t = re.sub('[أإآٱ]', 'ا', bare(t)).replace('ى', 'ي').replace('ة', 'ه').replace('ؤ', 'و').replace('ئ', 'ي').replace('ء', '')
    return re.sub('[^\u0621-\u064a0-9 ]', ' ', t).split()

def chunks(t, limit=170):
    out = []
    for s in re.split(r'(?<=[.!?؟])\s+', t.strip()):
        cur = ''
        for p in re.split(r'(?<=[،؛])\s+', s):
            if cur and len(cur) + len(p) + 1 > limit: out.append(cur); cur = p
            else: cur = (cur + ' ' + p).strip()
        out.append(cur)
    return out

# ---------- tashkil ----------
def marks_of(t):
    L = []
    for c in t:
        if re.match(f'[{MARKS}]', c):
            if L: L[-1][1].add(c)
        elif '\u0621' <= c <= '\u064a': L.append([c, set(), False])
        elif L: L[-1][2] = True
    for i in range(len(L) - 1):
        pass
    return L

def der(auto):
    """Qo'lda qo'yilgan harakat bilan solishtirish: harflar va so'z oxiri (i'rob) bo'yicha xato %."""
    def split(t): return [marks_of(w) for w in re.findall('[\u0621-\u065f\u0670]+', t)]
    a, h = split(auto), split(HAND)
    if [len(w) for w in a] != [len(w) for w in h]: return {'error': 'letters differ'}
    key = lambda s: s - {'\u0652'}
    alls = [(key(x[1]), key(y[1])) for wa, wh in zip(a, h) for x, y in zip(wa, wh) if key(y[1])]
    ends = [(key(wa[-1][1]), key(wh[-1][1]), wh) for wa, wh in zip(a, h) if key(wh[-1][1])]
    return {'letter_err_pct': round(100 * sum(x != y for x, y in alls) / len(alls), 1), 'letters': len(alls),
            'word_end_err': sum(x != y for x, y, _ in ends), 'word_ends': len(ends)}

def prep(out):
    from catt_tashkeel import CATTEncoderDecoder, CATTEncoderOnly
    res, texts = {}, {'printed': PRINTED, 'hand': HAND}
    run = '[\u0621-\u065f\u0670]+(?: +[\u0621-\u065f\u0670]+)*'  # tinish belgilari saqlanadi
    for name, cls in (('catt-ed', CATTEncoderDecoder), ('catt-eo', CATTEncoderOnly)):
        m = cls(); t0 = time.time()
        texts[name] = re.sub(run, lambda g: m.do_tashkeel(bare(g[0]), verbose=False), PRINTED)
        res[name] = dict(der(texts[name]), seconds=round(time.time() - t0, 2), licence='Apache-2.0')
    try:
        import mishkal.tashkeel
        m = mishkal.tashkeel.TashkeelClass(); t0 = time.time()
        texts['mishkal'] = re.sub(run, lambda g: m.tashkeel(bare(g[0])).strip(), PRINTED)
        res['mishkal'] = dict(der(texts['mishkal']), seconds=round(time.time() - t0, 2), licence='GPL')
    except Exception as e: res['mishkal'] = {'error': repr(e)}
    texts['auto'] = texts['catt-ed']
    json.dump({'texts': texts, 'der': res, 'peak_mb': peak()}, open(f'{out}/texts.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps({'der': res, 'texts': texts}, ensure_ascii=False))

# ---------- ovoz ----------
peak = lambda: round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
def texts(): return json.load(open('prep/texts.json'))['texts']

def run(out, engine, voice, variant, sr, say, meta, load_s):
    """say(gap) -> float32 massiv. Har bo'lak alohida o'qiladi: bo'lak vaqtlari aniq bo'ladi."""
    name = f'{engine}-{voice}-{variant}'
    try:
        parts, spans, at, t0 = [], [], 0, time.time()
        for c in chunks(texts()[variant]):
            a = np.asarray(say(c), dtype=np.float32).reshape(-1)
            spans.append([round(at / sr, 2), round((at + len(a)) / sr, 2), c])
            q = np.zeros(int(sr * .35), np.float32); parts += [a, q]; at += len(a) + len(q)
        took = time.time() - t0
        import soundfile as sf
        a = np.concatenate(parts); a = a / max(np.abs(a).max(), 1e-9) * .89
        sf.write('x.wav', a, sr)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'x.wav', '-ac', '1', '-b:a', '56k', f'{out}/{name}.mp3'], check=True)
        m = dict(meta, engine=engine, voice=voice, variant=variant, duration=round(len(a) / sr, 1), synth_s=round(took, 1),
                 rtf=round(took / (len(a) / sr), 3), load_s=round(load_s, 1), peak_mb=peak(), cpus=os.cpu_count(), sentences=spans)
        json.dump(m, open(f'{out}/{name}.json', 'w'), ensure_ascii=False, indent=1)
        print('TAYYOR', name, 'sek', m['duration'], 'rtf', m['rtf'], 'MB', m['peak_mb'], flush=True)
    except Exception:
        import traceback; traceback.print_exc()

def super_tts():
    from supertonic import TTS
    return TTS(auto_download=True)

def supertonic(out):
    t0 = time.time(); tts = super_tts(); load = time.time() - t0
    for f in glob.glob(str(tts.model_dir) + '/LICENSE*'): open(f'{out}/LICENSE-supertonic.txt', 'w').write(open(f).read())
    for v in ('M1', 'M2', 'M3', 'M4', 'M5'):
        st = tts.get_voice_style(voice_name=v)
        say = lambda c: tts.synthesize(c, voice_style=st, lang='ar', total_steps=12, speed=1.0)[0]
        for var in (('printed', 'auto', 'hand') if v in ('M1', 'M2', 'M3') else ('auto',)):
            run(out, 'supertonic', v, var, tts.sample_rate, say,
                {'model': 'Supertone/supertonic-3', 'licence': 'OpenRAIL-M (model), MIT (code)'}, load)

def ref(out):
    """Sintetik (haqiqiy odam emas) erkak ovozidan qisqa namuna: klonlovchi dvigatellar uchun."""
    import soundfile as sf
    tts = super_tts()
    for v in ('M1', 'M2'):
        w = tts.synthesize(REF_TEXT, voice_style=tts.get_voice_style(voice_name=v), lang='ar', total_steps=12, speed=1.0)[0]
        a = np.asarray(w).reshape(-1); sf.write(f'ref-{v}.wav', a, tts.sample_rate); print('ref', v, len(a) / tts.sample_rate)

def piper(out):
    from piper import PiperVoice
    from huggingface_hub import hf_hub_download
    t0 = time.time()
    get = lambda f: hf_hub_download('rhasspy/piper-voices', 'ar/ar_JO/kareem/medium/' + f)
    card = open(get('MODEL_CARD')).read(); print(card); open(f'{out}/MODEL_CARD-piper-kareem.txt', 'w').write(card)
    m = get('ar_JO-kareem-medium.onnx'); get('ar_JO-kareem-medium.onnx.json')
    v = PiperVoice.load(m); load = time.time() - t0
    say = lambda c: np.concatenate([x.audio_float_array for x in v.synthesize(c)])
    for var in ('printed', 'auto', 'hand'):
        run(out, 'piper', 'kareem', var, v.config.sample_rate, say,
            {'model': 'rhasspy/piper-voices ar_JO-kareem-medium', 'licence': 'see MODEL_CARD; engine piper1-gpl is GPL-3.0'}, load)

def chatterbox(out):
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS as C
    torch.set_num_threads(os.cpu_count())
    t0 = time.time(); m = C.from_pretrained(device='cpu', t3_model='v3'); load = time.time() - t0
    default = m.conds
    for voice, variants in (('default', ('hand', 'printed', 'auto')), ('refM1', ('hand', 'auto'))):
        if voice == 'default': m.conds = default
        else: m.prepare_conditionals('ref-M1.wav', exaggeration=0.4)
        def say(c):
            torch.manual_seed(7)
            return m.generate(c, language_id='ar', exaggeration=0.4, cfg_weight=0.5, temperature=0.7).numpy()
        for var in variants:
            run(out, 'chatterbox', voice, var, m.sr, say, {'model': 'ResembleAI/chatterbox multilingual v3', 'licence': 'MIT'}, load)

def silma(out):
    import soundfile as sf
    from silma_tts.api import SilmaTTS
    t0 = time.time(); m = SilmaTTS(enable_normalizer=False); load = time.time() - t0
    for voice in ('refM1', 'refM2'):
        def say(c):
            return m.infer(ref_file=f'ref-{voice[-2:]}.wav', ref_text=REF_TEXT, gen_text=c, seed=7, speed=1, normalize_numbers=False)[0]
        for var in (('hand', 'printed', 'auto') if voice == 'refM1' else ('hand',)):
            run(out, 'silma', voice, var, m.target_sample_rate, say,
                {'model': 'silma-ai/silma-tts (reference clip: synthetic Supertonic voice)', 'licence': 'Apache-2.0 weights, MIT code'}, load)

# ---------- tekshiruv ----------
def evaluate(out):
    import librosa
    from faster_whisper import WhisperModel
    w = WhisperModel('medium', compute_type='int8')
    src = words(PRINTED)
    for f in sorted(glob.glob(f'{out}/*.json')):
        m = json.load(open(f))
        if 'engine' not in m: continue
        a = librosa.load(f[:-5] + '.mp3', sr=16000)[0]
        seg, _ = w.transcribe(a, language='ar', word_timestamps=True, beam_size=5, condition_on_previous_text=False)
        H = [(x, s_.start) for s in seg for s_ in s.words for x in words(s_.word)]
        hyp = [h[0] for h in H]
        d = list(range(len(hyp) + 1))
        for i, x in enumerate(src, 1):
            p, d[0] = d[0], i
            for j, y in enumerate(hyp, 1): p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
        sm = difflib.SequenceMatcher(None, src, hyp, autojunk=False)
        T = [H[b + k][1] for _, b, n in sm.get_matching_blocks() for k in range(n)]
        f0 = librosa.pyin(a, fmin=60, fmax=400, sr=16000)[0]
        m.update(wer_pct=round(100 * d[-1] / len(src), 1), words_timed_pct=round(100 * len(T) / len(src), 1),
                 times_monotonic=T == sorted(T), median_f0_hz=round(float(np.nanmedian(f0))),
                 silent_pct=round(100 * float((np.abs(a) < .005).mean())), heard=' '.join(hyp))
        json.dump(m, open(f, 'w'), ensure_ascii=False, indent=1)
        print('NATIJA', os.path.basename(f), 'WER', m['wer_pct'], 'vaqt', m['words_timed_pct'], 'F0', m['median_f0_hz'], 'rtf', m['rtf'])

if __name__ == '__main__':
    os.makedirs(sys.argv[2], exist_ok=True)
    globals()[sys.argv[1]](sys.argv[2])
