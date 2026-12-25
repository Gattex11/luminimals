"""MUSICA DEL MENU: "Luz de tarde" -> musica/calma.ogg. Lo-fi tranquilo, compuesto y sintetizado aqui de cero (sin muestras de nadie).
78 pulsos por minuto, re mayor, 40 compases (2:03). Todo se escribe en un bufer CIRCULAR (las colas del final caen sobre el
principio), asi que el bucle no tiene corte.
Uso: python3 herramientas/sonido/musica_calma.py   (desde la raiz; necesita ffmpeg)
"""
import os, subprocess
import numpy as np
from scipy.io import wavfile

SR = 44100
BPM = 78
P = 60 / BPM                               # un pulso
COMP = 40
N = int(round(COMP * 4 * P * SR))
rng = np.random.default_rng(11)
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
SWING = .10                                # las semicorcheas/corcheas pares, un poco tarde


def pista():
    return np.zeros((N, 2))


def pon(b, t, x, g=1., pan=0.):
    """escribe x en el segundo t (dando la vuelta); pan -1 izquierda, 1 derecha"""
    i = (int(t * SR) + np.arange(len(x))) % N
    a = (pan + 1) * np.pi / 4
    np.add.at(b, i, np.outer(x * g, [np.cos(a), np.sin(a)]) * 1.41)


def filtro(b, bajo=0., alto=0., orden=2):
    """paso bajo / paso alto circular, en frecuencia"""
    f = np.fft.rfftfreq(N, 1 / SR)
    h = np.ones(len(f))
    if bajo:
        h /= np.sqrt(1 + (f / bajo) ** (2 * orden))
    if alto:
        h *= np.sqrt(1 - 1 / (1 + (f / alto) ** (2 * orden)))
    return np.fft.irfft(np.fft.rfft(b, axis=0) * h[:, None], N, axis=0)


def sala(b, dur, brillo):
    n = int(dur * 1.6 * SR)
    t = np.arange(n) / SR
    ir = np.zeros((N, 2))
    ir[:n] = rng.standard_normal((n, 2)) * (np.exp(-6.9 * t / dur) * np.minimum(1, t / .02))[:, None]
    ir = filtro(ir, brillo, 220)
    ir /= np.sqrt((ir ** 2).sum(0))
    return np.fft.irfft(np.fft.rfft(b, axis=0) * np.fft.rfft(ir, axis=0), N, axis=0)


# ---- instrumentos
def piano(m, d, v):
    """piano electrico: fundamental calida + 'tine' que se apaga enseguida"""
    n = int((d + .5) * SR)
    t = np.arange(n) / SR
    f = hz(m)
    ind = v * (1.5 * np.exp(-t * 3.2) + .28)
    x = np.sin(2 * np.pi * f * t + ind * np.sin(2 * np.pi * f * t))
    x += .16 * v * np.sin(2 * np.pi * f * 7 * t) * np.exp(-t * 14)
    x += .25 * np.sin(2 * np.pi * f * 1.003 * t)
    return x * np.minimum(1, t / .006) * np.exp(-t * (.75 + f / 1100)) * np.minimum(1, np.maximum(0, (d + .5 - t) / .5)) * v


def campana(m, v):
    """kalimba / caja de musica"""
    t = np.arange(int(1.9 * SR)) / SR
    f = hz(m)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * 3.4) + .30 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 11) + .12 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 26)
    return x * np.minimum(1, t / .003) * v * np.minimum(1, (1.9 - t) / .1)


def bajo(m, d):
    t = np.arange(int((d + .08) * SR)) / SR
    f = hz(m)
    x = np.sin(2 * np.pi * f * t) + .28 * np.sin(4 * np.pi * f * t) * np.exp(-t * 5) + .10 * np.sin(6 * np.pi * f * t) * np.exp(-t * 9)
    return np.tanh(x * 1.2) * np.minimum(1, t / .012) * np.exp(-t * .7) * np.minimum(1, np.maximum(0, (d + .08 - t) / .08))


