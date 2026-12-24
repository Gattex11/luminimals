"""Sonidos del PHARADRAX PUP -> criaturas/propias/pharadrax_pup.sonidos/ (y sfx/ de su caza).
La arena, el casco y las losas se sintetizan aqui desde cero; la voz de cocodrilo sale de la del Lightdrog
(voz.py, tambien nuestra) bajada de tono y con un aleteo de garganta. Las pisadas y mordiscos son los del Lightdrog.
Uso: python3 sfx_pharadrax.py   (desde la raiz del proyecto; necesita numpy y scipy)
"""
import json, os, shutil, wave
import numpy as np
from scipy.signal import butter, sosfilt, resample

SR = 44100
ORI, DST = 'criaturas/propias/perro_dragon1.sonidos/', 'criaturas/propias/pharadrax_pup.sonidos/'
os.makedirs(DST, exist_ok=True)
rng = np.random.default_rng(7)


def leer(p):
    w = wave.open(p)
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
    if w.getnchannels() == 2:
        x = x.reshape(-1, 2).mean(1)
    return resample(x, int(len(x) * SR / w.getframerate())) if w.getframerate() != SR else x


def guardar(p, x, pico=.8):
    x = x / max(abs(x).max(), 1e-9) * pico
    n = min(200, len(x) // 4)
    x[-n:] *= np.linspace(1, 0, n)
    w = wave.open(p, 'wb')
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((x * 32767).astype(np.int16).tobytes())
    w.close()


def t_(d):
    return np.arange(int(SR * d)) / SR


def banda(x, a, b):
    return sosfilt(butter(2, [a, b], 'bandpass', fs=SR, output='sos'), x)


def env(t, *p):
    return np.interp(t, [q[0] for q in p], [q[1] for q in p])


def arena(d, forma, grano=.35):
    """siseo de arena: ruido agudo con granos sueltos"""
    t = t_(d)
    r = rng.standard_normal(len(t))
    g = (rng.random(len(t)) < .012) * rng.standard_normal(len(t)) * 9
    return (banda(r, 1800, 7500) * (1 - grano) + banda(g, 2500, 9000) * grano + banda(r, 250, 900) * .35) * env(t, *forma)


def modal(d, modos, cae):
    t = t_(d)
    return sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * cae * (1 + i * .5)) for i, (f, a) in enumerate(modos))


def suma(*xs):
    n = max(len(x) for x in xs)
    return sum(np.pad(x, (0, n - len(x))) for x in xs)


def ronco(x, k, hz=27, prof=.55):
    """mas grave (k<1) y con el aleteo de garganta de un cocodrilo"""
    y = resample(x, int(len(x) / k))
    t = np.arange(len(y)) / SR
    return y * (1 - prof * (.5 + .5 * np.sin(2 * np.pi * hz * t + 2 * np.sin(t * 9))))


for n in ['pisada_1', 'pisada_2', 'pisada_3', 'pisada_4', 'paso_suave', 'sacudida', 'mordisco_fuerte', 'mordisco_real', 'latigazo',
          'chispazo_suave', 'cortocircuito_1', 'cortocircuito_2', 'cortocircuito_3', 'cortocircuito_4']:
    shutil.copy(ORI + n + '.wav', DST + n + '.wav')
for a, b, k in [('grunido', 'grunido', .8), ('grunido_ataque', 'grunido_ataque', .82), ('rugido_corto', 'rugido', .78),
                ('quejido', 'quejido', .84), ('gimoteo', 'gimoteo', .86), ('grunido_corto', 'grunido_corto', .85)]:
    guardar(DST + b + '.wav', ronco(leer(ORI + a + '.wav'), k))
guardar(DST + 'arena_suave.wav', arena(.7, [(0, 0), (.15, .7), (.35, .5), (.7, 0)]), .45)
guardar(DST + 'arena_rasca.wav', suma(arena(.28, [(0, 0), (.05, 1), (.2, .4), (.28, 0)], .5),
                                      np.pad(arena(.28, [(0, 0), (.05, 1), (.2, .4), (.28, 0)], .5), (int(.24 * SR), 0))), .7)
