"""Efectos de sonido ORIGINALES del dino electrico, sintetizados desde cero.

Estilo: cortos, con pegada y legibles, a 22050 Hz mono (sabor de portatil).
Dragon electrico con alma de perro: grunidos, ladridos, mordisco, chispazos,
pasos, latigazos de aire, quejido, sacudida, jadeo y olfateo.

Uso: python sfx_dino_electrico.py <carpeta_salida>
Genera los .wav y un eventos.json que sincroniza cada sonido con su animacion.
"""
import sys, os, json, math, wave, struct, random
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perro_dragon as PD   # voces y cuerpo realistas (fuente-filtro)

SR = 44100        # voces realistas: necesitan los agudos (aire, dientes)
rng = np.random.default_rng(7)
random.seed(7)


# ------------------------------------------------------------ utilidades ----
def t_axis(dur):
    return np.arange(int(SR * dur)) / SR


def env(n, a=0.005, d=0.1, s=0.0, r=0.05, sustain_time=0.0):
    """ADSR en segundos -> array de n muestras"""
    out = np.zeros(n)
    ia, idd, iss, ir = (int(x * SR) for x in (a, d, sustain_time, r))
    i = 0
    seg = lambda k: min(k, n - i)
    k = seg(ia); out[i:i + k] = np.linspace(0, 1, ia)[:k]; i += k
    k = seg(idd); out[i:i + k] = np.linspace(1, s, idd)[:k] if idd else []; i += k
    k = seg(iss); out[i:i + k] = s; i += k
    k = seg(ir); out[i:i + k] = np.linspace(s, 0, ir)[:k] if ir else []; i += k
    return out


def biquad(x, kind, f, q=0.9):
    """filtro biquad (RBJ): 'lp', 'hp', 'bp'. f puede ser escalar o array (barrido)."""
    f = np.broadcast_to(np.asarray(f, dtype=float), x.shape)
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.0
    for i in range(len(x)):
        w = 2 * math.pi * min(f[i], SR * 0.45) / SR
        cw, sw = math.cos(w), math.sin(w)
        al = sw / (2 * q)
        if kind == 'lp':
            b0, b1, b2 = (1 - cw) / 2, 1 - cw, (1 - cw) / 2
        elif kind == 'hp':
            b0, b1, b2 = (1 + cw) / 2, -(1 + cw), (1 + cw) / 2
        else:
            b0, b1, b2 = al, 0.0, -al
        a0, a1, a2 = 1 + al, -2 * cw, 1 - al
        yy = (b0 * x[i] + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0
        x2, x1, y2, y1 = x1, x[i], y1, yy
        y[i] = yy
    return y


def osc(freq, dur, shape='saw'):
    f = np.broadcast_to(np.asarray(freq, dtype=float), (int(SR * dur),))
    ph = np.cumsum(f) / SR
    if shape == 'saw':
        return 2 * (ph % 1.0) - 1
    if shape == 'square':
        return np.sign(np.sin(2 * math.pi * ph))
    if shape == 'tri':
        return 2 * np.abs(2 * (ph % 1.0) - 1) - 1
    return np.sin(2 * math.pi * ph)


def noise(dur):
    return rng.uniform(-1, 1, int(SR * dur))


def soft(x, k=2.0):
    return np.tanh(x * k) / np.tanh(k)


def crush(x, bits=10, keep=2):
    """un toque retro: reduce bits y repite muestras"""
    q = 2 ** (bits - 1)
    x = np.round(x * q) / q
    return np.repeat(x[::keep], keep)[:len(x)]


def norm(x, peak=0.85):
    m = np.max(np.abs(x)) or 1.0
    return x / m * peak


def write(path, x, peak=0.85):
    x = norm(x, peak)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype('<i2').tobytes())


