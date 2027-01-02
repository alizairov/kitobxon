"""Brauzerda o'qiydigan ovoz (Supertonic 3) fayllarini tayyorlaydi (GitHub Actions'da: .github/workflows/tts-model.yml).
Rasmiy fp32 model yuklab olinadi, og'irliklar fp16 ko'rinishida saqlanadi (hisoblash fp32 da qoladi: graf boshida Cast),
Pages uchun bo'laklarga bo'linadi va asl model bilan bir xil shovqinda solishtiriladi.
python voice/tts_pack.py <ish papkasi> <chiqish papkasi>"""
import sys, os, json, glob, shutil, hashlib
import numpy as np, onnx
from onnx import numpy_helper, helper, TensorProto
from huggingface_hub import snapshot_download

REV = '724fb5abbf5502583fb520898d45929e62f02c0b'   # sample_ar.py ishlatgan supertonic==1.3.1 shu tahrirni oladi
VOICES = ('M1', 'M2')   # M1: inglizcha va arabcha, M2: ruscha (src/index.html dagi web.voice)
NETS = ('duration_predictor', 'text_encoder', 'vector_estimator', 'vocoder')
PART = 20 * 1024 * 1024
work, out = sys.argv[1], sys.argv[2]
src, half = os.path.join(work, 'fp32'), os.path.join(work, 'fp16')

def download():
    for repo, rev in (('Supertone/supertonic-3', REV), ('supertone-oss-archive/supertonic-3', None)):
        try:
            snapshot_download(repo, revision=rev, local_dir=src,
                              allow_patterns=['onnx/*'] + [f'voice_styles/{v}.json' for v in VOICES] + ['LICENSE', 'README.md'])
            return repo, rev
        except Exception as e: print('yuklanmadi', repo, e)
    sys.exit(1)

def shrink(g):
    """float32 og'irlik -> fp16 + Cast. Qiymati fp16 ga sig'maydigan tensor o'zgarmaydi."""
    casts, keep = [], []
    def fits(a): return a.size >= 4096 and np.isfinite(a).all() and np.abs(a).max() < 65000
    def half_of(t, name):
        a = numpy_helper.to_array(t)
        if t.data_type != TensorProto.FLOAT or not fits(a): return None
        h = numpy_helper.from_array(a.astype(np.float16), name + '_h')
        casts.append(helper.make_node('Cast', [name + '_h'], [name], name=name + '_cast', to=TensorProto.FLOAT))
        return h
    for t in list(g.initializer):
        h = half_of(t, t.name)
        keep.append(t if h is None else h)
    names = {t.name for t in g.initializer} - {t.name for t in keep}
    del g.initializer[:]; g.initializer.extend(keep)
    inputs = [i for i in g.input if i.name not in names]
    del g.input[:]; g.input.extend(inputs)
    nodes = []
    for n in g.node:
        if n.op_type == 'Constant' and n.attribute and n.attribute[0].name == 'value':
            h = half_of(n.attribute[0].t, n.output[0])
            if h is not None: g.initializer.append(h); continue
        for a in n.attribute:
            if a.type == onnx.AttributeProto.GRAPH: shrink(a.g)
        nodes.append(n)
    del g.node[:]; g.node.extend(casts + nodes)

def convert():
    shutil.copytree(src, half, dirs_exist_ok=True)
    for n in NETS:
        m = onnx.load(f'{src}/onnx/{n}.onnx')
        shrink(m.graph)
        onnx.save(m, f'{half}/onnx/{n}.onnx')
        print(n, os.path.getsize(f'{src}/onnx/{n}.onnx'), '->', os.path.getsize(f'{half}/onnx/{n}.onnx'))

def split(repo):
    os.makedirs(out, exist_ok=True)
    files = [(f'{n}.onnx', f'{half}/onnx/{n}.onnx') for n in NETS]
    files += [(n, f'{half}/onnx/{n}') for n in ('tts.json', 'unicode_indexer.json')] + [(f'{v}.json', f'{half}/voice_styles/{v}.json') for v in VOICES]
    man = {'model': 'Supertonic 3', 'source': repo, 'revision': REV, 'changed': 'weights stored as float16', 'files': {}}
    for name, path in files:
        b = open(path, 'rb').read()
        parts = [b[i:i + PART] for i in range(0, len(b), PART)]
        L = []
        for k, p in enumerate(parts):
            f = f'{name}.{k}' if len(parts) > 1 else name
            open(f'{out}/{f}', 'wb').write(p)
            L.append([f, len(p), hashlib.sha256(p).hexdigest()[:16]])
        man['files'][name] = L
    man['bytes'] = sum(p[1] for L in man['files'].values() for p in L)
    json.dump(man, open(f'{out}/manifest.json', 'w'), separators=(',', ':'))
    shutil.copyfile(f'{src}/LICENSE', f'{out}/LICENSE.txt')
    print('jami bayt', man['bytes'])

