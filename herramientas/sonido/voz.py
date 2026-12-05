"""Motor de voz FUENTE-FILTRO para criaturas (perro-dragon), hecho desde cero.

Asi suena una voz de verdad:
  1. FUENTE: las cuerdas vocales sueltan pulsos de aire (modelo de Rosenberg).
     Nunca son perfectos: jitter (el tono tiembla), shimmer (la fuerza tiembla),
     subarmonicos (ronquera / rugido) y aire de respiracion pegado a cada pulso.
  2. FILTRO: el tracto vocal (garganta + hocico) resuena en unas frecuencias,
     los FORMANTES. Al abrir la boca sube F1; el hocico largo de un perro grande
     los baja. Se modelan como resonadores de Klatt en cascada que se mueven
     a lo largo del sonido (la boca se abre y se cierra mientras ladra).
  3. CUERPO: una capa de pecho una octava por debajo (tamano de dragon),
     saturacion suave (fuerza) y una pizca de sala (que no suene "en el vacio").

Todas las curvas se dan como [(segundos, valor), ...].
"""
import math
import numpy as np

SR = 44100
rng = np.random.default_rng(11)


# --------------------------------------------------------------- utilidades --
def n_of(dur):
    return int(SR * dur)


def curve(pts, dur):
    """curva por puntos (segundos, valor) -> array por muestra, suavizada"""
    t = np.arange(n_of(dur)) / SR
    y = np.interp(t, [p[0] for p in pts], [p[1] for p in pts])
    return smooth(y, 120.0)


def smooth(x, hz):
    """filtro de un polo para quitar esquinas a las curvas"""
    a = math.exp(-2 * math.pi * hz / SR)
    y = np.empty_like(x)
    acc = x[0]
    for i in range(len(x)):
        acc = a * acc + (1 - a) * x[i]
        y[i] = acc
    return y