t = t_(1.3)
aspira = banda(rng.standard_normal(len(t)), 500, 2400) * env(t, (0, 0), (1.1, 1), (1.25, .2), (1.3, 0)) ** 2
guardar(DST + 'aspira.wav', aspira, .5)
t = t_(1.3)
soplo = arena(1.3, [(0, 0), (.05, 1), (.6, .75), (1.3, 0)], .3) + 1.3 * banda(rng.standard_normal(len(t)), 120, 700) * env(t, (0, 0), (.06, 1), (.7, .6), (1.3, 0)) * (1 + .3 * np.sin(t * 50))
guardar(DST + 'tormenta.wav', soplo, .85)
clonc = modal(.9, [(392, 1), (617, .7), (988, .5), (1530, .35), (2210, .2)], 9)
clonc[:400] += rng.standard_normal(400) * np.linspace(.8, 0, 400)
guardar(DST + 'casco.wav', clonc, .8)
guardar(DST + 'toc.wav', modal(.25, [(720, 1), (1190, .5), (2050, .3)], 28), .5)
golpe = modal(.6, [(58, 1.6), (91, .8), (150, .4)], 9)
guardar(DST + 'golpe_arena.wav', suma(golpe * 1.4, clonc[:int(.5 * SR)] * .35, arena(.9, [(0, 0), (.02, 1), (.3, .5), (.9, 0)])), .9)
t = t_(1.5)
f = env(t, (0, 6), (.8, 17), (1.5, 26))
peonza = banda(rng.standard_normal(len(t)), 700, 3200) * (.5 + .5 * np.sin(2 * np.pi * np.cumsum(f) / SR)) ** 2 * env(t, (0, 0), (.3, .5), (1.35, 1), (1.5, 0))
guardar(DST + 'peonza.wav', peonza, .7)

# ---- la caza: las cuatro losas (escala pentatonica egipcia, como piedra que canta), el portal y el fallo
for i, f0 in enumerate([293.7, 349.2, 440.0, 587.3]):
    x = modal(1.1, [(f0, 1), (f0 * 2.01, .4), (f0 * 2.98, .22), (f0 * 5.1, .1)], 4.2)
    x[:300] += rng.standard_normal(300) * np.linspace(.35, 0, 300)
    guardar('sfx/losa_%d.wav' % (i + 1), x, .7)
t = t_(1.6)
sube = banda(rng.standard_normal(len(t)), 60, 420) * env(t, (0, 0), (.2, 1), (1.3, .9), (1.6, 0)) * (1 + .5 * np.sin(t * 90))
guardar('sfx/losas_suben.wav', suma(sube * 1.6, arena(1.6, [(0, 0), (.2, .5), (1.3, .5), (1.6, 0)])), .8)
guardar('sfx/losa_mal.wav', suma(modal(.7, [(98, 1), (104, .9), (147, .5)], 5), arena(.5, [(0, 1), (.5, 0)]) * .6), .75)

ev = {
    'idle': [[.9, 'arena_suave', -20], [2.6, 'grunido_corto', -20]],
    'walk': [[.02, 'pisada_1', -10], [.52, 'pisada_2', -10]],
    'attack0': [[.3, 'grunido_corto', -6], [.52, 'arena_rasca', -8], [.6, 'grunido_ataque', -3], [.84, 'mordisco_fuerte', 3], [.95, 'sacudida', -8]],
    'ataque_pisoton': [[.12, 'arena_rasca', -4], [.42, 'arena_rasca', -5], [.75, 'grunido', -4], [1.4, 'golpe_arena', 4], [1.72, 'casco', -10], [2.1, 'gimoteo', -14]],
    'ataque_latido': [[.12, 'aspira', 0], [1.46, 'grunido_ataque', -6], [1.5, 'tormenta', 5], [2.6, 'arena_suave', -10]],
    'ataque_sobrecarga': [[.2, 'grunido', -4], [.68, 'sacudida', -5], [.8, 'peonza', 2], [1.88, 'golpe_arena', 6], [1.95, 'peonza', -3], [2.7, 'pisada_3', -6], [3.0, 'gimoteo', -12]],
    'impact': [[.03, 'casco', -8], [.1, 'quejido', -4], [.4, 'pisada_2', -12]],
    'victory': [[.3, 'grunido_corto', -6], [.72, 'pisada_1', -5], [1.3, 'pisada_3', -5], [1.95, 'toc', -8], [2.14, 'toc', -8], [2.33, 'toc', -8], [2.52, 'toc', -8], [2.95, 'rugido', 2]],
    'defeat': [[.1, 'gimoteo', -4], [.75, 'pisada_1', -10], [1.2, 'pisada_2', -10], [1.7, 'quejido', -6], [2.4, 'golpe_arena', -2], [2.45, 'casco', -4], [2.7, 'arena_suave', -8]],
    'idle_action': [[.35, 'grunido_corto', -12], [1.3, 'toc', -14], [1.55, 'casco', -18], [2.3, 'toc', -5], [2.5, 'toc', -5], [2.7, 'toc', -5], [3.0, 'grunido', -12]],
    'dodge': [[.05, 'arena_rasca', -8], [.36, 'pisada_2', -8], [.86, 'pisada_1', -8]],
    'shield': [[.12, 'casco', -14], [.2, 'pisada_4', -12]],
}
ev = {k: [[t, n, float(v)] for t, n, v in e] for k, e in ev.items()}
json.dump(ev, open(DST + 'eventos.json', 'w'), indent=1)
faltan = {n for e in ev.values() for _, n, _ in e if not os.path.exists(DST + n + '.wav')}
assert not faltan, faltan
print(sorted(os.listdir(DST)))
