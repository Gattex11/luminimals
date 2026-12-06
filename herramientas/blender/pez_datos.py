"""(SKYLANCE, pez volador) Datos del juego para el pez: <nombre>.rayos.json y <nombre>.sonidos/ (+ eventos.json).

El pez NO es electrico (es de agua): su .rayos.json lleva "_electrico": false (sin relampagos ni
chispas) y "_golpes" con el instante en que conecta cada ataque (el duelo lo usa para esquivas/dano).
Sonidos: mordiscos, latigazo y sacudida del Lightdrog (nada electrico ni de perro) + sonidos de AGUA
y ALETEOS sintetizados aqui mismo. Los aleteos tambien se guardan como pisada_1..4 (el duelo las usa
al esquivar: asi el pez aletea en vez de dar pasos).
Uso: python pez_datos.py [nombre] [escala] [nombre visible]   (por defecto skylance_pup 1.0 "Skylance Pup")
"""
import json, os, shutil, sys, wave
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
PROPIAS = os.path.normpath(os.path.join(AQUI, '..', '..', 'criaturas', 'propias'))
NOMBRE = sys.argv[1] if len(sys.argv) > 1 else 'skylance_pup'
ESCALA = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
VISIBLE = sys.argv[3] if len(sys.argv) > 3 else NOMBRE.replace('_', ' ').title()
COLT = os.path.join(PROPIAS, 'lightdrog_colt')

# ---------------------------------------------------------------- rayos ----
r = {
    '_electrico': False,
    '_escala': ESCALA,
    '_material': {'metal': 0.0, 'brillo': 0.28, 'plastico': 0.45},
    # instante (s) en que conecta cada ataque, igual que en pez_anim.py
    '_golpes': {'attack0': 1.05, 'ataque_pisoton': 1.3, 'ataque_latido': 1.65, 'ataque_sobrecarga': 1.05},
}
json.dump(r, open(os.path.join(PROPIAS, NOMBRE + '.rayos.json'), 'w', encoding='utf-8'), indent=1)

# --------------------------------------------------------------- sonidos ----
DST = os.path.join(PROPIAS, NOMBRE + '.sonidos')
os.makedirs(DST, exist_ok=True)
SR = 44100
for f_ in os.listdir(DST):                       # empezar limpio (quita lo electrico de versiones viejas)
    os.remove(os.path.join(DST, f_))
COMUNES = ['latigazo', 'mordisco', 'mordisco_fuerte', 'mordisco_real', 'paso_suave', 'sacudida']
for n in COMUNES:
    shutil.copyfile(os.path.join(COLT + '.sonidos', n + '.wav'), os.path.join(DST, n + '.wav'))


