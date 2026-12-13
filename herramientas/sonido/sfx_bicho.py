"""Sonidos ORIGINALES de BICHO para los Isopod (caparazon de quitina), sintetizados desde cero.

La quitina suena como un plastico duro y hueco: golpes muy cortos y secos con dos o tres resonancias medias
que se apagan enseguida (nada de la cola larga del metal).
  bicho_pinchazo   el aguijonazo: chasquido seco, crujido de placas que ceden (racimo de micro-chasquidos),
                   un toque humedo que baja de tono y un golpe sordo de cuerpo
  bicho_chasquido  las pinzas cerrandose: clac-clac de dos placas de caparazon chocando
Y sus entradas en el eventos.json (attack0, ataque_pisoton y ataque_sobrecarga, en el instante del golpe);
el resto del json no se toca.

Uso: python sfx_bicho.py <carpeta <isopod>.sonidos> [afinacion]
  afinacion: cuanto mas pequeno, mas agudo (Pup 1.3, Colt 1.12, Max 1.0; el Oscuro usa los del Max)
"""
import sys, os, json, wave
import numpy as np
from scipy import signal

SR = 44100
rng = np.random.default_rng(31)


def n_of(d):
    return int(SR * d)


def t_axis(d):
    return np.arange(n_of(d)) / SR


def reson(x, f, t60):
    """resonador de 2 polos (un modo del caparazon)"""
    r = np.exp(-6.91 / (t60 * SR))
    w = 2 * np.pi * f / SR
    return signal.lfilter([1 - r], [1, -2 * r * np.cos(w), r * r], x)


def banda(x, f0, f1):
    b, a = signal.butter(2, [f0 / (SR / 2), min(f1 / (SR / 2), 0.99)], 'band')
    return signal.lfilter(b, a, x)


def clic(n, i, largo=0.0015, g=1.0):
    """impulso de ruido muy corto en la muestra i"""
    x = np.zeros(n)
    k = min(n_of(largo), n - i)
    if k > 0:
        x[i:i + k] = g * rng.standard_normal(k) * np.linspace(1, 0, k)
    return x


def caparazon(x, modos=((2200, 0.05), (3400, 0.035), (4900, 0.025)), afina=1.0):
    return sum(reson(x, f * afina, t) for f, t in modos)


def final(x, pico=0.89):
    x = np.tanh(1.6 * x / (np.max(np.abs(x)) or 1)) / np.tanh(1.6)
    x[-n_of(0.008):] *= np.linspace(1, 0, n_of(0.008))
    return x / (np.max(np.abs(x)) or 1) * pico


def pinchazo(d=0.45):
    t = t_axis(d)
    n = len(t)
    golpe = clic(n, 0, 0.002, 1.0)
    crujido = np.zeros(n)                                     # placas que ceden: 9 chasquidos en 40 ms
    for k in range(9):
        i = n_of(0.004 + 0.04 * (k / 8) ** 1.4 + rng.uniform(0, 0.003))
        crujido += clic(n, i, 0.0008, rng.uniform(0.35, 0.9))
    quitina = caparazon(golpe * 1.5 + crujido, afina=1.0)
    humedo = banda(rng.standard_normal(n), 250, 1100)          # chof: baja de tono y se apaga
    humedo = signal.lfilter([1], [1, -0.6], humedo) * np.exp(-t / 0.06) * np.clip(t / 0.01, 0, 1)
    tono = np.sin(2 * np.pi * np.cumsum(np.interp(t, [0, 0.12], [520, 210])) / SR) * np.exp(-t / 0.05)
    sordo = np.sin(2 * np.pi * 95 * t) * np.exp(-t / 0.045)
    x = (1.0 * quitina / np.max(np.abs(quitina)) + 0.6 * banda(golpe + crujido, 1500, 12000) / np.max(np.abs(crujido))
         + 0.3 * humedo / np.max(np.abs(humedo)) + 0.15 * tono + 0.22 * sordo)
    return final(x)


def chasquido(d=0.3):
    t = t_axis(d)
    n = len(t)
    x = np.zeros(n)
    for i0, g in ((0.0, 1.0), (0.055, 0.75)):                 # clac-clac
        c = clic(n, n_of(i0), 0.001, g)
        x += caparazon(c, modos=((1650, 0.03), (2950, 0.022), (4400, 0.015))) + 0.4 * banda(c, 2500, 12000)
    return final(x)


def afinar(x, k):
    if abs(k - 1) < 1e-3:
        return x
    return signal.resample_poly(x, 100, int(round(100 * k)))


def guardar(ruta, x):
    with wave.open(ruta, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())


# instantes de golpe (iso_max_anim.py / .rayos.json "_golpes"): attack0 0.96, ataque_pisoton 1.52, ataque_sobrecarga 1.76
NUEVOS = {
    'attack0': [[0.93, 'bicho_chasquido', -4.0], [0.96, 'bicho_pinchazo', 0.0]],      # cierra las garras y pincha
    'ataque_pisoton': [[1.52, 'bicho_pinchazo', -3.0]],                                # el rodillo se clava al chocar
    'ataque_sobrecarga': [[1.77, 'bicho_pinchazo', -2.0]],                             # la bola acorazada cae encima
}

if __name__ == '__main__':
    out = sys.argv[1]
    k = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    for nombre, fn in (('bicho_pinchazo', pinchazo), ('bicho_chasquido', chasquido)):
        x = afinar(fn(), k)
        guardar(os.path.join(out, nombre + '.wav'), x)
        print('%-16s %.2f s' % (nombre, len(x) / SR))
    jf = os.path.join(out, 'eventos.json')
    with open(jf, encoding='utf-8') as f:
        eventos = json.load(f)
    for anim, evs in NUEVOS.items():
        lista = [e for e in eventos.get(anim, []) if not str(e[1]).startswith('bicho_')]   # se puede repetir sin duplicar
        eventos[anim] = lista + evs
    with open(jf, 'w', encoding='utf-8') as f:
        json.dump(eventos, f, indent=1)
    print('eventos.json')