def colchon(m, d):
    t = np.arange(int((d + 1.6) * SR)) / SR
    x = sum(np.sin(2 * np.pi * hz(m) * k * (1 + e) * t + rng.random() * 6) / k ** 1.7 for k in (1, 2, 3, 4) for e in (-.0022, .0019))
    return x * np.minimum(1, t / 1.3) * np.minimum(1, np.maximum(0, (d + 1.6 - t) / 1.6))


def bombo():
    t = np.arange(int(.32 * SR)) / SR
    return np.sin(2 * np.pi * np.cumsum(48 + 70 * np.exp(-t * 34)) / SR) * np.exp(-t * 11) * np.minimum(1, t / .002)


def ruido(d, a, b, cae):
    n = int(d * SR)
    f = np.fft.rfftfreq(n, 1 / SR)
    x = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * ((f > a) & (f < b)), n)
    t = np.arange(n) / SR
    return x / x.std() * np.exp(-t * cae) * np.minimum(1, t / .001)


def caja():
    t = np.arange(int(.24 * SR)) / SR
    return .20 * ruido(.24, 700, 5200, 19) + .45 * np.sin(2 * np.pi * 188 * t) * np.exp(-t * 24)


# ---- la cancion: cada compas, su acorde (bajo, notas)
D9, B9, G9, A13 = (38, [54, 57, 61, 64]), (35, [54, 57, 61, 62]), (43, [54, 57, 59, 62]), (33, [55, 59, 62, 66])
E9, F7, GM, DA = (40, [55, 59, 62, 66]), (42, [57, 61, 64, 66]), (43, [55, 58, 62, 64]), (38, [57, 61, 64, 66])
A = [D9, B9, G9, A13]
B = [E9, A13, F7, B9, G9, GM, DA, A13]
ACORDES = A + A * 2 + A * 2 + B + A + A * 2          # intro 4 | A 8 | melodia 8 | puente 8 | respiro 4 | final 8
# melodia: (pulso dentro de los 4 compases, nota)
M1 = [(0, 78), (1.5, 76), (2, 74), (3.5, 69), (4, 71), (6, 74), (7.5, 76), (8, 78), (9, 81), (10.5, 78), (12, 76), (14, 74), (15, 71)]
M2 = [(0, 78), (1.5, 76), (2, 74), (3, 76), (4, 78), (6, 81), (8, 83), (9.5, 81), (10, 78), (11.5, 74), (12, 76), (13.5, 74)]
MB = [(0, 79), (2, 78), (3, 76), (4, 74), (6, 71), (8, 73), (10, 76), (12, 78), (13.5, 76), (14, 74),
      (16, 74), (17.5, 78), (18, 81), (20, 82), (22, 79), (24, 78), (26, 76), (27, 73), (28, 74)]

pia, cam, baj, col, bat, hat = (pista() for _ in range(6))


def cuando(c, p):
    """compas y pulso -> segundos, con el balanceo en las corcheas de fuera y un pelo de mano humana"""
    fuera = SWING if abs(p % 1 - .5) < .01 else 0
    return (c * 4 + p + fuera) * P + rng.uniform(-.006, .006)


for c, (b, notas) in enumerate(ACORDES):
    suave = c < 4 or 28 <= c < 32
    golpes = [(0, 2.4, 1.)] if suave else [(0, 1.4, 1.), (1.5, .8, .62), (2.5 if c % 2 else 3.5, .9, .7)]
    for p, d, v in golpes:
        for i, m in enumerate(notas):
            pon(pia, cuando(c, p) + i * (.028 if p == 0 else .008), piano(m, d * P + .5, v * rng.uniform(.52, .64)), .20, -.35 + .22 * i)
    for i, m in enumerate(notas[:3]):
        pon(col, c * 4 * P, colchon(m, 4 * P), .022, (-.7, .7, 0)[i])
    if c >= 4:
        if suave:
            pon(baj, cuando(c, 0), bajo(b, 3.2 * P), .27)
        else:
            sube = {0: 7, 1: 12}[c % 2]
            for p, m, d in [(0, b, 1.35), (1.5, b, .45), (2.5, b + sube, .5), (3, b, .8)]:
                pon(baj, cuando(c, p), bajo(m, d * P), .30 if p == 0 else .24)
        if not suave:
            for p, g in [(0, 1.), (1.5, .5), (2.5 if c % 2 else 2, .85)]:
                pon(bat, cuando(c, p), bombo(), .50 * g)
            for p in (1, 3):
                pon(bat, cuando(c, p) + .012, caja(), .30)
            for k in range(8):
                pon(hat, cuando(c, k / 2), ruido(.07, 6500, 12000, 70 if k != 7 else 34), (.030 if k % 2 else .018) * rng.uniform(.8, 1.15), .25)
