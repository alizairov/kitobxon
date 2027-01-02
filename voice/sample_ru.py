"""Ruscha ovoz namunalari (faqat tinglab tanlash uchun, ilovaga ulanmagan).
python voice/sample_ru.py supertonic|piper|vosk <chiqish papkasi>"""
import sys, os, re, json, time, glob, subprocess
import numpy as np
import soundfile as sf

# A. P. Chexov, «Дама с собачкой» (1899), I bob
TEXT = """Он ласково поманил к себе шпица и, когда тот подошёл, погрозил ему пальцем. Шпиц заворчал. Гуров опять погрозил. Дама взглянула на него и тотчас же опустила глаза.
— Он не кусается, — сказала она и покраснела.
— Можно дать ему кость? — и когда она утвердительно кивнула головой, он спросил приветливо: — Вы давно изволили приехать в Ялту?
— Дней пять.
— А я уже дотягиваю здесь вторую неделю.
Помолчали немного.
— Время идёт быстро, а между тем здесь такая скука! — сказала она, не глядя на него."""

# ilovadagidek gapma-gap o'qiladi
SENTENCES = [s.strip() for s in re.split(r'(?<=[.!?])\s+(?!— [а-яё])|\n', TEXT) if s.strip()]

def size_mb(path):
    if os.path.isfile(path): return round(os.path.getsize(path) / 1e6, 1)
    return round(sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(path) for f in fs
                     if not os.path.islink(os.path.join(d, f)) or os.path.exists(os.path.join(d, f))) / 1e6, 1)

def run(out, name, sr, say, meta):
    """say(gap) -> float32 massiv"""
    parts, t0 = [], time.time()
    for s in SENTENCES:
        parts += [np.asarray(say(s), dtype=np.float32).reshape(-1), np.zeros(int(sr * .3), np.float32)]
    took = time.time() - t0
    a = np.concatenate(parts); a = a / max(np.abs(a).max(), 1e-9) * .89
    sf.write('x.wav', a, sr)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'x.wav', '-ac', '1', '-b:a', '64k', f'{out}/{name}.mp3'], check=True)
    m = dict(meta, audio_s=round(len(a) / sr, 1), compute_s=round(took, 1), rtf=round(took / (len(a) / sr), 3), cpus=os.cpu_count())
    json.dump(m, open(f'{out}/{name}.json', 'w'), ensure_ascii=False, indent=1)
    print('TAYYOR', name, m, flush=True)

def supertonic(out):
    from supertonic import TTS
    tts = TTS(auto_download=True)
    names = sorted(tts.voice_style_names); print('OVOZLAR', names)
    others = [v for v in names if v != 'M1']
    males, females = [v for v in others if v[0] == 'M'], [v for v in others if v[0] != 'M']
    pick = sorted(males[:4] + females[:8 - len(males[:4])])
    size = size_mb(os.path.join(str(tts.model_dir), 'onnx'))
    for i, (v, steps) in enumerate([('M1', 12)] + [(v, 24) for v in pick], 1):
        st = tts.get_voice_style(voice_name=v)
        run(out, f'{i:02d}-supertonic-{v}-{steps}steps', tts.sample_rate,
            lambda s: tts.synthesize(s, voice_style=st, lang='ru', total_steps=steps, speed=1.0)[0],
            {'engine': 'Supertonic 3' + (' (hozirgi)' if i == 1 else ''), 'voice': v, 'steps': steps,
             'model_mb': size, 'licence': 'OpenRAIL-M (model), MIT (code)'})

def piper(out):
    from piper import PiperVoice
    from huggingface_hub import hf_hub_download
    for i, v in enumerate(('dmitri', 'denis', 'ruslan', 'irina'), 10):
        get = lambda f: hf_hub_download('rhasspy/piper-voices', f'ru/ru_RU/{v}/medium/{f}')
        card = open(get('MODEL_CARD'), encoding='utf-8').read(); print(card)
        open(f'{out}/MODEL_CARD-piper-{v}.txt', 'w').write(card)
        lic = re.findall(r'(?im)^\W*licen[sc]e\s*:\s*(.+)$', card)
        path = get(f'ru_RU-{v}-medium.onnx'); get(f'ru_RU-{v}-medium.onnx.json')
        voice = PiperVoice.load(path)
        run(out, f'{i}-piper-{v}', voice.config.sample_rate,
            lambda s: np.concatenate([x.audio_float_array for x in voice.synthesize(s)]),
            {'engine': 'Piper', 'voice': f'ru_RU-{v}-medium', 'model_mb': size_mb(os.path.realpath(path)),
             'licence': f'dataset: {lic[0].strip() if lic else "see MODEL_CARD"}; engine piper1-gpl GPL-3.0'})

def vosk(out):
    import requests
    from vosk_tts import Model, Synth
    found = set()
    for url in ('https://alphacephei.com/vosk/models/model-list.json', 'https://alphacephei.com/vosk/models'):
        found |= set(re.findall(r'vosk-model-tts-ru-[0-9.]+-multi', requests.get(url, timeout=60).text))
    names = sorted(found, key=lambda n: [int(x) for x in n.split('-')[-2].split('.')], reverse=True)
    print('MODELLAR', names)
    os.makedirs('models', exist_ok=True)
    for name in names:
        try:
            if not os.path.isdir(f'models/{name}'):
                subprocess.run(['curl', '-fsSL', '--retry', '3', '-o', 'm.zip', f'https://alphacephei.com/vosk/models/{name}.zip'], check=True)
                subprocess.run(['unzip', '-oq', 'm.zip', '-d', 'models'], check=True); os.remove('m.zip')
            model = Model(model_path=f'models/{name}'); synth = Synth(model)
            synth.synth_audio('Проверка.', speaker_id=0)
            break
        except Exception as e: print('XATO', name, repr(e), flush=True)
    else: sys.exit('vosk modeli ishlamadi')
    subprocess.run(['du', '-ah', f'models/{name}'])
    print(model.config.get('speaker_id_map'), model.config.get('model_type'))
    used = [f for f in ('model.onnx', 'dictionary', 'bert') if os.path.exists(f'models/{name}/{f}')]
    size = round(sum(size_mb(f'models/{name}/{f}') for f in used), 1)
    # 0,1,2 - ayol; 3,4 - erkak
    for i, (sid, sex) in enumerate(((3, 'M'), (4, 'M'), (0, 'F'), (1, 'F')), 14):
        run(out, f'{i}-vosk-{sex}-speaker{sid}', 22050,
            lambda s: synth.synth_audio(s, speaker_id=sid).astype(np.float32) / 32768,
            {'engine': name, 'voice': f'speaker {sid} ({"male" if sex == "M" else "female"})',
             'model_mb': size, 'licence': 'Apache-2.0'})

if __name__ == '__main__':
    os.makedirs(sys.argv[2], exist_ok=True)
    print(len(TEXT), 'belgi', SENTENCES)
    globals()[sys.argv[1]](sys.argv[2])