def guardar(nombre, x):
    x = np.clip(x / (np.abs(x).max() + 1e-9) * 0.8, -1, 1)
    with wave.open(os.path.join(DST, nombre + '.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype('<i2').tobytes())


def aleteo(dur, corte, semilla, cuerpo=0.5):
    """golpe de ala: ruido filtrado paso-bajo con ataque rapido + un 'thump' grave de aire empujado"""
    rng = np.random.default_rng(semilla)
    n = int(SR * dur)
    t = np.arange(n) / SR
    ruido = rng.standard_normal(n)
    a = np.exp(-2 * np.pi * corte / SR)            # paso-bajo de un polo, aplicado dos veces
    for _ in range(2):
        y = np.zeros(n)
        acc = 0.0
        for i in range(n):
            acc = a * acc + (1 - a) * ruido[i]
            y[i] = acc
        ruido = y
    env = (1 - np.exp(-t / 0.012)) * np.exp(-t / (dur * 0.28))
    thump = np.sin(2 * np.pi * (70 + 40 * np.exp(-t / 0.03)) * t) * np.exp(-t / 0.05)
    return ruido * env / (np.abs(ruido).max() + 1e-9) + cuerpo * thump


for i, (c, s) in enumerate([(900, 1), (1100, 2), (800, 3), (1000, 4)]):
    guardar(f'pisada_{i + 1}', aleteo(0.22, c, s))
guardar('aleteo', aleteo(0.32, 1200, 7, cuerpo=0.7))
guardar('aleteo_suave', aleteo(0.26, 700, 9, cuerpo=0.3))


def filtro(x, corte):
    a = np.exp(-2 * np.pi * corte / SR)
    y = np.zeros_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = a * acc + (1 - a) * x[i]
        y[i] = acc
    return y


def burbujas(dur, n, semilla, f0=350, f1=1400):
    """burbujas: pitidos cortos que suben de tono (cada burbuja resuena y se apaga)"""
    rng = np.random.default_rng(semilla)
    x = np.zeros(int(SR * dur))
    for _ in range(n):
        t0 = int(rng.uniform(0, dur - 0.08) * SR)
        f = rng.uniform(f0, f1)
        m = int(SR * rng.uniform(0.03, 0.08))
        t = np.arange(m) / SR
        x[t0:t0 + m] += np.sin(2 * np.pi * f * (1 + 6 * t) * t) * np.exp(-t / 0.018) * rng.uniform(0.4, 1)
    return x


def chorro(dur, semilla):
    """chorro de agua a presion: ruido de banda media con cuerpo que sube y se corta"""
    rng = np.random.default_rng(semilla)
    n = int(SR * dur)
    t = np.arange(n) / SR
    r = rng.standard_normal(n)
    banda = filtro(r, 3200) - filtro(r, 600)
    env = np.minimum(t / 0.05, 1) * np.exp(-np.maximum(t - dur * 0.55, 0) / 0.08)
    return banda * env * (1 + 0.3 * np.sin(2 * np.pi * 17 * t)) + 0.3 * burbujas(dur, 18, semilla + 1)


def salpicon(dur, semilla, grave=1.0):
    """salpicon / ola: golpe grave + rocio agudo que se apaga + burbujas"""
    rng = np.random.default_rng(semilla)
    n = int(SR * dur)
    t = np.arange(n) / SR
    r = rng.standard_normal(n)
    rocio = (r - filtro(r, 1500)) * np.exp(-t / (dur * 0.25)) * np.minimum(t / 0.004, 1)
    golpe = np.sin(2 * np.pi * (55 + 90 * np.exp(-t / 0.04)) * t) * np.exp(-t / 0.12) * grave
    return rocio * 0.8 + golpe + 0.35 * burbujas(dur, 25, semilla + 2)


guardar('burbujas', burbujas(1.2, 22, 11))
guardar('burbujas_carga', burbujas(1.4, 60, 12, 300, 900) * np.linspace(0.3, 1, int(SR * 1.4)))
guardar('chorro', chorro(0.9, 13))
guardar('salpicon', salpicon(0.9, 14))
guardar('ola', salpicon(1.6, 15, grave=1.6))

# -------------------------------------------------------------- eventos ----
P = 135 / 4.0 / 25.0                                 # periodo del aleteo tranquilo (s)
idle = [[round(0.55 + k * P, 3), 'aleteo_suave', -14.0] for k in range(4)]
ev = {
    'idle': idle + [[2.6, 'burbujas', -16.0]],
    'walk': [[0.1, 'pisada_1', -8.0], [0.6, 'pisada_2', -8.0]],
    'attack0': [[0.25, 'aleteo', -4.0], [0.8, 'latigazo', -6.0], [1.05, 'mordisco_fuerte', 3.0],
                [1.6, 'aleteo', -8.0], [2.2, 'aleteo_suave', -10.0]],
    'ataque_pisoton': [[0.35, 'aleteo', -4.0], [0.75, 'aleteo', -4.0], [1.2, 'latigazo', 0.0],
                       [1.3, 'salpicon', 4.0], [1.31, 'mordisco_real', -10.0], [1.9, 'aleteo_suave', -8.0]],
    'ataque_latido': [[0.2, 'aleteo', -6.0], [0.4, 'burbujas_carga', -6.0], [1.62, 'chorro', 4.0],
                      [2.4, 'aleteo_suave', -8.0]],
    'ataque_sobrecarga': [[0.1, 'aleteo', -4.0], [0.2, 'burbujas_carga', -4.0], [1.03, 'ola', 6.0],
                          [1.4, 'salpicon', -4.0], [2.2, 'aleteo', -6.0], [3.0, 'aleteo_suave', -8.0]],
    'impact': [[0.04, 'salpicon', -6.0], [0.1, 'aleteo', -5.0], [0.5, 'aleteo', -8.0], [0.88, 'sacudida', -4.0]],
    'victory': [[0.2, 'aleteo', -4.0], [0.5, 'aleteo', -4.0], [0.85, 'latigazo', -8.0], [2.2, 'burbujas', -6.0],
                [3.0, 'aleteo', -6.0], [3.5, 'aleteo', -6.0], [4.0, 'aleteo', -6.0], [4.5, 'salpicon', -4.0],
                [5.2, 'aleteo_suave', -8.0]],
    'defeat': [[0.5, 'aleteo', -8.0], [1.0, 'aleteo_suave', -10.0], [1.84, 'paso_suave', 0.0],
               [2.1, 'sacudida', -8.0], [2.6, 'pisada_3', -14.0], [3.2, 'burbujas', -14.0]],
    'idle_action': [[0.3, 'aleteo', -6.0], [0.6, 'burbujas_carga', -8.0], [1.45, 'salpicon', 0.0],
                    [2.2, 'aleteo', -8.0], [3.0, 'aleteo_suave', -10.0]],
}
json.dump(ev, open(os.path.join(DST, 'eventos.json'), 'w', encoding='utf-8'), indent=1)

# ---------------------------------------------------------------- nombre ----
pn = os.path.join(PROPIAS, 'nombres.json')
nombres = json.load(open(pn, encoding='utf-8'))
nombres[NOMBRE] = VISIBLE
json.dump(nombres, open(pn, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('[pez] datos listos:', NOMBRE, len(os.listdir(DST)), 'sonidos')
