"""MAS SONIDOS PARA TODOS (sintetizado desde cero; se puede repetir, siempre deja lo mismo):
  - Skylance e Isopod no tenian VOZ: canto de ballena, chillido y chasquidos de delfin; estridulacion de bicho, placas y gorgoteo.
  - Pharadrax y Phantire: mas repertorio (bramido grave, resoplido, sistro egipcio, piedras; ronroneo de caldera, gota de lava, bufido, zarpas).
  - Los OSCUROS dejan de sonar como el Max: carpeta propia (<criatura>_dark.sonidos) con su voz y sus materiales. Lo que no esta ahi, lo
    coge luchador.gd de la del Max ("_sonidos" en el .rayos.json).
  - Todos: sonido al esquivar y al cubrirse.   - Variantes: grunido_b.wav, grunido_c.wav... se elige una al azar.
Los nuevos llevan el prefijo x_. El volumen de cada evento se calcula: se dice a cuantos dB tiene que SONAR, no cuanto subirlo.
Uso: python3 herramientas/sonido/sfx_ampliacion.py [carpeta_de_escucha]   (desde la raiz; no hace falta nivelar_eventos.py)
"""
import glob, json, os, shutil, sys, wave
import numpy as np
from scipy.signal import butter, sosfilt, resample, fftconvolve
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nivelar_eventos import fuerte

SR = 44100
P = 'criaturas/propias/'
rng = np.random.default_rng(11)
t_ = lambda d: np.arange(int(SR * d)) / SR


def leer(p):
    w = wave.open(p)
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
    if w.getnchannels() == 2:
        x = x.reshape(-1, 2).mean(1)
    return resample(x, int(len(x) * SR / w.getframerate())) if w.getframerate() != SR else x


