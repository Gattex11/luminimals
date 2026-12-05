"""Libreria de sonidos de PERRO-DRAGON (voces y cuerpo), sobre voz.py.

Cada funcion devuelve un array float (sin normalizar) a voz.SR.
Pensados para ir pegados a la animacion: la duracion de cada uno coincide
con lo que la boca esta abierta en pantalla.
"""
import math
import numpy as np
import voz
from voz import (SR, rng, n_of, curve, glottal, tract, boca, pecho, resonator, onepole,
                 bandnoise, soft, env_ar, mix, at, room)


# ------------------------------------------------------------------ voces ----
def ladrido(tono=1.0, dur=0.22, ronco=0.25):
    """WOOF: golpe de aire, la boca se abre de golpe, el tono sube y cae.
    tono 1 = perro grande; ronco = rugosidad de dragon."""
    d = dur
    f0 = curve([(0, 190), (0.02, 290), (0.06, 275), (d * 0.6, 220), (d, 160)], d) * tono
    src = glottal(f0, oq=0.55, sq=3.0, jitter=0.03, cycle_jitter=0.02, shimmer=0.12,
                  subharm=ronco, breath=0.25)
    abre = [(0, 0.15), (0.025, 1.0), (d * 0.55, 0.8), (d, 0.25)]
    v = tract(src, boca(abre, d))
    # el "W" inicial: empujon de aire ruidoso de 15 ms
    golpe = bandnoise(0.03, 900, 700) * env_ar(0.03, 0.002, 6)
    v = mix((1.0, v), (0.5, at(golpe, 0, d)), (1.0, pecho(f0, d, 0.5)))
    v *= env_ar(d, 0.006, 2.2)
    return room(soft(v / (np.max(np.abs(v)) or 1) * 1.2, 1.6), 0.10)


def grunido(dur=0.9, base=82, abre_final=0.0):
    """GRRRR: pulsos lentos e irregulares (casi fritura vocal), boca casi cerrada,
    vibracion de pecho. abre_final > 0 -> ensena los dientes al final."""
    d = dur
    f0 = curve([(0, base * 0.9), (d * 0.3, base * 1.05), (d * 0.7, base), (d, base * 0.92)], d)
    f0 = f0 * (1 + 0.05 * np.sin(2 * math.pi * 2.3 * np.arange(len(f0)) / SR))
    src = glottal(f0, oq=0.35, sq=1.8, jitter=0.05, cycle_jitter=0.08, shimmer=0.35,
                  subharm=0.3, breath=0.18)
    abre = [(0, 0.05), (d * 0.7, 0.12), (d, 0.12 + abre_final)]
    v = tract(src, boca(abre, d, nasal=0.8))
    # traqueteo de garganta: modulacion rapida e irregular
    t = np.arange(len(v)) / SR
    rattle = 1 + 0.35 * np.sin(2 * math.pi * 24 * t + 2 * voz.slow_noise(len(v), 6))
    v = mix((1.0, v * rattle), (1.0, pecho(f0, d, 0.9)))
    swell = curve([(0, 0), (0.1, 0.8), (d * 0.5, 1.0), (d - 0.12, 0.9), (d, 0)], d)
    v *= swell
    return room(soft(v / (np.max(np.abs(v)) or 1) * 1.4, 1.8), 0.08)


def rugido_corto(dur=0.22, base=150):
    """GRAH: arranque de mordisco, boca muy abierta, voz apretada y rasposa."""
    d = dur
    f0 = curve([(0, base * 0.8), (0.04, base * 1.3), (d * 0.7, base * 1.1), (d, base * 0.8)], d)
    src = glottal(f0, oq=0.4, sq=3.5, jitter=0.05, cycle_jitter=0.05, shimmer=0.25,
                  subharm=0.45, breath=0.35)
    v = tract(src, boca([(0, 0.4), (0.03, 1.0), (d, 0.9)], d))
    v = mix((1.0, v), (1.0, pecho(f0, d, 0.7)))
    v *= env_ar(d, 0.01, 1.2)
    return room(soft(v / (np.max(np.abs(v)) or 1) * 1.6, 2.2), 0.08)