# ----------------------------------------------------------------- sonidos ----
def growl(dur=0.9, base=85):
    t = t_axis(dur)
    rough = 1 + 0.5 * np.sin(2 * math.pi * 28 * t) * (0.6 + 0.4 * np.sin(2 * math.pi * 3 * t))
    f = base * (1 + 0.08 * np.sin(2 * math.pi * 2.3 * t))
    v = osc(f, dur, 'saw') * rough + 0.6 * noise(dur) * rough
    v = biquad(v, 'bp', 420, 1.2) + 0.7 * biquad(v, 'lp', 300)
    return soft(v * env(len(t), 0.08, 0.2, 0.8, 0.25, dur - 0.55), 2.5)


def bark(pitch=1.0, dur=0.26):
    t = t_axis(dur)
    f = (620 - 330 * t / dur) * pitch
    v = osc(f, dur, 'saw') + 0.35 * noise(dur)
    form = 1300 * pitch - 500 * t / dur
    v = biquad(v, 'bp', form, 2.0) + 0.6 * biquad(v, 'bp', 700 * pitch, 2.5)
    e = env(len(t), 0.004, 0.06, 0.55, 0.12, 0.05)
    return soft(v * e, 3.0)


def bite():
    t = t_axis(0.22)
    click = noise(0.22) * env(len(t), 0.0005, 0.015, 0, 0)
    click = biquad(click, 'hp', 2500)
    thump = osc(140 * np.exp(-t * 18) + 50, 0.22, 'sine') * env(len(t), 0.002, 0.16, 0, 0.02)
    clack = osc(1800, 0.22, 'square') * env(len(t), 0.0005, 0.012, 0, 0) * 0.3
    return soft(click * 1.4 + thump + clack, 1.5)