for c0, mel, g in [(12, M1, 1.), (16, M2, 1.), (20, MB, .95), (28, M1[:5], .7), (32, M1, .9), (36, M2, .95)]:
    for p, m in mel:
        pon(cam, cuando(c0, p) + .01, campana(m, rng.uniform(.8, 1.)), .15 * g, .12)
        if c0 in (16, 36) and p % 4 == 0:
            pon(cam, cuando(c0, p) + .02, campana(m - 12, .6), .10 * g, -.3)

# ---- mezcla
eco = np.zeros_like(cam)
for k in range(1, 5):                                  # eco de corchea con puntillo, de lado a lado
    e = np.roll(cam, int(k * .75 * P * SR), axis=0) * .42 ** k
    eco += e if k % 2 else e[:, ::-1]
eco = filtro(eco, 2600)
t = np.arange(N) / SR
trem = 1 + .13 * np.sin(2 * np.pi * round(4.1 * N / SR) / N * SR * t)[:, None] * np.array([1, -1])
pia = filtro(pia, 2600, 110) * trem
cam = filtro(cam, 5200)
col = filtro(col, 1500, 160)
baj = filtro(baj, 700)
bat = filtro(bat, 5200, 32)
aire = .55 * pia + .9 * cam + .8 * eco + .5 * col + .10 * bat
mez = 1.1 * pia + 1.25 * cam + 1.3 * eco + col + .60 * baj + .85 * bat + 1.3 * hat + .30 * sala(aire, 2.2, 3600)
# cinta: vaiven lentisimo del tono (ciclos enteros en la cancion: tambien da la vuelta sin corte) y polvo de vinilo
va = .0011 * np.sin(2 * np.pi * round(.55 * N / SR) * np.arange(N) / N) + .00012 * np.sin(2 * np.pi * round(6.3 * N / SR) * np.arange(N) / N)
q = np.arange(N) + va * SR
i0 = np.floor(q).astype(int)
k = (q - i0)[:, None]
mez = mez[i0 % N] * (1 - k) + mez[(i0 + 1) % N] * k
polvo = pista()
for _ in range(int(N / SR * 5)):
    pon(polvo, rng.random() * N / SR, ruido(.006, 1500, 9000, 700), .012 * rng.random() ** 2 * 1.2, rng.uniform(-.8, .8))
soplo = filtro(rng.standard_normal((N, 2)), 5000, 500) * .0022
mez = filtro(mez, 9500, 30, 1) + polvo + soplo
mez = np.tanh(mez / np.percentile(abs(mez), 99.9) * .85)
mez *= .80 / abs(mez).max()
wavfile.write('/tmp/calma.wav', SR, (mez * 32767).astype(np.int16))
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', '/tmp/calma.wav', '-c:a', 'libvorbis', '-q:a', '5', '-metadata', 'title=Luz de tarde',
                '-metadata', 'artist=Luminimals', 'musica/calma.ogg'], check=True)
print('musica/calma.ogg', round(N / SR, 1), 's', os.path.getsize('musica/calma.ogg') // 1024, 'KB')
for n, x in (('piano', pia), ('campana', cam), ('eco', eco), ('colchon', col), ('bajo', baj), ('bateria', bat), ('platos', hat), ('MEZCLA', mez)):
    print('%-9s rms %.4f pico %.3f' % (n, np.sqrt((x ** 2).mean()), abs(x).max()))
print('salto en el bucle: %.4f (normal entre muestras: %.4f)' % (abs(mez[0] - mez[-1]).max(), abs(np.diff(mez, axis=0)).max()))