def quejido(dur=0.45):
    """KAI!: gañido agudo al recibir el golpe, con temblor, y se apaga nasal."""
    d = dur
    f0 = curve([(0, 600), (0.03, 1000), (0.09, 950), (0.2, 720), (d, 520)], d)
    t = np.arange(len(f0)) / SR
    f0 = f0 * (1 + 0.035 * np.sin(2 * math.pi * 7 * t) * np.clip((t - 0.08) / 0.1, 0, 1))
    src = glottal(f0, oq=0.65, sq=3.0, jitter=0.015, cycle_jitter=0.01, shimmer=0.06,
                  subharm=0.12, breath=0.15)
    abre = [(0, 0.5), (0.04, 0.9), (0.22, 0.5), (d, 0.05)]
    v = tract(src, boca(abre, d, nasal=0.3))
    v *= curve([(0, 0), (0.008, 1), (0.12, 0.85), (d * 0.75, 0.35), (d, 0)], d)
    return room(soft(v / (np.max(np.abs(v)) or 1), 1.3), 0.10)


def gimoteo(dur=0.6):
    """mmmh: lloriqueo de perro con la boca cerrada (por la nariz)."""
    d = dur
    f0 = curve([(0, 520), (d * 0.4, 640), (d, 480)], d)
    src = glottal(f0, oq=0.7, jitter=0.01, shimmer=0.05, breath=0.2)
    v = tract(src, [(260, 60), (1000, 250), (2300, 300), (3300, 400)])
    v *= curve([(0, 0), (0.06, 1), (d - 0.1, 0.7), (d, 0)], d)
    return room(v / (np.max(np.abs(v)) or 1), 0.08)


def jadeo(slow=1.0, voz_mix=0.08):
    """HAH-heh: soplo fuera (fuerte) y dentro (flojo) por la boca abierta.
    Casi todo es aire filtrado por los formantes; un pelin de voz le da vida."""
    total = 0.5 * slow
    def soplo(dur, abre, gain, hp):
        n = n_of(dur)
        aire = onepole(rng.standard_normal(n), hp, 'hp')
        vo = glottal(np.full(n, 135.0), oq=0.7, breath=0.0) * voz_mix
        v = tract(aire + vo, boca(abre, dur))
        e = curve([(0, 0), (dur * 0.2, 1), (dur, 0)], dur) ** 1.5
        return gain * v * e
    fuera = soplo(0.17 * slow, 0.85, 1.0, 300)
    dentro = soplo(0.13 * slow, 0.65, 0.55, 900)
    v = mix((1.0, at(fuera, 0, total)), (1.0, at(dentro, 0.24 * slow, total)))
    return room(v, 0.06)


def olfateo():
    """snf-snf-snf ... pfff: aire entrando rapido por la nariz y soplido final."""
    total = 0.55
    out = np.zeros(n_of(total))
    for k, t0 in enumerate((0.0, 0.12, 0.23)):
        d = 0.075
        n = n_of(d)
        tt = np.arange(n) / SR
        sube = 1 + 0.25 * tt / d                             # el aire acelera
        v = rng.standard_normal(n)
        v = resonator(v, 2600 * sube, 700) + 0.6 * resonator(v, 5200 * sube, 1500)
        v = onepole(v, 1200, 'hp')
        v *= curve([(0, 0), (0.012, 1), (d, 0)], d) * (1 - 0.15 * k)
        out += at(v, t0, total)
    d = 0.13
    pff = onepole(rng.standard_normal(n_of(d)), 700, 'hp')
    pff = resonator(pff, 1500, 900) * curve([(0, 0), (0.02, 1), (d, 0)], d) * 0.45
    out += at(pff, 0.38, total)
    return room(out, 0.05)


# ------------------------------------------------------------------ cuerpo ----
def modos(freqs, decays, gains, dur):
    """golpe de algo duro: suma de senos amortiguados (modos de vibracion)"""
    t = np.arange(n_of(dur)) / SR
    return sum(g * np.sin(2 * math.pi * f * t) * np.exp(-t * dk) for f, dk, g in zip(freqs, decays, gains))


