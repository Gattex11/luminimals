"""Sonidos ORIGINALES de CUCHILLAS (las alas-cuchilla de los Skylance), sintetizados desde cero.

Una hoja de metal fina suena por sus MODOS de vibracion: frecuencias agudas, inarmonicas y con una cola larga.
Cada sonido es una forma distinta de EXCITAR ese banco de modos (y un poco de aire):
  cuchillas_desenvaina  "shiiing": roce que sube de tono al desplegar las alas + la hoja que se queda vibrando
  cuchillas_silbido     la hoja cortando el aire (soplido que barre de grave a agudo y vuelve) con un hilo metalico
  cuchillas_tajo        el golpe: chasquido seco, desgarro corto y la hoja zumbando despues
  cuchillas_rasca       metal contra metal: micro-enganches (stick-slip) cada vez mas rapidos -> chirrido
Y su entrada en el eventos.json de la animacion ataque_cuchillas (golpe a 0.88 s); el resto del json no se toca.

Uso: python sfx_cuchillas.py <carpeta <skylance>.sonidos> [afinacion]
  afinacion: cuanto mas pequena la criatura, mas fina la hoja -> mas aguda (Pup 1.25, Colt 1.12, Max 1.0)
"""
import sys, os, json, wave
import numpy as np
from scipy import signal

SR = 44100
rng = np.random.default_rng(23)

# modos de la hoja (Hz): pares casi iguales que baten -> brillo que "tiembla" como una hoja de verdad
MODOS = [(1874, 0.9), (1881, 0.9), (2731, 0.75), (3962, 0.6), (3971, 0.6), (5214, 0.45), (6638, 0.35),
         (8125, 0.25), (9840, 0.18)]                     # (frecuencia, t60 en s)


def n_of(d):
    return int(SR * d)


def t_axis(d):
    return np.arange(n_of(d)) / SR


def modal(x, ganancias=None, t60=1.0, afina=1.0):
    """excita el banco de modos con x (cada modo: resonador de 2 polos con su caida)"""
    y = np.zeros(len(x))
    for k, (f, t) in enumerate(MODOS):
        g = 1.0 if ganancias is None else ganancias[k]
        r = np.exp(-6.91 / (t * t60 * SR))
        w = 2 * np.pi * f * afina / SR
        y += g * signal.lfilter([1 - r], [1, -2 * r * np.cos(w), r * r], x)
    return y


def banda(x, f0, f1, orden=2):
    b, a = signal.butter(orden, [f0 / (SR / 2), min(f1 / (SR / 2), 0.99)], 'band')
    return signal.lfilter(b, a, x)


def paso_alto(x, f, orden=2):
    b, a = signal.butter(orden, f / (SR / 2), 'high')
    return signal.lfilter(b, a, x)


def paso_bajo(x, f, orden=2):
    b, a = signal.butter(orden, f / (SR / 2), 'low')
    return signal.lfilter(b, a, x)


def barrido(x, centros, q=1.4, trozo=256):
    """filtro paso banda que se mueve: centros = curva (una por muestra); por trozos con estado continuo"""
    y = np.zeros(len(x))
    zi = None
    for i in range(0, len(x), trozo):
        c = float(np.mean(centros[i:i + trozo]))
        bw = c / q
        b, a = signal.butter(2, [max(c - bw / 2, 40) / (SR / 2), min(c + bw / 2, SR * 0.45) / (SR / 2)], 'band')
        if zi is None or len(zi) != max(len(a), len(b)) - 1:
            zi = signal.lfilter_zi(b, a) * 0
        y[i:i + trozo], zi = signal.lfilter(b, a, x[i:i + trozo], zi=zi)
    return y


def curva(pts, d):
    t = t_axis(d)
    return np.interp(t, [p[0] for p in pts], [p[1] for p in pts])


def sala(x, mojado=0.12, t60=0.35):
    n = n_of(t60)
    ir = rng.standard_normal(n) * np.exp(-6.9 * np.arange(n) / n)
    ir = paso_bajo(ir, 5000)
    ir /= np.sqrt(np.sum(ir ** 2))
    y = np.zeros(len(x) + n)
    y[:len(x) + n - 1] = signal.fftconvolve(x, ir)
    out = np.zeros(len(x) + n)
    out[:len(x)] = x
    return out + mojado * y


def final(x, pico=0.89):
    x = np.tanh(1.3 * x / (np.max(np.abs(x)) or 1)) / np.tanh(1.3)
    x[-n_of(0.01):] *= np.linspace(1, 0, n_of(0.01))
    return x / (np.max(np.abs(x)) or 1) * pico


# ------------------------------------------------------------------ sonidos ----
def desenvaina(d=1.0):
    """SHIIING: roce de 0.3 s que sube de tono y abre la hoja, que se queda vibrando"""
    t = t_axis(d)
    roce = rng.standard_normal(len(t))
    # micro-enganches del roce: la amplitud tiembla rapido (grano)
    grano = 0.6 + 0.4 * np.abs(signal.lfilter([1], [1, -0.97], rng.standard_normal(len(t)))) / 8
    env = curva([(0, 0), (0.03, 0.5), (0.2, 1.0), (0.3, 0.9), (0.36, 0.0), (d, 0)], d)
    roce = barrido(roce * grano * env, curva([(0, 2600), (0.3, 7200), (d, 7200)], d), q=2.5)
    canta = modal(paso_alto(roce, 1500), t60=1.0)
    brillo = np.sin(2 * np.pi * np.cumsum(curva([(0, 5200), (0.3, 6900), (d, 6950)], d)) / SR)
    brillo *= curva([(0, 0), (0.25, 0.15), (0.35, 0.25), (d, 0)], d) ** 1.5
    return final(sala(0.55 * roce / np.max(np.abs(roce)) + 1.0 * canta / np.max(np.abs(canta)) + brillo))


