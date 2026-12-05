"""Pasa los MP3 CC0 de freesound_cc0/ a WAV mono 44.1 kHz y trocea en golpes sueltos.
Uso: blender --background --python freesound_preparar.py
Salida: freesound_cc0/wav/<nombre>.wav y freesound_cc0/trozos/<nombre>_NN.wav + trozos.txt
"""
import aud, os, glob, wave
import numpy as np

SR = 44100
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'freesound_cc0')
os.makedirs(os.path.join(base, 'wav'), exist_ok=True)
os.makedirs(os.path.join(base, 'trozos'), exist_ok=True)


def save(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype('<i2').tobytes())


def load(mp3):
    s = aud.Sound(mp3).resample(SR, False).rechannel(1)
    return np.asarray(s.data(), dtype=float)[:, 0]


def trocear(x, thr_db=-32, min_gap=0.12, min_len=0.15):
    """parte por silencios: devuelve [(i0, i1)]"""
    hop = int(SR * 0.01)
    e = np.array([np.sqrt(np.mean(x[i:i + hop] ** 2) + 1e-12) for i in range(0, len(x), hop)])
    db = 20 * np.log10(e / (e.max() or 1))
    on = db > thr_db
    segs, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            gap = 0
            while j < len(on) and gap < min_gap / 0.01:
                gap = 0 if on[j] else gap + 1
                j += 1
            a, b = max(i - 3, 0) * hop, min(j - gap + 5, len(on)) * hop
            if (b - a) / SR >= min_len:
                segs.append((a, b))
            i = j
        else:
            i += 1
    return segs


rep = []
for mp3 in sorted(glob.glob(os.path.join(base, '*.mp3'))):
    name = os.path.splitext(os.path.basename(mp3))[0]
    x = load(mp3)
    x = x - np.mean(x)
    save(os.path.join(base, 'wav', name + '.wav'), x / (np.max(np.abs(x)) or 1) * 0.9)
    for k, (a, b) in enumerate(trocear(x)):
        seg = x[a:b]
        f = np.minimum(1, np.minimum(np.arange(len(seg)), np.arange(len(seg))[::-1]) / (SR * 0.008))
        seg = seg * f
        pk = np.max(np.abs(seg)) or 1
        # brillo: centroide espectral (Hz)
        sp = np.abs(np.fft.rfft(seg))
        fr = np.fft.rfftfreq(len(seg), 1 / SR)
        cen = float(np.sum(sp * fr) / (np.sum(sp) or 1))
        out = f'{name}_{k:02d}'
        save(os.path.join(base, 'trozos', out + '.wav'), seg / pk * 0.9)
        rep.append(f'{out:28s} t={a/SR:6.2f}s dur={(b-a)/SR:5.2f}s centroide={cen:6.0f}Hz')
open(os.path.join(base, 'trozos', 'trozos.txt'), 'w').write('\n'.join(rep))
print('\n'.join(rep))