def mordisco():
    """CHAK: rafaga de aire, las mandibulas chocan (dientes = modos agudos),
    rebote pequeno y golpe sordo del craneo."""
    total = 0.3
    aire = bandnoise(0.05, curve([(0, 700), (0.05, 2600)], 0.05), 900)
    aire *= curve([(0, 0), (0.04, 1), (0.05, 0)], 0.05)
    dientes = modos((2350, 3720, 5150, 7300), (90, 120, 160, 220), (1.0, 0.7, 0.45, 0.3), 0.12)
    click = rng.standard_normal(n_of(0.002))
    craneo = modos((118, 260), (60, 80), (1.0, 0.4), 0.1)
    v = mix((0.35, at(aire, 0, total)),
            (1.6, at(dientes, 0.045, total)), (0.9, at(click, 0.045, total)),
            (0.55, at(dientes, 0.063, total)),
            (0.45, at(craneo, 0.045, total)))
    return room(soft(v, 1.2), 0.08)


def paso(peso=1.0):
    """pata pesada: golpe sordo + pecho, roce de tierra, chinitas y unas
    unas (garras) que tocan el suelo justo despues."""
    total = 0.22
    t = np.arange(n_of(0.14)) / SR
    f = 52 + 30 * np.exp(-t * 30)
    golpe = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t * (28 / peso))
    cuerpo = modos((170,), (45,), (0.4,), 0.1)
    roce = onepole(rng.standard_normal(n_of(0.06)), 1100) * curve([(0, 0), (0.004, 1), (0.06, 0)], 0.06)
    n = n_of(0.09)
    granos = (rng.random(n) < 0.004) * rng.standard_normal(n) * np.exp(-np.arange(n) / SR * 35)
    granos = resonator(granos, 3200, 1500)
    out = mix((1.0 * peso, at(golpe, 0, total)), (0.6 * peso, at(cuerpo, 0, total)),
              (0.5, at(roce, 0.002, total)), (0.6, at(granos, 0.008, total)))
    for t0, g in ((0.012, 0.3), (0.026, 0.22)):
        out += at(modos((3300, 4900), (260, 320), (g, g * 0.6), 0.04), t0, total)
    return room(soft(out, 1.3), 0.06)


def sacudida(dur=0.6):
    """perro sacudiendose: ~11 golpes de piel/orejas que se aceleran y frenan,
    cada uno un 'flap' de aire + chasquido de piel."""
    total = dur
    out = np.zeros(n_of(total))
    t0, k = 0.02, 0
    while t0 < dur - 0.08:
        fr = 0.9 - 0.4 * math.sin(math.pi * t0 / dur)       # mas rapido en el centro
        g = math.sin(math.pi * min(t0 / dur * 1.1, 1)) + 0.15
        d = 0.06
        flap = bandnoise(d, 700 + 400 * rng.random(), 900) * curve([(0, 0), (0.006, 1), (d, 0)], d)
        piel = modos((260 + 40 * rng.random(),), (70,), (0.6,), 0.05)
        out += at(mix((g, flap), (g * 0.6, piel)), t0, total)
        t0 += 0.055 * fr / 0.9 + 0.004 * rng.standard_normal()
        k += 1
    return room(out, 0.07)


# ======================================================= capas de DRAGON REAL ==
# muestras CC0 de Freesound (ver freesound_cc0/CREDITOS.txt), troceadas por
# freesound_preparar.py. El perro (sintesis) pone el ritmo y la forma, sincronizados
# con la boca; el dragon real pone la textura (rasposo, humedo, enorme).
import os, wave as _wave
_TROZOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'freesound_cc0', 'trozos')


def muestra(nombre):
    with _wave.open(os.path.join(_TROZOS, nombre + '.wav')) as w:
        return np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(float) / 32768


