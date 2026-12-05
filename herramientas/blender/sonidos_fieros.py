"""SONIDOS FIEROS para una evolucion (diseno de sonido a partir de los sonidos del Pup):
cada familia de sonido se baja de tono y se le da cuerpo (octava inferior), garganta (distorsion
suave), peso (graves) y algo de sala (eco corto). Mismos nombres de archivo -> encajan con los
eventos de cada animacion.

Uso: python sonidos_fieros.py <carpeta .sonidos>      (guarda los originales en originales_pup/)
"""
import sys, os, shutil, wave
import numpy as np
from scipy.signal import resample_poly, butter, sosfilt

DIR = sys.argv[1]
EXTRA = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0      # semitonos extra hacia abajo (evoluciones mayores)
ORIG = os.path.join(DIR, 'originales_pup')
os.makedirs(ORIG, exist_ok=True)
SR = 44100
rng = np.random.default_rng(3)


def leer(p):
    w = wave.open(p)
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    return x.reshape(-1, w.getnchannels()).mean(1)


def guardar(p, x, pico=0.89):
    x = x / max(np.abs(x).max(), 1e-6) * min(pico, 0.89)          # mismo pico que el original
    w = wave.open(p, 'w'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((x * 32767).astype(np.int16).tobytes()); w.close()


def tono(x, semitonos):
    """baja/sube el tono remuestreando (mas grave = mas largo, como una garganta mas grande)"""
    f = 2 ** (-semitonos / 12)               # semitonos negativos -> f > 1 -> mas largo y grave
    up = int(round(f * 100))
    return resample_poly(x, up, 100).astype(np.float32)


def filtro(x, tipo, fc, orden=4):
    return sosfilt(butter(orden, fc, tipo, fs=SR, output='sos'), x).astype(np.float32)


def sala(x, seg=0.32, mezcla=0.14):
    n = int(seg * SR)
    ir = rng.standard_normal(n).astype(np.float32) * np.exp(-np.linspace(0, 6, n)).astype(np.float32)
    ir = filtro(ir, 'lowpass', 3500)
    y = np.convolve(x, ir)[:len(x) + n // 2]
    y = y / max(np.abs(y).max(), 1e-6) * np.abs(x).max()
    out = np.zeros(len(y), np.float32); out[:len(x)] = x
    return out * (1 - mezcla) + y * mezcla


def bestia(x, semis, distor, sub, grave, eco):
    """voz de monstruo: tono abajo + octava inferior + garganta + graves + sala"""
    y = tono(x, semis)
    if sub > 0:
        o = tono(x, semis - 12)[:len(y)]                 # la octava de abajo NO alarga el sonido
        o = filtro(o, 'lowpass', 900)
        n_ = min(len(o), int(0.05 * SR))
        o[-n_:] *= np.linspace(1, 0, n_)
        y = y.copy(); y[:len(o)] += sub * o / max(np.abs(o).max(), 1e-6) * np.abs(y).max()
    if distor > 0:
        y = np.tanh(y / max(np.abs(y).max(), 1e-6) * (1 + 4 * distor)) / np.tanh(1 + 4 * distor)
    if grave > 0:
        y = y + grave * filtro(y, 'lowpass', 220, 2)
    y = filtro(y, 'lowpass', 5200, 2)                   # quita el brillo de "perrito"
    y = filtro(y, 'highpass', 35, 2)
    if eco > 0:
        y = sala(y, mezcla=eco)
    n = min(len(y), int(0.015 * SR))
    y[-n:] *= np.linspace(1, 0, n)                      # sin chasquido al final
    return y


RECETAS = {
    # voz
    'ladrido': (-8, 0.55, 0.45, 0.6, 0.16), 'ladrido2': (-8, 0.55, 0.45, 0.6, 0.16),
    'ladrido_seedance': (-8, 0.55, 0.45, 0.6, 0.16), 'rugido_corto': (-6, 0.6, 0.5, 0.7, 0.16),
    'grunido': (-6, 0.6, 0.5, 0.7, 0.1), 'grunido_ataque': (-6, 0.65, 0.5, 0.7, 0.1),
    'grunido_corto': (-6, 0.6, 0.5, 0.7, 0.1),
    'gimoteo': (-7, 0.35, 0.35, 0.5, 0.1), 'quejido': (-7, 0.4, 0.4, 0.5, 0.12),
    'jadeo': (-5, 0.25, 0.25, 0.4, 0.06), 'jadeo_idle': (-5, 0.25, 0.25, 0.4, 0.06),
    'eh_idle': (-6, 0.35, 0.35, 0.5, 0.08), 'olfateo': (-5, 0.2, 0.2, 0.4, 0.05), 'olfateo_idle': (-5, 0.2, 0.2, 0.4, 0.05),
    # cuerpo
    'pisada_1': (-5, 0.15, 0.3, 1.0, 0.0), 'pisada_2': (-5, 0.15, 0.3, 1.0, 0.0), 'pisada_3': (-5, 0.15, 0.3, 1.0, 0.0),
    'pisada_4': (-5, 0.15, 0.3, 1.0, 0.0), 'paso': (-5, 0.15, 0.3, 1.0, 0.0), 'paso_suave': (-5, 0.15, 0.3, 1.0, 0.0),
    'mordisco': (-3, 0.3, 0.3, 0.8, 0.04), 'mordisco_fuerte': (-3, 0.3, 0.3, 0.8, 0.04), 'mordisco_real': (-3, 0.3, 0.3, 0.8, 0.04),
    'sacudida': (-3, 0.1, 0.2, 0.5, 0.0), 'sacudida_idle': (-3, 0.1, 0.2, 0.5, 0.0), 'pataleo_aire': (-3, 0.1, 0.2, 0.5, 0.0),
    # electricidad: solo algo mas grave
    'carga_electrica': (-2, 0.0, 0.0, 0.3, 0.0), 'carga_idle': (-2, 0.0, 0.0, 0.3, 0.0), 'chispa_idle': (-2, 0.0, 0.0, 0.2, 0.0),
    'chispazo': (-2, 0.0, 0.0, 0.3, 0.0), 'chispazo_suave': (-2, 0.0, 0.0, 0.3, 0.0), 'descarga_idle': (-2, 0.0, 0.0, 0.3, 0.0),
    'latigazo': (-2, 0.0, 0.0, 0.3, 0.0), 'cortocircuito_1': (-2, 0.0, 0.0, 0.2, 0.0), 'cortocircuito_2': (-2, 0.0, 0.0, 0.2, 0.0),
    'cortocircuito_3': (-2, 0.0, 0.0, 0.2, 0.0), 'cortocircuito_4': (-2, 0.0, 0.0, 0.2, 0.0),
}
for nombre, rec in RECETAS.items():
    p = os.path.join(DIR, nombre + '.wav')
    o = os.path.join(ORIG, nombre + '.wav')
    if not os.path.exists(o):
        if not os.path.exists(p):
            continue
        shutil.copy2(p, o)                       # el original del Pup, a salvo
    x = leer(o)
    rec = (rec[0] - EXTRA * (1 if rec[1] > 0.1 else 0.5),) + tuple(rec[1:])
    y = bestia(x, *rec)
    guardar(p, y, float(np.abs(x).max()))
    print('[sonidos] %-18s %.2fs -> %.2fs' % (nombre, len(x) / SR, len(y) / SR))
