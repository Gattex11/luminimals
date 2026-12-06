"""Sonidos sintetizados para el capitulo del Skylance (caza_agua.gd). Todo generado aqui, sin muestras:
  sfx/aro.wav        campanilla brillante al cruzar un aro de luz (dos parciales que suben + chispeo)
  sfx/fallo.wav      aro fallado: un «bup» grave que baja
  sfx/submarino.wav  ambiente bajo el agua en bucle (ruido filtrado que respira + burbujitas sueltas)
Uso: python herramientas/audio/sinte_agua.py   (desde la raiz del proyecto)
"""
import wave
import numpy as np

SR = 44100
rng = np.random.default_rng(7)


def guardar(nombre, x):
    x = np.clip(x / max(1e-9, np.abs(x).max()) * 0.85, -1, 1)
    with wave.open(nombre, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print(nombre, '%.2f s' % (len(x) / SR))


def pasa_bajos(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.zeros_like(x); s = 0.0
    for i, v in enumerate(x):
        s = (1 - a) * v + a * s
        y[i] = s
    return y


# --- aro: arpegio rapido hacia arriba con cola brillante
t = np.arange(int(SR * 0.9)) / SR
x = np.zeros_like(t)
for k, (f, t0) in enumerate([(880, 0.0), (1318.5, 0.05), (1760, 0.1), (2637, 0.15)]):
    tt = np.clip(t - t0, 0, None)
    env = (t >= t0) * np.exp(-tt * (6 - k)) * (1 - np.exp(-tt * 400))
    x += env * (np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * f * 2.01 * tt)) * (1.0 - 0.12 * k)
chispa = rng.standard_normal(len(t)) * np.exp(-t * 9) * 0.05
x += chispa - pasa_bajos(chispa, 3000)
guardar('sfx/aro.wav', x)

# --- fallo: bup grave descendente
t = np.arange(int(SR * 0.45)) / SR
f = 260 * np.exp(-t * 2.2)
fase = 2 * np.pi * np.cumsum(f) / SR
x = np.sin(fase) * np.exp(-t * 7) * (1 - np.exp(-t * 300))
x += 0.3 * np.sin(2 * fase) * np.exp(-t * 10)
guardar('sfx/fallo.wav', x)

# --- ambiente submarino (bucle de 12 s, el final empalma con el principio)
D = 12.0
n = int(SR * D)
t = np.arange(n) / SR
ruido = rng.standard_normal(n)
grave = pasa_bajos(pasa_bajos(ruido, 220), 220)
respira = 0.75 + 0.25 * np.sin(2 * np.pi * t / D * 2) + 0.1 * np.sin(2 * np.pi * t / D * 5)
x = grave / np.abs(grave).max() * respira
# zumbido muy grave (presion del agua)
x += 0.08 * np.sin(2 * np.pi * 48 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * t / D * 3))
# burbujitas: chirridos cortos que suben
for _ in range(38):
    t0 = rng.uniform(0, D - 0.2)
    d = rng.uniform(0.02, 0.06)
    i0 = int(t0 * SR); m = int(d * SR)
    tt = np.arange(m) / SR
    f0 = rng.uniform(500, 1400)
    fb = f0 * (1 + 2.5 * tt / d)
    b = np.sin(2 * np.pi * np.cumsum(fb) / SR) * np.sin(np.pi * tt / d) ** 2 * rng.uniform(0.08, 0.22)
    x[i0:i0 + m] += b
# empalme del bucle: fundido cruzado de 0.5 s
c = int(SR * 0.5)
r = np.linspace(0, 1, c)
x[:c] = x[:c] * r + x[-c:] * (1 - r)
x = x[:-c]
guardar('sfx/submarino.wav', x)
