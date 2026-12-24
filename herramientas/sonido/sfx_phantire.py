"""Sonidos del PHANTIRE (Pup, Colt y Max) -> criaturas/propias/phantire_*.sonidos/ y los de su caza (sfx/).
El fuego se sintetiza desde cero: un "fwoosh" grave que ruge mas brasas que crepitan. La voz de lagarto sale de la del Lightdrog
(voz.py, tambien nuestra) con un siseo pegado a la garganta. El Colt y el Max son los mismos sonidos, mas graves.
Uso: python3 herramientas/sonido/sfx_phantire.py   (desde la raiz; despues, nivelar_eventos.py)
"""
import json, os, shutil, wave
import numpy as np
from scipy.signal import butter, sosfilt, resample

SR = 44100
ORI = 'criaturas/propias/perro_dragon1.sonidos/'
rng = np.random.default_rng(5)


def leer(p):
    w = wave.open(p)
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
    if w.getnchannels() == 2:
        x = x.reshape(-1, 2).mean(1)
    return resample(x, int(len(x) * SR / w.getframerate())) if w.getframerate() != SR else x


def guardar(p, x, pico=.8):
    x = x / max(abs(x).max(), 1e-9) * pico
    n = min(300, len(x) // 4)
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


def suma(*xs):
    n = max(len(x) for x in xs)
    return sum(np.pad(x, (0, n - len(x))) for x in xs)


def crepita(d, n, forma):
    """brasas: chasquidos cortisimos, cada uno con su tono"""
    x = np.zeros(int(SR * d) + 900)
    for i in range(n):
        a = rng.random() * d
        k = int(a * SR)
        t = np.arange(700) / SR
        x[k:k + 700] += rng.uniform(.2, 1) ** 2 * np.sin(2 * np.pi * rng.uniform(1500, 7000) * t + rng.random() * 6) * np.exp(-t * rng.uniform(500, 1600))
    return x[:int(SR * d)] * env(t_(d), *forma)


def fuego(d, forma, ruge=1.):
    """el rugido de la llama: ruido grave que tiembla"""
    t = t_(d)
    r = rng.standard_normal(len(t))
    lento = np.interp(t, np.linspace(0, d, max(int(d * 22), 3)), rng.uniform(.55, 1, max(int(d * 22), 3)))
    return (banda(r, 70, 420) * 1.6 * ruge + banda(r, 420, 1600) * .55 + banda(r, 2000, 6000) * .12) * lento * env(t, *forma)


def boom(d, f0, f1, cae):
    t = t_(d)
    return np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t * 9)) / SR) * np.exp(-t * cae)


def lagarto(x, k):
    """la voz, mas grave y siseante: el siseo sigue la fuerza de la garganta"""
    y = resample(x, int(len(x) / k))
    fuerza = sosfilt(butter(2, 14, 'low', fs=SR, output='sos'), abs(y))
    t = np.arange(len(y)) / SR
    return y * (1 - .35 * (.5 + .5 * np.sin(2 * np.pi * 38 * t))) + banda(rng.standard_normal(len(y)), 2600, 7000) * fuerza * .55


T = {'pisada': .80, 'grunido': .80, 'rugido': .78, 'quejido': .82, 'gimoteo': .82, 'erupcion': .86, 'llamarada': .88, 'mordisco': .90, 'siseo': .88}
ev = {
    'idle': [[1.0, 'brasas', -20], [2.6, 'siseo', -20]],
    'walk': [[.02, 'pisada_1', -12], [.27, 'pisada_2', -12], [.52, 'pisada_3', -12], [.77, 'pisada_4', -12]],
    'attack0': [[.25, 'siseo', -4], [.58, 'grunido_ataque', -2], [.84, 'mordisco_fuerte', 3], [.86, 'llama_corta', 0]],
    'ataque_pisoton': [[.3, 'pisada_2', -8], [.7, 'grunido', -4], [1.22, 'zarpa', 0], [1.4, 'erupcion', 2], [1.6, 'brasas', -6]],
    'ataque_latido': [[.12, 'aspira', 0], [1.46, 'grunido_ataque', -6], [1.5, 'llamarada', 5], [2.4, 'brasas', -6]],
    'ataque_sobrecarga': [[.2, 'grunido', -4], [.72, 'zarpa', -2], [.85, 'llama_corta', -1], [1.35, 'llama_corta', 1], [1.88, 'erupcion', 6], [2.05, 'brasas', 0], [2.8, 'siseo', -10]],
    'impact': [[.03, 'pisada_3', -6], [.08, 'quejido', -4]],
    'victory': [[.3, 'siseo', -6], [1.2, 'pisada_1', -8], [1.75, 'rugido', 2], [1.9, 'llama_corta', -4], [2.9, 'brasas', -8]],
    'defeat': [[.1, 'gimoteo', -4], [1.0, 'pisada_1', -10], [1.6, 'quejido', -6], [2.2, 'pisada_4', -4], [2.5, 'siseo', -12]],
    'idle_action': [[.4, 'siseo', -10], [1.4, 'grunido_corto', -12], [2.2, 'brasas', -12]],
    'dodge': [[.05, 'zarpa', -8], [.4, 'pisada_2', -8], [.85, 'pisada_1', -10]],
    'shield': [[.12, 'siseo', -8], [.2, 'pisada_4', -12]],
}

base = {}
for n in ['pisada_1', 'pisada_2', 'pisada_3', 'pisada_4', 'mordisco_fuerte', 'chispazo_suave', 'cortocircuito_1', 'cortocircuito_2', 'cortocircuito_3', 'cortocircuito_4']:
    base[n] = (leer(ORI + n + '.wav'), None)
