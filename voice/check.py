"""Tayyor ovozni Whisper bilan matnga qaytarib, so'zlar va vaqtlarni solishtiradi: python voice/check.py voice/src/alice.json voice/michael <bob>"""
import sys, json, re, subprocess, difflib, soundfile as sf
from faster_whisper import WhisperModel
ch = json.load(open(sys.argv[1]))[int(sys.argv[3])]; f = sys.argv[2]+'/'+ch['hash']; j = json.load(open(f+'.json'))
subprocess.run(['ffmpeg','-y','-loglevel','error','-i',f+'.mp3','-ar','16000','-ac','1','x.wav'], check=True)
A = {}; 
for off, t, _ in ch['lines']:
    for i, c in enumerate(c for c in t if c.isalnum()): A[off+i] = c.lower()
o = t = 0; W = []
O = []; T = []
for a, b in zip(j['o'], j['t']): o += a; t += b; O.append(o); T.append(t/100)
end = max(A)+1
W = [''.join(A.get(x, '') for x in range(a, b)) for a, b in zip(O, O[1:]+[end])]
seg, _ = WhisperModel('base.en', compute_type='int8').transcribe(sf.read('x.wav', dtype='float32')[0], word_timestamps=True)
H = [(re.sub('[^a-z0-9]', '', w.word.lower()), w.start) for s in seg for w in s.words]; H = [h for h in H if h[0]]
M = difflib.SequenceMatcher(None, W, [h[0] for h in H], autojunk=False)
er = sorted(abs(T[x+q]-H[y+q][1]) for x, y, z in M.get_matching_blocks() for q in range(z))
print('TEKSHIRUV mos %.1f%% vaqt farqi: ortacha %.2f 95%% %.2f katta %.2f' % (100*len(er)/len(W), er[len(er)//2], er[int(len(er)*.95)], er[-1]))
for op, a, b, c, d in M.get_opcodes():
    if abs((b-a)-(d-c)) > 5: print('YOQ?', ' '.join(W[a:b])[:90], '|', ' '.join(h[0] for h in H[c:d])[:90])