def silbido(d=0.5):
    """FSSSHH: la hoja corta el aire; el soplido barre de grave a agudo y vuelve (pasa por delante)"""
    t = t_axis(d)
    aire = rng.standard_normal(len(t))
    aire = signal.lfilter([1], [1, -0.6], aire)                    # algo mas oscuro que el blanco
    env = curva([(0, 0), (0.22, 0.55), (0.29, 1.0), (0.36, 0.45), (d, 0)], d) ** 1.6
    sopla = barrido(aire * env, curva([(0, 500), (0.29, 2600), (d, 800)], d), q=1.3)
    hilo = np.sin(2 * np.pi * np.cumsum(curva([(0, 4300), (0.29, 6400), (d, 5200)], d)) / SR)
    hilo *= env * 0.16
    return final(sala(sopla / np.max(np.abs(sopla)) + hilo, mojado=0.08))


def tajo(d=0.9):
    """SHK!: chasquido seco + desgarro corto + la hoja zumbando + un golpe sordo de cuerpo"""
    t = t_axis(d)
    clic = np.zeros(len(t))
    clic[:n_of(0.003)] = rng.standard_normal(n_of(0.003)) * np.linspace(1, 0, n_of(0.003))
    rafaga = paso_alto(rng.standard_normal(len(t)), 3000) * np.exp(-t / 0.018)
    # desgarro: ruido troceado por un tren de pulsos irregular (~90 Hz) durante 0.12 s
    tren = (np.sin(2 * np.pi * np.cumsum(90 + 25 * rng.standard_normal(len(t))) / SR) > 0.6).astype(float)
    rasgo = banda(rng.standard_normal(len(t)) * tren, 1500, 9000) * curva([(0, 0), (0.01, 1), (0.12, 0.6), (0.16, 0), (d, 0)], d)
    canta = modal(clic * 8 + rafaga * 0.5, ganancias=[1.2, 1.2, 1.0, 0.9, 0.9, 0.7, 0.6, 0.5, 0.4], t60=0.8)
    sordo = np.sin(2 * np.pi * 120 * t) * np.exp(-t / 0.05)
    x = (1.2 * clic + 0.8 * rafaga / np.max(np.abs(rafaga)) + 0.55 * rasgo / np.max(np.abs(rasgo))
         + 1.0 * canta / np.max(np.abs(canta)) + 0.45 * sordo)
    return final(sala(x, mojado=0.14))


def rasca(d=0.6):
    """KRRRIII: la cuchilla rasca la armadura del rival; enganches cada vez mas rapidos (chirrido)"""
    t = t_axis(d)
    ritmo = curva([(0, 170), (0.25, 330), (0.45, 430), (d, 380)], d)
    fase = np.cumsum(ritmo * (1 + 0.18 * rng.standard_normal(len(t)))) / SR
    pulsos = np.diff(np.floor(fase), prepend=0.0) * (0.6 + 0.4 * rng.random(len(t)))
    env = curva([(0, 0), (0.03, 0.8), (0.3, 1.0), (0.48, 0.7), (d, 0)], d)
    chirria = modal(pulsos * env, ganancias=[0.3, 0.3, 0.5, 0.8, 0.8, 1.0, 1.0, 0.8, 0.6], t60=0.35, afina=1.04)
    arena = banda(rng.standard_normal(len(t)), 3500, 9000) * signal.lfilter([1], [1, -0.995], pulsos) * env
    x = 1.0 * chirria / np.max(np.abs(chirria)) + 0.5 * arena / (np.max(np.abs(arena)) or 1)
    return final(sala(x, mojado=0.1))


def afinar(x, k):
    """sube el tono k veces (y acorta el sonido lo mismo): remuestreo"""
    if abs(k - 1) < 1e-3:
        return x
    return signal.resample_poly(x, 100, int(round(100 * k)))


def guardar(ruta, x):
    with wave.open(ruta, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())


if __name__ == '__main__':
    out = sys.argv[1]
    k = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    os.makedirs(out, exist_ok=True)
    for nombre, fn in (('cuchillas_desenvaina', desenvaina), ('cuchillas_silbido', silbido),
                       ('cuchillas_tajo', tajo), ('cuchillas_rasca', rasca)):
        x = afinar(fn(), k)
        guardar(os.path.join(out, nombre + '.wav'), x)
        print('%-22s %.2f s' % (nombre, len(x) / SR))
    jf = os.path.join(out, 'eventos.json')
    eventos = {}
    if os.path.exists(jf):
        with open(jf, encoding='utf-8') as f:
            eventos = json.load(f)
    eventos.update({   # instantes en la animacion ataque_cuchillas (golpe a 0.88 s), volumen en dB
        'ataque_cuchillas': [
            [0.06, 'cuchillas_desenvaina', -5.0],     # despliega las alas-cuchilla
            [0.42, 'cuchillas_silbido', -2.0],        # sale disparado girando
            [0.86, 'cuchillas_tajo', 0.0],            # raja al pasar
            [0.9, 'cuchillas_rasca', -4.0],           # y le rasca la armadura
            [1.25, 'cuchillas_silbido', -11.0],       # pasa de largo
        ],
    })
    with open(jf, 'w', encoding='utf-8') as f:
        json.dump(eventos, f, indent=1)
    print('eventos.json')