def lsd(a, b):
    """Log-spektr masofasi (dB): 0 — bir xil."""
    def spec(x): return 20 * np.log10(np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, 2048)[::512] * np.hanning(2048))) + 1e-4)
    n = min(len(a), len(b))
    return float(np.sqrt(((spec(a[:n]) - spec(b[:n])) ** 2).mean(axis=1)).mean())

def compare():
    """Asl va ixchamlangan model: bir xil shovqin, bir xil sozlama (M1, ar, 12 qadam).
    'urug' — asl modelning o'zi boshqa tasodifiy shovqin bilan: har ishga tushirishdagi tabiiy farq."""
    import onnxruntime as ort
    from supertonic import TTS
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from sample_ar import PRINTED, chunks
    for n in NETS:
        s = ort.InferenceSession(f'{src}/onnx/{n}.onnx')
        print('IO', n, [(i.name, i.shape) for i in s.get_inputs()], '->', [(o.name, o.shape) for o in s.get_outputs()])
    def load(d):
        t = TTS(model_dir=d, auto_download=False)
        return t, t.get_voice_style('M1')
    def say(m, c, seed=7):
        np.random.seed(seed)
        return m[0].synthesize(c, voice_style=m[1], lang='ar', total_steps=12, speed=1.0)[0].reshape(-1)
    A = load(src)
    ref = [say(A, c) for c in chunks(PRINTED)]
    rep = {}
    def test(name, out_of):
        r = []
        for c, a in zip(chunks(PRINTED), ref):
            b = out_of(c)
            same = len(a) == len(b)
            r.append({'same_len': same, 'snr_db': round(float(10 * np.log10((a ** 2).sum() / max(((a - b) ** 2).sum(), 1e-20))), 1) if same else None, 'lsd_db': round(lsd(a, b), 2)})
        rep[name] = r
        print('SOLISHTIRUV', name, 'snr', [x['snr_db'] for x in r], 'lsd', [x['lsd_db'] for x in r], flush=True)
    test('urug', lambda c: say(A, c, 8))
    B = load(half)
    test('fp16-hammasi', lambda c: say(B, c))
    for n in NETS:
        d = os.path.join(work, 'one-' + n)
        shutil.copytree(src, d)
        shutil.copyfile(f'{half}/onnx/{n}.onnx', f'{d}/onnx/{n}.onnx')
        M = load(d)
        test('faqat-' + n, lambda c: say(M, c))
        shutil.rmtree(d)
    json.dump(rep, open(os.path.join(work, 'fp16-check.json'), 'w'))

def add_voices():
    """Model fayllariga tegmasdan, ro'yxatda yo'q ovozlarni qo'shadi (python voice/tts_pack.py <ish> <chiqish> voices)."""
    man = json.load(open(f'{out}/manifest.json'))
    for v in VOICES:
        if f'{v}.json' in man['files']: continue
        d = snapshot_download(man['source'], revision=man['revision'], local_dir=src, allow_patterns=[f'voice_styles/{v}.json'])
        b = open(f'{d}/voice_styles/{v}.json', 'rb').read()
        j = json.loads(b); assert j['style_ttl']['dims'] and j['style_dp']['dims']
        open(f'{out}/{v}.json', 'wb').write(b)
        man['files'][f'{v}.json'] = [[f'{v}.json', len(b), hashlib.sha256(b).hexdigest()[:16]]]
        print('qo\'shildi', v, len(b))
    man['bytes'] = sum(p[1] for L in man['files'].values() for p in L)
    json.dump(man, open(f'{out}/manifest.json', 'w'), separators=(',', ':'))

os.makedirs(out, exist_ok=True)
if sys.argv[3:] == ['voices']: add_voices(); sys.exit(0)
repo, _ = download()
convert()
compare()
split(repo)