for a, b, k in [('grunido', 'grunido', .9), ('grunido_ataque', 'grunido_ataque', .92), ('rugido_corto', 'rugido', .86), ('quejido', 'quejido', .98),
                ('gimoteo', 'gimoteo', .98), ('grunido_corto', 'grunido_corto', .95)]:
    base[b] = (lagarto(leer(ORI + a + '.wav'), k), .8)
t = t_(.8)
base['siseo'] = (banda(rng.standard_normal(len(t)), 2800, 8000) * env(t, (0, 0), (.12, 1), (.45, .6), (.8, 0)) * (1 + .3 * np.sin(t * 160)), .5)
base['brasas'] = (crepita(1.4, 60, [(0, .6), (.3, 1), (1.4, 0)]) + .12 * fuego(1.4, [(0, .5), (.7, .5), (1.4, 0)]), .5)
t = t_(1.35)
base['aspira'] = (banda(rng.standard_normal(len(t)), 350, 1900) * env(t, (0, 0), (1.15, 1), (1.3, .15), (1.35, 0)) ** 2 + .25 * crepita(1.35, 50, [(0, 0), (1.35, 1)]), .55)
base['llamarada'] = (suma(fuego(1.6, [(0, 0), (.06, 1), (.7, .85), (1.6, 0)], 1.4), .5 * crepita(1.6, 90, [(0, 0), (.2, 1), (1.6, .2)]), .5 * boom(.5, 130, 55, 8)), .88)
base['llama_corta'] = (suma(fuego(.6, [(0, 0), (.05, 1), (.25, .6), (.6, 0)]), .4 * crepita(.6, 26, [(0, 1), (.6, .2)])), .7)
t = t_(.35)
base['zarpa'] = (banda(rng.standard_normal(len(t)), 900, 3800) * env(t, (0, 0), (.13, 1), (.35, 0)) ** 2, .6)
base['erupcion'] = (suma(1.5 * boom(1.3, 120, 38, 4.2), .9 * fuego(1.3, [(0, 1), (.15, .8), (1.3, 0)], 1.5), .5 * crepita(1.3, 80, [(0, 1), (1.3, .1)]),
                         .8 * banda(rng.standard_normal(int(.12 * SR)), 300, 2500) * np.linspace(1, 0, int(.12 * SR))), .92)

for forma, g in (('pup', 0.), ('colt', 1.), ('max', 1.9)):
    D = 'criaturas/propias/phantire_%s.sonidos/' % forma
    os.makedirs(D, exist_ok=True)
    for n, (x, pico) in base.items():
        k = next((v for q, v in T.items() if n.startswith(q)), 1.) ** g
        guardar(D + n + '.wav', resample(x, int(len(x) / k)) if k != 1. else x.copy(), pico or abs(x).max())
    json.dump({a: [[q[0], q[1], float(q[2])] for q in e] for a, e in ev.items()}, open(D + 'eventos.json', 'w'), indent=1)
    faltan = {q[1] for e in ev.values() for q in e if not os.path.exists(D + q[1] + '.wav')}
    assert not faltan, faltan

# ---- la caza: la roca que silba al caer, su golpe, el retumbar del volcan y el borboteo de la lava
t = t_(.75)
f = np.interp(t, [0, .75], [1150, 380])
guardar('sfx/roca_cae.wav', (np.sin(2 * np.pi * np.cumsum(f) / SR) * .35 + banda(rng.standard_normal(len(t)), 400, 1800) * .8) * env(t, (0, 0), (.6, 1), (.75, .2)) ** 1.5, .5)
piedra = np.zeros(int(.9 * SR))
for i in range(26):                                    # trozos que rebotan
    k = int(rng.uniform(.03, .6) ** 1.3 * SR)
    q = np.arange(1200) / SR
    piedra[k:k + 1200] += rng.uniform(.1, .5) * np.sin(2 * np.pi * rng.uniform(300, 1500) * q) * np.exp(-q * 90)
guardar('sfx/roca_golpe.wav', suma(1.4 * boom(.8, 150, 45, 6), piedra, .8 * banda(rng.standard_normal(int(.35 * SR)), 150, 1400) * np.linspace(1, 0, int(.35 * SR)) ** 2,
                                   .35 * crepita(.9, 40, [(0, 1), (.9, 0)])), .88)
t = t_(3.)
guardar('sfx/volcan_ruge.wav', fuego(3., [(0, 0), (.5, 1), (1.8, .8), (3., 0)], 2.) + 1.2 * banda(rng.standard_normal(len(t)), 25, 90) * env(t, (0, 0), (.6, 1), (3., 0)), .85)
d = 6.                                                  # bucle: borboteo + brasas (empalmado consigo mismo)
t = t_(d + .5)
lava = .5 * fuego(d + .5, [(0, 1), (d + .5, 1)]) + .25 * crepita(d + .5, 90, [(0, 1), (d + .5, 1)])
for i in range(34):
    k = int(rng.uniform(0, d) * SR)
    q = np.arange(int(.16 * SR)) / SR
    b = np.sin(2 * np.pi * np.cumsum(rng.uniform(55, 120) * (1 + 5 * q)) / SR) * np.sin(np.pi * q / .16) ** 2 * rng.uniform(.4, 1)
    lava[k:k + len(b)] += b
m, n = int(.5 * SR), int(d * SR)
lava[:m] = lava[:m] * np.linspace(0, 1, m) + lava[n:n + m] * np.linspace(1, 0, m)
x = lava[:n] / abs(lava[:n]).max() * .5
w = wave.open('sfx/lava_bucle.wav', 'wb')
w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((x * 32767).astype(np.int16).tobytes()); w.close()
print('listo')
