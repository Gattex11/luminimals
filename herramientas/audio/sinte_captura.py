"""Sonido de la captura de un Luminimal (scripts/captura_luz.gd). Todo sintetizado aqui, sin muestras:
  sfx/captura_luz.wav  ~2,4 s que acompanan a la animacion: un brillo que SUBE (acorde de senos que sube de
                       tono con tremolo cada vez mas rapido), chispitas de campana cada vez mas seguidas, un
                       soplido que crece y, al estallar en luz (1,75 s), un golpe brillante con acorde de
                       campanas que se apaga despacio.
Uso: python herramientas/audio/sinte_captura.py   (desde la raiz del proyecto)
"""
import wave
import numpy as np

SR = 44100
rng = np.random.default_rng(11)
T_ESTALLIDO = 1.75          # el mismo instante que el estallido de captura_luz.gd
DUR = 3.6


def guardar(nombre, x):
    x = np.clip(x / max(1e-9, np.abs(x).max()) * 0.9, -1, 1)
    with wave.open(nombre, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print(nombre, '%.2f s' % (len(x) / SR))


def pasa_altos(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.zeros_like(x); prev_x = 0.0; prev_y = 0.0
    for i, v in enumerate(x):
        prev_y = a * (prev_y + v - prev_x)
        prev_x = v
        y[i] = prev_y
    return y


def campana(f, dur, amp=1.0):
    t = np.arange(int(dur * SR)) / SR
    env = np.exp(-t * 6.0 / dur) * np.minimum(1, t / 0.004)
    return amp * env * (np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * f * 2.76 * t)
                        + 0.2 * np.sin(2 * np.pi * f * 5.4 * t))


n = int(DUR * SR)
t = np.arange(n) / SR
x = np.zeros(n)

# 1. el brillo que sube (0 -> estallido): acorde que sube de tono, tremolo que se acelera
sube = np.clip(t / T_ESTALLIDO, 0, 1)
env_sube = sube ** 1.6 * (t < T_ESTALLIDO + 0.05)
f0 = 220 * 2 ** (sube * 2.2)                         # sube ~2 octavas
fase = 2 * np.pi * np.cumsum(f0) / SR
trem = 0.6 + 0.4 * np.sin(2 * np.pi * np.cumsum(4 + 22 * sube) / SR)
for mult, amp in [(1, 1.0), (1.5, 0.6), (2, 0.5), (3, 0.25)]:
    x += 0.35 * amp * env_sube * trem * np.sin(fase * mult)

# 2. chispitas de campana, cada vez mas seguidas
tc = 0.05
while tc < T_ESTALLIDO:
    f = rng.uniform(1800, 4200) * (1 + tc / T_ESTALLIDO * 0.5)
    c = campana(f, 0.25, 0.12 + 0.12 * tc / T_ESTALLIDO)
    i = int(tc * SR)
    x[i:i + len(c)] += c[:n - i]
    tc += rng.uniform(0.02, 0.12) * (1.15 - tc / T_ESTALLIDO)

# 3. soplido que crece hasta el estallido (ruido agudo)
ruido = pasa_altos(rng.standard_normal(n), 2500)
x += 0.25 * ruido * (sube ** 3) * (t < T_ESTALLIDO + 0.02)

# 4. el estallido: golpe brillante + acorde de campanas (do mayor alto) que se apaga
i0 = int(T_ESTALLIDO * SR)
golpe = pasa_altos(rng.standard_normal(int(0.35 * SR)), 1200) * np.exp(-np.arange(int(0.35 * SR)) / SR * 14)
x[i0:i0 + len(golpe)] += 0.9 * golpe
for f, a in [(1046.5, 1.0), (1318.5, 0.8), (1568.0, 0.7), (2093.0, 0.5), (3136.0, 0.3)]:
    c = campana(f, DUR - T_ESTALLIDO, 0.45 * a)
    x[i0:i0 + len(c)] += c[:n - i0]

# fundido final
x *= np.minimum(1, (DUR - t) / 0.3)
guardar('sfx/captura_luz.wav', x)