def slow_noise(n, hz):
    """ruido lento (deriva natural), media 0, ~desv 1"""
    k = max(int(SR / hz), 1)
    pts = rng.standard_normal(n // k + 3)
    return np.interp(np.arange(n) / k, np.arange(len(pts)), pts)[:n]


def resonator(x, F, BW):
    """resonador de Klatt (2 polos, ganancia 1 en DC). F y BW escalar o array."""
    n = len(x)
    F = np.broadcast_to(np.asarray(F, float), (n,))
    BW = np.broadcast_to(np.asarray(BW, float), (n,))
    T = 1.0 / SR
    C = -np.exp(-2 * math.pi * BW * T)
    B = 2 * np.exp(-math.pi * BW * T) * np.cos(2 * math.pi * np.minimum(F, SR * 0.45) * T)
    A = 1 - B - C
    y = np.empty(n)
    y1 = y2 = 0.0
    for i in range(n):
        y0 = A[i] * x[i] + B[i] * y1 + C[i] * y2
        y2, y1 = y1, y0
        y[i] = y0
    return y


def onepole(x, hz, kind='lp'):
    a = math.exp(-2 * math.pi * hz / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = a * acc + (1 - a) * x[i]
        y[i] = acc
    return y if kind == 'lp' else x - y


def bandnoise(dur, F, BW, color=None):
    """ruido coloreado por un resonador (aire, roce, soplido)"""
    v = rng.standard_normal(n_of(dur))
    return resonator(v, F, BW)


def soft(x, k=1.5):
    return np.tanh(x * k) / math.tanh(k)


def env_ar(dur, a, r_shape=3.0, hold=0.0):
    """ataque lineal + caida exponencial"""
    n = n_of(dur)
    t = np.arange(n) / SR
    e = np.where(t < a, t / max(a, 1e-4), np.exp(-r_shape * np.clip(t - a - hold, 0, None) / max(dur - a, 1e-4)))
    tail = np.clip((dur - t) / 0.012, 0, 1)        # sin clics al final
    return e * tail


def norm(x, peak=1.0):
    m = np.max(np.abs(x)) or 1.0
    return x / m * peak


def mix(*parts):
    n = max(len(p) for _, p in parts)
    out = np.zeros(n)
    for g, p in parts:
        out[:len(p)] += g * p
    return out


def at(x, t, total):
    """coloca x empezando en t segundos dentro de un buffer de 'total' s"""
    out = np.zeros(n_of(total))
    i = n_of(t)
    k = min(len(x), len(out) - i)
    if k > 0:
        out[i:i + k] = x[:k]
    return out


def room(x, wet=0.1, t60=0.3, bright=2800):
    """sala pequena: unas reflexiones tempranas + cola difusa"""
    n = n_of(t60)
    t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-6.9 * t / t60)
    ir = onepole(ir, bright)
    ir[:n_of(0.004)] = 0
    for d, g in ((0.007, 0.5), (0.013, 0.35), (0.021, 0.25)):   # paredes cercanas
        ir[n_of(d)] += g * 8
    ir /= np.sqrt(np.sum(ir ** 2)) or 1
    y = np.fft.irfft(np.fft.rfft(x, len(x) + n) * np.fft.rfft(ir, len(x) + n), len(x) + n)
    out = np.zeros(len(x) + n)
    out[:len(x)] = x
    return out + wet * y * (np.max(np.abs(x)) / (np.max(np.abs(y)) or 1))


# ------------------------------------------------------------------- fuente --
def glottal(f0, oq=0.6, sq=2.5, jitter=0.01, cycle_jitter=0.01, shimmer=0.06,
            subharm=0.0, breath=0.05):
    """pulsos de las cuerdas vocales.
    f0: array por muestra (Hz). oq: fraccion abierta del ciclo (baja = voz
    apretada / rugido). sq: asimetria (cierre brusco = voz brillante).
    subharm: cada 2 ciclos uno sale mas flojo -> ronquera / octava de abajo."""
    f0 = np.asarray(f0, float)
    n = len(f0)
    f = f0 * (1 + jitter * slow_noise(n, 30))
    tp = oq * sq / (1 + sq)
    tn = oq / (1 + sq)
    flow = np.empty(n)
    ph, amp, cj, cyc = 0.0, 1.0, 1.0, 0
    for i in range(n):
        ph += f[i] * cj / SR
        if ph >= 1.0:
            ph -= 1.0
            cyc += 1
            amp = max(0.0, 1 + shimmer * rng.standard_normal())
            if subharm and cyc % 2:
                amp *= 1 - subharm
            cj = 1 + cycle_jitter * rng.standard_normal()
        if ph < tp:
            g = 0.5 * (1 - math.cos(math.pi * ph / tp))
        elif ph < tp + tn:
            g = math.cos(0.5 * math.pi * (ph - tp) / tn)
        else:
            g = 0.0
        flow[i] = g * amp
    src = np.diff(flow, prepend=0.0)                    # derivada = radiacion por la boca
    src /= (np.max(np.abs(src)) or 1)
    asp = onepole(rng.standard_normal(n), 1500, 'hp') * (0.3 + flow)   # aire pegado al pulso
    return src + breath * asp


def tract(x, formants):
    """cascada de formantes [(F, BW), ...] (cada uno escalar o array)"""
    y = x
    for F, BW in formants:
        y = resonator(y, F, BW)
    return y


# ----------------------------------------- tracto de perro-dragon (formantes) --
# hocico largo de bicho grande (~25 cm): formantes bajos y juntos.
def boca(abertura, dur, nasal=0.0):
    """formantes en funcion de la abertura de la boca (0 cerrada .. 1 abierta).
    abertura: curva [(s, v)] o escalar."""
    a = curve(abertura, dur) if isinstance(abertura, list) else np.full(n_of(dur), float(abertura))
    F1 = 280 + 480 * a
    F2 = 950 + 520 * a
    F3 = 2250 + 300 * a
    F4 = 3300 + 200 * a
    bw = 1 + 0.6 * nasal
    return [(F1, 90 * bw), (F2, 130 * bw), (F3, 200 * bw), (F4, 280 * bw), (4400, 400)]


def pecho(f0, dur, gain=0.35):
    """capa de dragon: una octava por debajo, solo graves (tamano)"""
    s = glottal(np.asarray(f0) * 0.5, oq=0.45, jitter=0.03, cycle_jitter=0.04, shimmer=0.2, breath=0.0)
    return gain * onepole(tract(s, [(220, 120), (700, 200)]), 900)