def tono(x, semitonos):
    """cambia el tono remuestreando (sube tono = mas pequeno y mas corto)"""
    r = 2 ** (semitonos / 12)
    i = np.arange(0, len(x) - 1, r)
    return np.interp(i, np.arange(len(x)), x)


def ventana(x, dur, donde='max', ataque=0.01, caida=None):
    """recorta 'dur' segundos: la zona mas intensa ('max'), el principio ('ini')
    o un instante concreto en segundos; con fundidos para que no haga clic."""
    n = n_of(dur)
    if len(x) <= n:
        y = np.zeros(n); y[:len(x)] = x
    else:
        if donde == 'max':
            e = np.convolve(x ** 2, np.ones(n), 'valid')
            i0 = int(np.argmax(e))
        elif donde == 'ini':
            i0 = 0
        else:
            i0 = min(n_of(donde), len(x) - n)
        y = x[i0:i0 + n].copy()
    caida = caida or dur * 0.35
    t = np.arange(n) / SR
    y *= np.clip(t / ataque, 0, 1) * np.clip((dur - t) / caida, 0, 1)
    return y


def capa(nombre, dur, semitonos=3.0, donde='max', **kw):
    x = tono(muestra(nombre), semitonos)
    y = ventana(x, dur, donde, **kw)
    return y / (np.max(np.abs(y)) or 1)


def _n(x):
    return x / (np.max(np.abs(x)) or 1)


def hibrido(perro, dragon, g_perro=1.0, g_dragon=0.6, sat=1.4, sala=0.08):
    v = mix((g_perro, _n(perro)), (g_dragon, dragon))
    return room(soft(_n(v) * 1.1, sat), sala)


# ---------------------------------------------------------- sonidos hibridos --
def h_grunido(dur=0.52):
    """gruñido de perro con la boca casi cerrada + rumble de dragon real"""
    perro = grunido(dur, 84, abre_final=0.25)[:n_of(dur)]
    drag = capa('05_growl9_00', dur, 2.0, ataque=0.06)
    return hibrido(perro, drag, 0.8, 0.9, 1.6)


def h_grunido_corto(dur=0.4):
    perro = grunido(dur, 95)[:n_of(dur)]
    drag = capa('04_growl7_00', dur, 2.0, 'ini', ataque=0.03)
    return hibrido(perro, drag, 0.8, 0.85, 1.5)


def h_rugido_corto(dur=0.24):
    """GRAH con la boca abierta antes del mordisco"""
    perro = rugido_corto(dur)[:n_of(dur)]
    drag = capa('10_dino_hiss_roar_01', dur, 3.0, 'ini', ataque=0.008)
    return hibrido(perro, drag, 0.7, 1.0, 2.0)


def h_ladrido(t=1.0, dur=0.22, ronco=0.25, trozo='10_dino_hiss_roar_03'):
    """WOOF de perro con la garganta rasposa de dragon por debajo"""
    perro = ladrido(t, dur, ronco)[:n_of(dur)]
    drag = capa(trozo, dur, 4.0 * t, 'ini', ataque=0.004, caida=dur * 0.6)
    return hibrido(perro, drag, 1.0, 0.55, 1.6)


def h_quejido(dur=0.45):
    """gañido de perro + un siseo de dragon que se escapa"""
    perro = quejido(dur)[:n_of(dur)]
    drag = capa('06_beast_snarling_00', dur, 5.0, ataque=0.02)
    return hibrido(perro, drag, 1.0, 0.35, 1.3)


def h_jadeo(slow=1.0):
    """el ritmo de jadeo del perro (sincronizado con la boca) con aliento de bestia"""
    total = 0.5 * slow
    perro = jadeo(slow)[:n_of(total)]
    fuera = capa('08_respiracion_pesada_00', 0.17 * slow, 3.0, ataque=0.02)
    dentro = capa('08_respiracion_pesada_01', 0.13 * slow, 3.0, ataque=0.02)
    drag = mix((1.0, at(fuera, 0, total)), (0.55, at(dentro, 0.24 * slow, total)))
    return hibrido(perro, drag, 0.7, 0.8, 1.0, 0.05)