def zap(dur=0.35, base=900, density=0.06):
    n = int(SR * dur)
    spikes = (rng.random(n) < density).astype(float) * rng.uniform(-1, 1, n)
    spikes = biquad(spikes, 'hp', 1800)
    buzz = osc(base + 300 * rng.standard_normal(n).cumsum() / 200, dur, 'square') * 0.35
    am = (rng.random(n // 220 + 1) > 0.35).repeat(220)[:n]
    v = (spikes * 2 + buzz) * am
    return crush(soft(v * env(n, 0.002, 0.05, 0.6, 0.12, dur - 0.18), 2.0), 9, 2)


def zap_charge(dur=0.55):
    t = t_axis(dur)
    f = 180 * (8 ** (t / dur))
    v = osc(f, dur, 'square') * 0.4 + osc(f * 1.5, dur, 'saw') * 0.25
    v = v * (0.5 + 0.5 * (rng.random(len(t)) > 0.15))
    v += zap(dur, 1400, 0.03) * (t / dur)
    return crush(v * env(len(t), 0.02, 0.0, 1.0, 0.04, dur - 0.06), 9, 2)


def step(heavy=1.0):
    t = t_axis(0.16)
    v = osc(70 * np.exp(-t * 10) + 40, 0.16, 'sine') * env(len(t), 0.001, 0.12, 0, 0.02)
    grit = biquad(noise(0.16), 'lp', 900) * env(len(t), 0.001, 0.05, 0, 0)
    return soft((v + grit * 0.5) * heavy, 1.6)


def whoosh(dur=0.32):
    t = t_axis(dur)
    sweep = 400 + 2600 * np.sin(math.pi * t / dur)
    v = biquad(noise(dur), 'bp', sweep, 1.4)
    return v * np.sin(math.pi * t / dur) ** 1.5


def whimper(dur=0.38):
    t = t_axis(dur)
    f = 950 - 420 * (t / dur) + 30 * np.sin(2 * math.pi * 22 * t)
    v = osc(f, dur, 'tri') + 0.15 * noise(dur)
    v = biquad(v, 'bp', 1400, 1.5) + 0.5 * v
    return soft(v * env(len(t), 0.01, 0.05, 0.7, 0.15, dur - 0.21), 2.0)


def shake(dur=0.6):
    t = t_axis(dur)
    flap = np.clip(np.sin(2 * math.pi * 13 * t), 0, 1) ** 3
    v = biquad(noise(dur), 'bp', 900 + 500 * np.sin(2 * math.pi * 13 * t), 1.1) * flap
    jingle = zap(dur, 1200, 0.015) * 0.35
    return v * env(len(t), 0.02, 0.0, 1.0, 0.2, dur - 0.22) + jingle


def pant(slow=1.0):
    """un ciclo de jadeo: dentro-fuera (0.5 s; slow lo estira para el idle lento)"""
    out = np.zeros(int(SR * 0.5 * slow))
    for k, (start, pitch) in enumerate(((0.0, 1.0), (0.24 * slow, 0.85))):
        d = 0.16
        t = t_axis(d)
        v = biquad(noise(d), 'bp', 1600 * pitch, 2.2) + 0.4 * biquad(noise(d), 'bp', 900 * pitch, 3)
        v += 0.25 * osc(300 * pitch, d, 'saw') * 0.3
        v *= np.sin(math.pi * t / d) ** 2
        i = int(start * SR)
        out[i:i + len(v)] += v
    return out


def sniff():
    out = np.zeros(int(SR * 0.42))
    for k in range(3):
        d = 0.07
        t = t_axis(d)
        v = biquad(noise(d), 'hp', 2500) * np.sin(math.pi * t / d)
        i = int(k * 0.13 * SR)
        out[i:i + len(v)] += v * (1 - 0.15 * k)
    return out


# ----------------------------------------------------------------- generar ----
def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    sounds = {
        # voces: perro (motor fuente-filtro) + capa de dragon real (Freesound CC0)
        'grunido': PD.h_grunido(), 'grunido_corto': PD.h_grunido_corto(),
        'rugido_corto': PD.h_rugido_corto(),
        'ladrido': PD.h_ladrido(1.0), 'ladrido2': PD.h_ladrido(1.15, 0.19, 0.18, '10_dino_hiss_roar_00'),
        'quejido': PD.h_quejido(), 'gimoteo': PD.gimoteo(),
        'jadeo': PD.h_jadeo(), 'olfateo': PD.olfateo(),
        'jadeo_idle': PD.h_jadeo(1.35), 'olfateo_idle': PD.olfateo(),
        # idle: se carga de rayos, descarga sin querer, '¿eh?' y se sacude
        'carga_idle': zap_charge(1.7), 'chispa_idle': zap(0.18, 1500, 0.04),
        'descarga_idle': zap(0.45, 800, 0.09), 'eh_idle': PD.h_quejido(0.28),
        'sacudida_idle': PD.sacudida(0.65),
        # cuerpo
        'mordisco': PD.mordisco(), 'paso': PD.paso(1.0), 'paso_suave': PD.paso(0.6),
        'sacudida': PD.sacudida() + 0.3 * np.pad(zap(0.6, 1200, 0.015), (0, int(SR * 0.3))),
        # electricidad y aire (fantasia: se quedan sintetizados)
        'chispazo': zap(), 'chispazo_suave': zap(0.22, 1300, 0.03),
        'carga_electrica': zap_charge(), 'latigazo': whoosh(),
    }
    for name, x in sounds.items():
        suave = {'jadeo_idle': 0.28, 'olfateo_idle': 0.32, 'carga_idle': 0.30, 'chispa_idle': 0.30,
                 'descarga_idle': 0.55, 'eh_idle': 0.32, 'sacudida_idle': 0.35}   # idle bajito
        write(os.path.join(out_dir, name + '.wav'), x, suave.get(name, 0.85))
    s = 1 / 25.0     # segundos por frame (las animaciones van a 25 fps)
    events = {
        'idle': [[0.0, 'jadeo_idle'], [1.5 * 1.35, 'jadeo_idle'], [64 * s * 1.35, 'olfateo_idle'], [76 * s * 1.35, 'olfateo_idle'],
                 [108 * s * 1.35, 'chispa_idle'], [118 * s * 1.35, 'chispa_idle'], [122 * s * 1.35, 'carga_idle'],
                 [128 * s * 1.35, 'chispa_idle'], [141 * s * 1.35, 'descarga_idle'], [149 * s * 1.35, 'eh_idle'],
                 [165 * s * 1.35, 'sacudida_idle'], [184 * s * 1.35, 'jadeo_idle']],  # idle suave y lento (x1.35)
        'walk': [[0.0, 'paso'], [6 * s, 'paso_suave'], [12 * s, 'paso'], [18 * s, 'paso_suave'], [0.0, 'jadeo']],
        # grunido con la boca casi cerrada (f 2-14), GRAH con la boca abierta (15-20), CHAK al cerrar (21)
        'attack0': [[2 * s, 'grunido'], [10 * s, 'carga_electrica'], [15 * s, 'rugido_corto'], [15 * s, 'latigazo'], [21 * s, 'mordisco'],
                    [21 * s, 'chispazo'], [24 * s, 'sacudida'], [25 * s, 'paso']],
        'impact': [[1 * s, 'quejido'], [2 * s, 'chispazo_suave'], [22 * s, 'sacudida'], [40 * s, 'paso_suave']],
        'victory': [[4 * s, 'paso_suave'], [20 * s, 'ladrido'], [25 * s, 'chispazo_suave'], [30 * s, 'ladrido2'],
                    [54 * s, 'paso_suave'], [62 * s, 'paso_suave'], [70 * s, 'paso']],
    }
    for v in events.values():
        v.sort()
    with open(os.path.join(out_dir, 'eventos.json'), 'w', encoding='utf-8') as f:
        json.dump({k: [[round(t, 3), n] for t, n in v] for k, v in events.items()}, f, indent=1, ensure_ascii=False)
    # --- rayos del idle (lo lee el visor): brillo de las venas, chispas y estallido
    def tr(keys, b):
        if b <= keys[0][0]:
            return keys[0][1]
        for (b0, v0), (b1, v1) in zip(keys, keys[1:]):
            if b <= b1:
                u = (b - b0) / max(b1 - b0, 1e-6)
                return v0 + (v1 - v0) * u * u * (3 - 2 * u)
        return keys[-1][1]
    k = 1.35 / 25.0
    carga = [(0, 0), (106, 0), (136, 1), (140, 1), (142, 0), (200, 0)]
    golpe = [(0, 0), (139, 0), (141, 1), (146, 0.35), (153, 0), (200, 0)]
    brillo, chispas = [], []
    for i in range(0, 271):
        b = i / 1.35
        c, z = tr(carga, b), tr(golpe, b)
        parpadeo = 0.75 + 0.25 * math.sin(i * 2.7) * math.sin(i * 1.3)
        brillo.append([round(i / 25.0, 3), round(1 + 2.6 * c ** 1.5 * parpadeo + 6.0 * z, 3)])
        chispas.append([round(i / 25.0, 3), round(min(1.0, c ** 1.2 + z), 3)])
    # tinte azul de cuernos, pinchos y ojos: sube con la carga, maximo en la descarga y se apaga despacio
    apaga = [(0, 0), (106, 0), (136, 0.75), (141, 1), (150, 0.8), (168, 0), (200, 0)]
    tinte = [[round(i / 25.0, 3), round(tr(apaga, i / 1.35) * (0.85 + 0.15 * math.sin(i * 2.1)), 3)] for i in range(0, 271)]
    rayos = {'idle': {'brillo': brillo, 'chispas': chispas, 'tinte': tinte, 'estallido': [round(141 * k, 3)]}}
    rpath = out_dir[:-len('.sonidos')] + '.rayos.json' if out_dir.endswith('.sonidos') else os.path.join(out_dir, 'rayos.json')
    with open(rpath, 'w', encoding='utf-8') as fh:
        json.dump(rayos, fh)
    print('[sfx]', len(sounds), 'sonidos ->', out_dir, '| rayos ->', rpath)


if __name__ == '__main__':
    # tambien funciona con el Python de Blender: blender --background --python sfx_dino_electrico.py -- <salida>
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    main(argv[0])