def guardar(p, x, pico=.8):
    assert np.isfinite(x).all() and abs(x).max() > 1e-4, p
    x = x - x.mean()
    x = x / max(abs(x).max(), 1e-9) * pico
    a, n = min(60, len(x) // 8), min(500, len(x) // 4)
    x[:a] *= np.linspace(0, 1, a)
    x[-n:] *= np.linspace(1, 0, n)
    w = wave.open(p, 'wb')
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((x * 32767).astype(np.int16).tobytes())
    w.close()


def filtro(x, tipo, f, orden=2):
    return sosfilt(butter(orden, f, tipo, fs=SR, output='sos'), x)


banda = lambda x, a, b: filtro(x, 'bandpass', [a, b])
ruido = lambda d: rng.standard_normal(int(SR * d))


def curva(t, *p):
    """claves (instante, valor), suave"""
    a, b = np.array(p, float).T
    y = np.interp(t, a, b)
    k = int(.012 * SR)
    return np.convolve(np.pad(y, k, 'edge'), np.ones(2 * k + 1) / (2 * k + 1), 'valid')


def suma(*xs):
    n = max(len(x) for x in xs)
    return sum(np.pad(x, (0, n - len(x))) for x in xs)


def en(x, seg):
    return np.concatenate([np.zeros(int(seg * SR)), x])


def sala(x, seg=.5, mezcla=.25, brillo=3500):
    """cola de reverberacion"""
    n = ruido(seg) * np.exp(-t_(seg) * 6.9 / seg)
    n = filtro(n, 'low', brillo)
    return suma(x, mezcla * fftconvolve(x, n / np.sqrt((n ** 2).sum())))


def tono(x, k):
    """mas grave (k<1) o mas agudo, y mas lento o rapido con el"""
    return resample(x, int(len(x) / k))


def garganta(d, f0, vol, formantes, aspero=0., aire=.1, vibra=(0, 0), ronco=.0):
    """una voz: pulsos de la glotis (con temblor y rugosidad) por el tubo de la boca"""
    t = t_(d)
    f = f0(t) * (1 + vibra[1] * np.sin(2 * np.pi * vibra[0] * t)) * (1 + ronco * filtro(rng.standard_normal(len(t)), 'low', 60) * 12)
    fa = np.cumsum(f) / SR
    dien = 2 * (fa % 1) - 1
    dien = np.tanh(2.2 * dien) + .5 * np.sin(2 * np.pi * fa * .5) * aspero       # subarmonico: garganta grande
    dien *= 1 - aspero * .5 * (1 + np.sin(2 * np.pi * np.cumsum(np.maximum(f * .23, 18)) / SR))
    dien += aire * rng.standard_normal(len(t))
    y = sum(g * banda(dien, max(c - a / 2, 20), c + a / 2) for c, a, g in formantes)
    return y * vol(t)


def clics(d, tiempos, f, cae, var=.25):
    x = np.zeros(int(SR * d) + 3000)
    q = np.arange(2600) / SR
    for a in tiempos:
        k = max(int(a * SR), 0)
        if k < int(SR * d):
            x[k:k + 2600] += rng.uniform(.55, 1) * np.sin(2 * np.pi * f * rng.uniform(1 - var, 1 + var) * q) * np.exp(-q * cae * rng.uniform(.8, 1.3))
    return x[:int(SR * d)]


def metal(d, parciales, cae, ataque=.0):
    """placa o eslabon: parciales que no son armonicos"""
    t = t_(d)
    return sum(rng.uniform(.4, 1) * np.sin(2 * np.pi * f * t + rng.random() * 6) * np.exp(-t * cae * (f / parciales[0]) ** .5) for f in parciales) + ataque * ruido(d) * np.exp(-t * 220)


def gotas(d, n, a, b):
    """burbujas: cada una sube de tono al salir"""
    x = np.zeros(int(SR * (d + .2)))
    for _ in range(n):
        k = int(rng.uniform(0, d) * SR)
        q = t_(rng.uniform(.025, .08))
        f = rng.uniform(a, b)
        y = np.sin(2 * np.pi * np.cumsum(f * (1 + 9 * q)) / SR) * np.sin(np.pi * q / q[-1]).clip(0) ** 1.5 * rng.uniform(.2, 1)
        x[k:k + len(y)] += y
    return x


def soplo(d, a, b, *forma):
    return banda(ruido(d), a, b) * curva(t_(d), *forma) ** 1.6


# =================================================================== voces y materiales (a tamano Pup; k baja el tono con la forma)
def skylance(k):
    f = lambda *p: (lambda t: curva(t, *p) * k)
    canto = lambda *p: garganta(p[-1][0], f(*p), lambda t: np.sin(np.pi * np.clip(t / p[-1][0], 0, 1)) ** .7, [(620 * k, 260, 1), (1350 * k, 420, .6), (2700 * k, 900, .25)], .12, .02, (5.5, .018))
    r = {
        'x_canto': (sala(canto((0, 330), (.35, 520), (.8, 430), (1.3, 300)), .9, .5), .6),
        'x_canto_b': (sala(canto((0, 520), (.3, 400), (.7, 560), (1.1, 480)), .9, .5), .6),
        'x_canto_c': (sala(canto((0, 260), (.5, 330), (.9, 640), (1.2, 590)), .9, .5), .6),
        'x_clics': (sala(clics(.6, np.cumsum(np.linspace(.055, .009, 24)), 3300 * k, 900), .25, .3), .5),
        'x_clics_b': (sala(clics(.6, .05 + np.cumsum(np.linspace(.012, .05, 17)), 2700 * k, 900), .25, .3), .5),
        'x_chillido': (sala(garganta(.62, f((0, 620), (.10, 1250), (.30, 1080), (.62, 520)), lambda t: curva(t, (0, 0), (.05, 1), (.4, .8), (.62, 0)), [(1250 * k, 500, 1), (2500 * k, 800, .8), (4300 * k, 1400, .4)], .55, .25, (31, .05)), .5, .3), .8),
        'x_chillido_b': (sala(garganta(.55, f((0, 900), (.12, 1350), (.55, 640)), lambda t: curva(t, (0, 0), (.04, 1), (.35, .8), (.55, 0)), [(1250 * k, 500, 1), (2700 * k, 800, .8), (4300 * k, 1400, .4)], .6, .3, (27, .06)), .5, .3), .8),
        'x_quejido': (sala(garganta(.5, f((0, 980), (.12, 760), (.5, 430)), lambda t: curva(t, (0, 0), (.03, 1), (.5, 0)), [(900 * k, 350, 1), (2000 * k, 700, .5)], .3, .1, (9, .03)), .4, .3), .7),
        'x_lamento': (sala(garganta(1.5, f((0, 520), (.5, 470), (1.5, 190)), lambda t: curva(t, (0, 0), (.15, 1), (.9, .6), (1.5, 0)), [(560 * k, 240, 1), (1200 * k, 400, .5)], .15, .04, (4.5, .03)), 1.1, .55), .65),
        'x_nada': (soplo(.55, 180, 1100, (0, 0), (.2, 1), (.55, 0)) * 1.2 + .28 * gotas(.35, 10, 300, 900)[:int(.55 * SR)], .5),
        'x_nada_b': (soplo(.55, 150, 900, (0, 0), (.26, 1), (.55, 0)) * 1.2 + .28 * gotas(.35, 8, 260, 800)[:int(.55 * SR)], .5),
        'x_traga': (suma(soplo(1.1, 250, 1500, (0, 0), (.95, 1), (1.05, .1), (1.1, 0)), .55 * gotas(.95, 34, 180, 700)), .6),
    }
    return r


def isopod(k):
    f = lambda *p: (lambda t: curva(t, *p) * k)

    def estridula(d, hz, tro, fmt):
        """frota una lima: rafagas de clics muy juntos"""
        t = t_(d)
        ra = np.maximum(0, np.sin(2 * np.pi * tro * t)) ** .7
        x = clics(d, np.arange(0, d, 1 / hz) + rng.normal(0, .0006, int(np.ceil(d * hz))), fmt * k, 1500, .12)
        return x * ra * curva(t, (0, 0), (.06, 1), (d * .7, .8), (d, 0))
    placas = lambda n, d: sum(np.pad(en(metal(.10, [820 * k * q, 1490 * k * q, 2380 * k * q], 70, .5), a), (0, int(d * SR)))[:int(d * SR)]
                              for a, q in zip(np.sort(rng.uniform(0, d - .12, n)), rng.uniform(.8, 1.25, n)))
    return {
        'x_chirrido': (sala(estridula(.7, 210, 11, 3600), .2, .2), .5),
        'x_chirrido_b': (sala(estridula(.5, 260, 16, 4100), .2, .2), .5),
        'x_chirrido_c': (sala(estridula(.9, 170, 8, 3100), .2, .2), .5),
        'x_ataque': (suma(garganta(.55, f((0, 190), (.12, 310), (.55, 150)), lambda t: curva(t, (0, 0), (.05, 1), (.35, .7), (.55, 0)), [(700 * k, 400, 1), (1900 * k, 800, .8), (3600 * k, 1500, .5)], .9, .8, (43, .08)), .6 * estridula(.5, 330, 22, 3900)), .8),
        'x_ataque_b': (suma(garganta(.5, f((0, 250), (.15, 280), (.5, 130)), lambda t: curva(t, (0, 0), (.04, 1), (.3, .7), (.5, 0)), [(760 * k, 400, 1), (2100 * k, 800, .8), (3600 * k, 1500, .5)], .9, .9, (37, .08)), .6 * estridula(.45, 300, 25, 3600)), .8),
        'x_quejido': (garganta(.45, f((0, 420), (.1, 330), (.45, 170)), lambda t: curva(t, (0, 0), (.03, 1), (.45, 0)), [(900 * k, 400, 1), (2300 * k, 900, .6)], .7, .5, (29, .06)), .7),
        'x_placas': (placas(7, .38), .6),
        'x_placas_b': (placas(5, .30), .6),
        'x_gorgoteo': (gotas(.7, 26, 130 * k + 40, 420 * k + 60), .5),
        'x_gorgoteo_b': (gotas(.6, 18, 110 * k + 40, 380 * k + 60), .5),
        'x_agonia': (suma(estridula(1.1, 150, 6, 2900) * np.linspace(1, .2, int(1.1 * SR)), en(placas(6, .5), .7)), .55),
    }


def pharadrax(k):
    f = lambda *p: (lambda t: curva(t, *p) * k)
    sistro = lambda n, d: sum(np.pad(en(metal(.5, [2350 * q, 3910 * q, 5730 * q, 8100 * q], 13), a), (0, int((d + .6) * SR)))[:int((d + .5) * SR)] for a, q in zip(np.sort(rng.uniform(0, d, n)), rng.uniform(.92, 1.1, n)))
    piedra = lambda n, d: clics(d, np.sort(rng.uniform(0, d * .8, n)), 620, 150, .5) + .5 * clics(d, np.sort(rng.uniform(0, d * .8, n)), 1900, 350, .5)
    bram = lambda d, *p: garganta(d, f(*p), lambda t: curva(t, (0, 0), (.15 * d, 1), (.7 * d, .8), (d, 0)) * (1 + .35 * np.sin(2 * np.pi * 21 * t)), [(170 * k + 60, 130, 1.3), (430 * k + 80, 240, 1), (1100, 600, .35)], 1., .25, (6, .02), .02)
    return {
        'x_bramido': (sala(bram(1.3, (0, 74), (.4, 96), (1.3, 58)), .7, .3, 1800), .85),
        'x_bramido_b': (sala(bram(1.0, (0, 92), (.3, 84), (1.0, 62)), .7, .3, 1800), .85),
        'x_resopla': (soplo(.42, 300, 2600, (0, 0), (.05, 1), (.2, .5), (.42, 0)) + .5 * soplo(.42, 90, 300, (0, 0), (.06, 1), (.42, 0)), .5),
        'x_resopla_b': (suma(soplo(.22, 350, 2900, (0, 0), (.04, 1), (.22, 0)), en(soplo(.3, 300, 2300, (0, 0), (.04, .8), (.3, 0)), .2)), .5),
        'x_sistro': (sistro(9, .45), .4),
        'x_sistro_b': (sistro(6, .3), .4),
        'x_piedras': (piedra(16, .8), .55),
        'x_piedras_b': (piedra(11, .6), .55),
        'x_arena': (banda(ruido(1.2), 2200, 9000) * curva(t_(1.2), (0, 0), (.2, 1), (.6, .5), (1.2, 0)) * (.6 + .4 * filtro(rng.standard_normal(int(1.2 * SR)), 'low', 25) * 14).clip(.1, 1.5), .4),
    }


def phantire(k):
    f = lambda *p: (lambda t: curva(t, *p) * k)

    def crepita(d, n):
        return clics(d, np.sort(rng.uniform(0, d, n)), 3600, 1000, .6) * curva(t_(d), (0, .4), (d * .4, 1), (d, .1))
    ron = lambda d: garganta(d, f((0, 44), (d * .5, 52), (d, 42)), lambda t: np.sin(np.pi * t / d) ** .6, [(130, 110, 1.4), (330, 200, .8), (900, 500, .25)], 1., .35, (3, .02), .02)
    return {
        'x_ronroneo': (suma(ron(1.4), .15 * crepita(1.4, 40)), .55),
        'x_ronroneo_b': (suma(ron(1.1), .15 * crepita(1.1, 26)), .55),
        'x_bufido': (suma(soplo(.5, 250, 2200, (0, 0), (.04, 1), (.2, .5), (.5, 0)), .4 * crepita(.5, 26)), .55),
        'x_bufido_b': (suma(soplo(.4, 300, 2600, (0, 0), (.03, 1), (.4, 0)), .4 * crepita(.4, 18)), .55),
        'x_gota': (suma(gotas(.5, 5, 80, 190), en(.35 * soplo(.4, 3000, 8000, (0, 0), (.03, 1), (.4, 0)), .1)), .5),
        'x_gota_b': (suma(gotas(.6, 7, 70, 170), en(.35 * soplo(.4, 3000, 8000, (0, 0), (.03, 1), (.4, 0)), .15)), .5),
        'x_zarpas': (sum(np.pad(en(soplo(.09, 1500, 6500, (0, 0), (.015, 1), (.09, 0)) + .3 * clics(.09, [.01], 2600, 600), .11 * i), (0, SR))[:int(.5 * SR)] for i in range(4)), .45),
        'x_rugido': (sala(suma(garganta(1.2, f((0, 105), (.2, 175), (.8, 130), (1.2, 80)), lambda t: curva(t, (0, 0), (.08, 1), (.8, .8), (1.2, 0)), [(420 * k + 120, 260, 1.2), (980 * k + 100, 500, .9), (2600, 1100, .35)], .95, .5, (24, .05), .02), .5 * soplo(1.2, 90, 500, (0, 0), (.15, 1), (1.2, 0)), .2 * crepita(1.2, 60)), .6, .3), .88),
    }


# =================================================================== los Oscuros
def huesos(n, d):
    return sum(np.pad(en(metal(.12, [610 * q, 1130 * q, 1720 * q], 60, .3), a), (0, SR * 2))[:int(d * SR)] for a, q in zip(np.sort(rng.uniform(0, d - .15, n)), rng.uniform(.8, 1.4, n)))


def cadena(n, d):
    return sum(np.pad(en(metal(.35, [1480 * q, 2630 * q, 4170 * q, 6020 * q], 18, .15), a), (0, SR * 2))[:int((d + .3) * SR)] for a, q in zip(np.sort(rng.uniform(0, d, n)), rng.uniform(.75, 1.25, n)))


def filo(d, f):
    t = t_(d)
    return sala(sum(np.sin(2 * np.pi * f * r * t * (1 + .02 * t)) * np.exp(-t * (5 + 2 * i)) for i, r in enumerate([1, 2.76, 5.4, 8.9][:4])) * curva(t, (0, 0), (.03, 1), (d, .4)) + .5 * banda(ruido(d), 4000, 12000) * np.exp(-t * 14), .5, .3, 9000)


def cristal(n, d, base=2100):
    esc = [1, 9 / 8, 6 / 5, 3 / 2, 8 / 5, 2]
    return sala(sum(np.pad(en(metal(.9, [base * q, base * q * 2.71, base * q * 5.1], 7), a), (0, SR * 2))[:int((d + .8) * SR)] for a, q in zip(np.sort(rng.uniform(0, d, n)), rng.choice(esc, n))), .8, .35, 9000)


def demonio(x, k, anillo=0., hondo=.6):
    """la voz del Max, mas grande y con otra debajo"""
    y = tono(x, k)
    b = tono(x, k * .5)[:len(y)]
    y = suma(y, hondo * filtro(b, 'low', 900))
    if anillo:
        y = y * (1 - .5 + .5 * np.sin(2 * np.pi * anillo * np.arange(len(y)) / SR))
    return sala(np.tanh(2.2 * y / max(abs(y).max(), 1e-9)), .7, .3, 2600)


def susurro(x, k):
    """voz fantasma: el eco llega ANTES que la voz (reverberacion al reves)"""
    y = tono(x, k)
    al = sala(y[::-1], .8, .9, 5000)[::-1]
    f_ = filtro(abs(al), 'low', 18)
    r = (al * .7 + banda(rng.standard_normal(len(al)), 1500, 6000) * f_ * .5)[:int(1.9 * SR)]
    n = int(.6 * SR)
    r[-n:] *= np.linspace(1, 0, n) ** 2
    return r


# =================================================================== que suena y cuando: [segundo, sonido, a cuantos dB]
SKY = {
    'idle': [[.9, 'x_canto', -33], [3.6, 'x_clics', -36]], 'idle_action': [[.35, 'x_canto', -20], [1.45, 'x_chillido', -15]],
    'attack0': [[.55, 'x_chillido', -11]], 'ataque_pisoton': [[.55, 'x_chillido', -12], [1.62, 'x_nada', -17]],
    'ataque_latido': [[.35, 'x_traga', -12], [1.58, 'x_chillido', -10]], 'ataque_sobrecarga': [[.05, 'x_traga', -14], [.95, 'x_chillido', -8], [2.0, 'x_canto', -20]],
    'ataque_cuchillas': [[.38, 'x_chillido', -11]], 'impact': [[.05, 'x_quejido', -11]], 'victory': [[.3, 'x_canto', -13], [2.0, 'x_clics', -18], [3.3, 'x_canto', -13], [4.6, 'x_chillido', -14]],
    'defeat': [[.1, 'x_quejido', -12], [1.0, 'x_lamento', -13]], 'dodge': [[.03, 'x_nada', -13], [.10, 'aleteo', -15]], 'shield': [[.05, 'aleteo_suave', -18], [.15, 'x_clics', -22]],
    'walk': [[.05, 'x_nada', -21], [.55, 'x_nada', -21]]}
ISO = {
    'idle': [[1.4, 'x_chirrido', -35], [3.6, 'x_gorgoteo', -33]], 'walk': [[.35, 'x_placas', -30]], 'idle_action': [[.8, 'x_chirrido', -20], [2.2, 'x_placas', -20]],
    'attack0': [[.45, 'x_ataque', -11], [1.2, 'x_chirrido', -18]], 'ataque_pisoton': [[.12, 'x_placas', -13], [2.55, 'x_ataque', -14]],
    'ataque_latido': [[.35, 'x_gorgoteo', -14], [1.30, 'x_ataque', -11]], 'ataque_sobrecarga': [[.08, 'x_chirrido', -14], [.35, 'x_placas', -13], [2.70, 'x_ataque', -13]],
    'impact': [[.05, 'x_quejido', -11], [.15, 'x_placas', -16]], 'victory': [[.6, 'x_chirrido', -14], [1.9, 'x_ataque', -13], [3.0, 'x_chirrido', -14]],
    'defeat': [[.1, 'x_quejido', -12], [1.1, 'x_agonia', -14]], 'dodge': [[.05, 'x_placas', -16], [.2, 'x_chirrido', -20]], 'shield': [[.05, 'x_placas', -14]]}
PHAR = {
    'idle': [[1.7, 'x_resopla', -34], [3.6, 'x_bramido', -35]], 'walk': [[.30, 'x_sistro', -34]], 'idle_action': [[.75, 'x_resopla', -19], [2.95, 'x_bramido', -17], [2.35, 'x_sistro', -23]],
    'attack0': [[.10, 'x_resopla', -17], [1.0, 'x_piedras', -19]], 'ataque_pisoton': [[.25, 'x_resopla', -14], [.95, 'x_bramido', -13], [1.5, 'x_piedras', -13]],
    'ataque_latido': [[1.52, 'x_bramido', -11], [2.1, 'x_arena', -17]], 'ataque_sobrecarga': [[.25, 'x_bramido', -13], [.85, 'x_sistro', -16], [1.95, 'x_piedras', -11], [2.5, 'x_arena', -19]],
    'impact': [[.06, 'x_piedras', -18], [.35, 'x_resopla', -18]], 'victory': [[.35, 'x_sistro', -18], [2.0, 'x_sistro', -16], [3.0, 'x_bramido', -10]],
    'defeat': [[.45, 'x_bramido', -15], [2.45, 'x_piedras', -13], [2.8, 'x_arena', -20]], 'dodge': [[.05, 'x_arena', -20], [.4, 'x_sistro', -24]], 'shield': [[.05, 'x_piedras', -20], [.2, 'x_resopla', -20]]}
PHAN = {
    'idle': [[.3, 'x_ronroneo', -33], [2.1, 'x_gota', -35], [3.4, 'x_bufido', -36]], 'idle_action': [[.2, 'x_ronroneo', -19], [1.9, 'x_bufido', -17]],
    'attack0': [[.10, 'x_zarpas', -18], [.60, 'x_bufido', -14]], 'ataque_pisoton': [[.10, 'x_zarpas', -17], [1.05, 'x_rugido', -11], [1.7, 'x_gota', -18]],
    'ataque_latido': [[.55, 'x_ronroneo', -13], [1.52, 'x_rugido', -9], [2.7, 'x_gota', -20]], 'ataque_sobrecarga': [[.15, 'x_ronroneo', -13], [.75, 'x_rugido', -11], [2.2, 'x_gota', -16], [2.5, 'x_bufido', -17]],
    'impact': [[.30, 'x_bufido', -17]], 'victory': [[.4, 'x_ronroneo', -16], [1.75, 'x_rugido', -9], [3.2, 'x_bufido', -15]],
    'defeat': [[.7, 'x_bufido', -17], [2.3, 'x_ronroneo', -18], [2.9, 'x_gota', -20]], 'dodge': [[.05, 'x_zarpas', -18]], 'shield': [[.10, 'x_bufido', -17]], 'walk': [[.6, 'x_gota', -36]]}
LIG = {'dodge': [[.03, 'sacudida', -15], [.10, 'chispazo_suave', -17]], 'shield': [[.05, 'chispazo_suave', -18], [.10, 'grunido_corto', -19]]}
# lo que suma cada Oscuro por encima (sus voces sustituyen a las del Max: mismo nombre de fichero)
OSC = {
    'lightdrog': {'idle': [[1.0, 'x_huesos', -34]], 'walk': [[.25, 'x_huesos', -31]], 'attack0': [[.9, 'x_huesos', -17]], 'ataque_mazazo': [[.45, 'x_huesos', -16], [1.25, 'x_huesos', -14]],
                  'ataque_sobrecarga': [[.05, 'x_huesos', -16]], 'impact': [[.05, 'x_huesos', -13]], 'defeat': [[2.9, 'x_huesos', -12]], 'dodge': [[.10, 'x_huesos', -18]], 'shield': [[.1, 'x_huesos', -19]], 'victory': [[1.6, 'x_huesos', -16]], 'idle_action': [[1.0, 'x_huesos', -19]]},
    'skylance': {'idle': [[.5, 'x_cadena', -35], [4.2, 'x_cadena', -35]], 'walk': [[.3, 'x_cadena', -30]], 'attack0': [[.5, 'x_cadena', -18], [1.05, 'x_filo', -14]], 'ataque_pisoton': [[.9, 'x_cadena', -16], [1.28, 'x_filo', -13]],
                 'ataque_latido': [[.5, 'x_cadena', -18]], 'ataque_sobrecarga': [[.3, 'x_cadena', -15], [1.05, 'x_filo', -13]], 'ataque_cuchillas': [[.85, 'x_filo', -11], [1.2, 'x_cadena', -17]],
                 'impact': [[.05, 'x_cadena', -13]], 'victory': [[.8, 'x_filo', -17], [3.0, 'x_cadena', -17]], 'defeat': [[1.9, 'x_cadena', -12]], 'dodge': [[.1, 'x_cadena', -18]], 'shield': [[.08, 'x_filo', -18]], 'idle_action': [[1.4, 'x_filo', -17]]},
    'isopod': {'idle': [[2.4, 'x_guadana', -37]], 'attack0': [[.55, 'x_guadana', -15], [.96, 'x_guadana', -12], [1.34, 'x_guadana', -14]], 'ataque_pisoton': [[2.78, 'x_guadana', -14]], 'ataque_sobrecarga': [[2.93, 'x_guadana', -12]],
               'impact': [[.05, 'x_guadana', -18]], 'victory': [[2.0, 'x_guadana', -14], [2.4, 'x_guadana', -15]], 'shield': [[.05, 'x_guadana', -17]], 'idle_action': [[1.6, 'x_guadana', -18]]},
    'pharadrax': {'idle': [[.8, 'x_cristal', -36]], 'walk': [[.55, 'x_cristal', -35]], 'attack0': [[.84, 'x_cristal', -16]], 'ataque_pisoton': [[1.4, 'x_cristal', -13]], 'ataque_latido': [[.4, 'x_cristal', -18]],
                  'ataque_sobrecarga': [[.8, 'x_cristal', -16], [1.9, 'x_cristal', -11]], 'impact': [[.05, 'x_cristal', -14]], 'victory': [[1.2, 'x_cristal', -18]], 'defeat': [[2.4, 'x_cristal', -12]], 'shield': [[.05, 'x_cristal', -18]], 'idle_action': [[1.2, 'x_cristal', -20]]},
    'phantire': {'idle': [[1.6, 'x_susurro', -34]], 'attack0': [[.15, 'x_susurro', -17]], 'ataque_pisoton': [[.35, 'x_susurro', -16]], 'ataque_latido': [[.35, 'x_susurro', -14]], 'ataque_sobrecarga': [[1.0, 'x_susurro', -13]],
                 'victory': [[.6, 'x_susurro', -16]], 'defeat': [[1.5, 'x_susurro', -14]], 'shield': [[.05, 'x_susurro', -19]], 'idle_action': [[.6, 'x_susurro', -18]], 'dodge': [[.05, 'x_susurro', -20]]},
}
FAM = {'skylance': (skylance, SKY), 'isopod': (isopod, ISO), 'pharadrax': (pharadrax, PHAR), 'phantire': (phantire, PHAN)}
MEZCLA = {'pup': 1., 'colt': .80, 'max': .66}


def eventos(dirs, base, *extra):
    """base + los nuevos, cada uno con el volumen que haga falta para SONAR a los dB que se piden"""
    ev = {a: [e for e in v if not e[1].startswith('x_')] for a, v in base.items()}
    for ex in extra:
        for a, lista in ex.items():
            for s, nom, db in lista:
                if a in ev and any(e[1] == nom and abs(e[0] - s) < .011 for e in ev[a]):
                    continue
                r = next((d + nom + '.wav' for d in dirs if os.path.exists(d + nom + '.wav')), None)
                if r is None:
                    raise SystemExit('falta %s en %s' % (nom, dirs))
                db += 4 if a in ('idle', 'walk') else 0          # de fondo, pero que se oiga
                ev.setdefault(a, []).append([s, nom, round(db - fuerte(r), 1)])
    for v in ev.values():
        v.sort(key=lambda e: e[0])
    return ev


def main():
    for fam in ('lightdrog', 'skylance', 'isopod', 'pharadrax', 'phantire'):
        for forma in ('pup', 'colt', 'max'):
            D = P + ('perro_dragon1' if (fam, forma) == ('lightdrog', 'pup') else '%s_%s' % (fam, forma)) + '.sonidos/'
            for f in glob.glob(D + 'x_*.wav*'):
                os.remove(f)
            ex = LIG
            if fam in FAM:
                hace, ex = FAM[fam]
                for n, (x, pico) in hace(MEZCLA[forma]).items():
                    guardar(D + n + '.wav', x, pico)
            base = json.load(open(D + 'eventos.json'))
            if fam == 'skylance':                              # vuela: al avanzar no da pisadas, nada
                base['walk'] = []
            if fam in ('lightdrog', 'skylance'):               # no tenian: se rehacen enteros
                base.pop('dodge', None); base.pop('shield', None)
            if fam == 'isopod':
                base.pop('shield', None)
            if fam == 'isopod':
                base['dodge'] = [e for e in base.get('dodge', []) if not e[1].startswith('x_')]
            json.dump(eventos([D], base, ex), open(D + 'eventos.json', 'w'), indent=1)
        M, D = P + fam + '_max.sonidos/', P + fam + '_dark.sonidos/'
        shutil.rmtree(D, ignore_errors=True)
        os.makedirs(D)
        V = lambda n: leer(M + n + '.wav')
        voz = [f[len(M):-4] for f in sorted(glob.glob(M + '*.wav')) if any(q in f for q in ('grunido', 'rugido', 'quejido', 'gimoteo', 'ladrido', 'bramido', 'chillido', 'x_canto', 'x_ataque', 'x_lamento', 'x_agonia', 'risa', 'ronroneo'))]
        voz = [n for n in voz if '_seedance' not in n]
        for n in voz:
            x = V(n)
            y = {'lightdrog': lambda: demonio(x, .82, 0, .7), 'skylance': lambda: demonio(x, .80, 95, .5), 'isopod': lambda: demonio(x, .78, 61, .6),
                 'pharadrax': lambda: demonio(x, .76, 0, .9), 'phantire': lambda: suma(demonio(x, .86, 0, .5), .35 * susurro(x, .9))}[fam]()
            guardar(D + n + '.wav', y, min(abs(x).max() * 1.05, .95))
        nuevos = {'lightdrog': {'x_huesos': (huesos(7, .5), .6), 'x_huesos_b': (huesos(5, .4), .6), 'x_huesos_c': (huesos(9, .6), .6)},
                  'skylance': {'x_cadena': (cadena(8, .4), .5), 'x_cadena_b': (cadena(5, .3), .5), 'x_cadena_c': (cadena(11, .55), .5), 'x_filo': (filo(.7, 1900), .6), 'x_filo_b': (filo(.6, 2150), .6)},
                  'isopod': {'x_guadana': (filo(.55, 1450), .6), 'x_guadana_b': (filo(.5, 1650), .6)},
                  'pharadrax': {'x_cristal': (cristal(7, .35), .5), 'x_cristal_b': (cristal(5, .3), .5), 'x_cristal_c': (cristal(10, .5), .5)},
                  }.get(fam) or {'x_susurro': (susurro(V('x_rugido'), .8), .6), 'x_susurro_b': (susurro(V('x_ronroneo'), 1.3), .6)}      # phantire
        for n, (x, pico) in nuevos.items():
            guardar(D + n + '.wav', x, pico)
        # mismos eventos que el Max (la voz nueva, a la misma fuerza que la vieja) y los suyos
        ev = json.load(open(M + 'eventos.json'))
        for v in ev.values():
            for e in v:
                if os.path.exists(D + e[1] + '.wav'):
                    g = (float(e[2]) if len(e) > 2 else 0.) + fuerte(M + e[1] + '.wav') - fuerte(D + e[1] + '.wav')
                    e[2:] = [round(g, 1)]
        final = {a: list(v) for a, v in ev.items()}
        for a, v in eventos([D, M], {}, OSC[fam]).items():
            final.setdefault(a, []).extend(v)
            final[a].sort(key=lambda e: e[0])
        json.dump(final, open(D + 'eventos.json', 'w'), indent=1)
        print(fam, 'oscuro:', len(voz), 'voces y', len(nuevos), 'nuevos')
    for d in sorted(glob.glob(P + '*.sonidos')):               # comprobacion
        ev = json.load(open(d + '/eventos.json'))
        M = d.replace('_dark', '_max')
        for a, v in ev.items():
            for e in v:
                assert os.path.exists('%s/%s.wav' % (d, e[1])) or os.path.exists('%s/%s.wav' % (M, e[1])), (d, a, e)


main()
