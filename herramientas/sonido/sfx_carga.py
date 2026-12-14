"""SONIDOS DE ANTICIPACION por TIPO DE GOLPE (sonidos ORIGINALES, sintetizados desde cero).

Cuando una criatura empieza un ataque, combate.gd hace sonar la CARGA de su tipo de golpe: algo que se va
preparando y crece hasta su climax, que cae JUSTO en el instante del golpe (ahi entra el impacto de
sfx_golpes.py). Asi el ataque del rival se OYE venir, no solo se ve. Todas duran DUR s y acaban en el
climax; para un ataque mas corto se empieza a mitad (play(DUR - tiempo_hasta_golpe)).
  cortante    una hoja que se afila: pasadas "shhk" cada vez mas rapidas sobre un siseo que sube
  cuchilla    la hoja se desenvaina: anillo metalico que crece y un barrido agudo que sube
  aplastante  coge impulso: retumbo grave que crece, tono de fondo que sube y crujidos de peso
  electrico   se carga: zumbido que sube de tono (condensador) y chispas cada vez mas seguidas
  acuatico    remolino: agua que gira cada vez mas rapido, borboteo que sube y burbujas
  mordisco    gruñido grave que crece y dientes que castañetean cada vez mas rapido
  punzante    se tensa: crujidos de tension y un tono fino que se estira hacia arriba
  fuego       inspira la llama: siseo que crece, rugido grave y brasas cada vez mas vivas
  hielo       escarcha: crujidos de hielo que se multiplican y un brillo cristalino que sube
  veneno      burbujeo espeso que se acelera y un siseo acido que crece
  sombra      la oscuridad se traga el aire: oleaje al reves, zumbido grave desafinado y latidos que se aceleran
  viento      se arremolina: soplido que barre hacia arriba y un silbido que crece
  tierra      el suelo empieza a temblar: retumbo que crece y gravilla que tiembla cada vez mas
Se guardan todas al mismo volumen (criaturas/golpes/carga_<tipo>.wav).

Uso: python sfx_carga.py [carpeta]   (por defecto criaturas/golpes)
"""
import sys, os
import numpy as np
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sfx_cuchillas as C
import sfx_golpes as G

SR = 44100
DUR = 2.4
rng = np.random.default_rng(41)
t = np.arange(int(SR * DUR)) / SR
u = t / DUR                                                     # 0 -> 1 (1 = el golpe)


def ruido():
    return rng.standard_normal(len(t))


def sube(p=2.0):
    return u ** p


def fase(f):
    return 2 * np.pi * np.cumsum(f) / SR


def pulsos(ritmo, largo=0.01, lo=500, hi=8000, jitter=0.15):
    """golpecitos de ruido con un ritmo (Hz) que puede cambiar con el tiempo"""
    ph = np.cumsum(ritmo * (1 + jitter * rng.standard_normal(len(t)))) / SR
    ini = np.flatnonzero(np.diff(np.floor(ph), prepend=0.0) > 0)
    x = np.zeros(len(t)); k = int(SR * largo)
    for i in ini:
        seg = x[i:i + k]
        seg += rng.uniform(0.4, 1) * rng.standard_normal(len(seg)) * np.linspace(1, 0, len(seg)) ** 2
    return G.banda(x, lo, hi)


def mezcla(*partes):
    out = np.zeros(len(t))
    for g, p in partes:
        out += g * p / (np.max(np.abs(p)) or 1)
    return out


def cortante():
    pasadas = np.zeros(len(t))
    ritmo = 1.2 + 7 * sube(2.2)
    ph = np.cumsum(ritmo) / SR
    for i in np.flatnonzero(np.diff(np.floor(ph), prepend=0.0) > 0):
        d = int(SR * min(0.16, 0.5 / ritmo[i]))
        seg = pasadas[i:i + d]
        tt = np.arange(len(seg)) / max(len(seg), 1)
        seg += np.sin(np.pi * tt) ** 2 * rng.standard_normal(len(seg))
    pasadas = C.barrido(pasadas, 2500 + 4000 * u, q=2.5)
    siseo = G.banda(ruido(), 3000, 10000) * sube(3)
    return mezcla((1.0, pasadas * (0.3 + 0.7 * sube(1.2))), (0.4, siseo))


def cuchilla():
    exc = G.banda(ruido(), 2000, 12000) * sube(2.5) * 0.02
    anillo = C.modal(exc, t60=0.6, afina=1.0)
    barre = np.sin(fase(2600 + 4600 * sube(1.8))) * sube(2.5)
    return mezcla((1.0, anillo), (0.35, barre), (0.3, G.banda(ruido(), 4000, 12000) * sube(4)))


def aplastante():
    retumbo = G.bajo(ruido(), 120) * sube(2)
    tono = np.sin(fase(38 + 40 * sube(1.5))) * sube(1.6)
    crujidos = pulsos(1 + 5 * sube(2), 0.03, 150, 1500)
    return mezcla((1.0, retumbo), (0.8, tono), (0.6, crujidos * sube(1.5)), (0.3, np.tanh(4 * tono) * sube(2)))


def electrico():
    f = 180 + 2400 * sube(1.7)
    zumbido = np.tanh(2.5 * signal.sawtooth(fase(f))) * sube(1.3)
    zumbido = G.banda(zumbido, 150, 9000)
    chispas = pulsos(3 + 40 * sube(2), 0.004, 2000, 14000, 0.5)
    return mezcla((0.8, zumbido), (0.7, chispas * sube(1.2)), (0.25, np.sin(fase(60 * np.ones(len(t)))) * sube(1)))


def acuatico():
    giro = 1 + 9 * sube(1.8)
    centro = (500 + 1800 * sube(1.5)) * (1 + 0.35 * np.sin(fase(giro)))
    remolino = C.barrido(ruido() * (0.15 + sube(1.5)), centro, q=2.0)
    burb = np.zeros(len(t))
    for _ in range(70):
        t0 = DUR * rng.random() ** 0.5; d = rng.uniform(0.02, 0.05); f0 = rng.uniform(400, 1400)
        tt = np.arange(int(SR * d)) / SR
        b = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 2 * tt / d)) / SR) * np.sin(np.pi * tt / d) ** 2
        i = int(SR * t0); seg = burb[i:i + len(b)]; seg += b[:len(seg)] * rng.uniform(0.3, 1)
    return mezcla((1.0, remolino), (0.45, burb))


def mordisco():
    gru = np.zeros(len(t))
    f0 = 70 + 30 * sube(1.5)
    pulsos_glotis = (np.sin(fase(f0)) > 0.85).astype(float) * (1 + 0.3 * ruido())
    gru = G.banda(pulsos_glotis, 120, 1800) * (0.3 + 0.7 * sube(1.3))
    dientes = pulsos(2 + 18 * sube(2.5), 0.003, 1500, 9000, 0.3)
    return mezcla((1.0, gru), (0.6, dientes * sube(1.5)))


def punzante():
    crujido = pulsos(4 + 25 * sube(2), 0.002, 300, 3500, 0.4)
    tension = np.sin(fase(700 + 3200 * sube(2.2))) * sube(3)
    return mezcla((0.8, crujido * (0.3 + 0.7 * sube(1.5))), (0.7, tension), (0.3, G.banda(ruido(), 5000, 12000) * sube(5)))


def fuego():
    siseo = C.barrido(ruido() * sube(2), 900 + 2500 * sube(1.5), q=1.0)
    ruge = G.bajo(ruido(), 220) * sube(2.2) * (1 + 0.4 * np.sin(fase(8 * np.ones(len(t)))))
    brasas = pulsos(5 + 60 * sube(2), 0.0015, 2500, 12000, 0.6)
    return mezcla((1.0, siseo), (0.8, ruge), (0.5, brasas * sube(1)))


def hielo():
    crujidos = pulsos(2 + 45 * sube(2.2), 0.0012, 1500, 10000, 0.6)
    brillo = sum(np.sin(fase((f + 900 * sube(2)) * np.ones(len(t)))) for f in (3100, 4630, 6210, 7940)) * sube(2.5)
    return mezcla((0.9, crujidos * (0.3 + 0.7 * sube(1))), (0.5, brillo), (0.2, G.banda(ruido(), 6000, 14000) * sube(4)))


def veneno():
    burb = np.zeros(len(t))
    for _ in range(90):
        t0 = DUR * rng.random() ** 0.6; d = rng.uniform(0.05, 0.1); f0 = rng.uniform(160, 380)
        tt = np.arange(int(SR * d)) / SR
        b = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 1.1 * tt / d)) / SR) * np.sin(np.pi * tt / d) ** 2
        i = int(SR * t0); seg = burb[i:i + len(b)]; seg += b[:len(seg)] * rng.uniform(0.3, 1)
    siseo = G.banda(ruido(), 4000, 11000) * sube(3)
    return mezcla((1.0, burb * (0.4 + 0.6 * sube(1))), (0.35, siseo), (0.3, G.bajo(ruido(), 300) * sube(2)))


def sombra():
    swell = C.barrido(ruido(), 200 + 1800 * sube(3), q=0.7) * sube(3.5)    # se abre como una ola al reves
    dron = (np.sin(fase(55 * np.ones(len(t)))) + np.sin(fase(58.5 * np.ones(len(t))))) * (0.3 + 0.7 * sube(1.5))
    dron = dron + 0.5 * G.banda(np.tanh(5 * dron), 150, 1500)
    latido = np.zeros(len(t))
    ph = np.cumsum(1.0 + 4 * sube(2)) / SR
    for i in np.flatnonzero(np.diff(np.floor(ph), prepend=0.0) > 0):
        for j, g in ((0, 1.0), (int(SR * 0.14), 0.6)):            # pum-pum
            tt = np.arange(int(SR * 0.12)) / SR
            seg = latido[i + j:i + j + len(tt)]
            seg += g * (np.sin(2 * np.pi * 50 * tt) * np.exp(-tt / 0.04))[:len(seg)]
    return mezcla((0.9, swell), (0.6, dron), (0.8, latido * (0.4 + 0.6 * sube(1))))


def viento():
    rafaga = C.barrido(ruido() * (0.15 + sube(1.8)), 300 + 2600 * sube(1.6), q=1.6)
    silbido = np.sin(fase(700 + 1800 * sube(1.5) + 60 * np.sin(fase(3 * np.ones(len(t)))))) * sube(2.5)
    return mezcla((1.0, rafaga), (0.3, silbido))


def tierra():
    retumbo = G.bajo(ruido(), 90) * sube(1.8) * (1 + 0.5 * np.sin(fase(7 + 6 * sube(1))))
    grava = pulsos(6 + 70 * sube(2), 0.002, 1200, 7000, 0.6)
    roto = G.banda(np.tanh(6 * retumbo / (np.max(np.abs(retumbo)) or 1)), 150, 1500)
    return mezcla((1.0, retumbo), (0.6, grava * sube(1.6)), (0.5, roto))


TIPOS = {'cortante': cortante, 'cuchilla': cuchilla, 'aplastante': aplastante, 'electrico': electrico, 'acuatico': acuatico,
         'mordisco': mordisco, 'punzante': punzante, 'fuego': fuego, 'hielo': hielo, 'veneno': veneno, 'sombra': sombra,
         'viento': viento, 'tierra': tierra}
NIVEL = -12.0          # dB del tramo de 100 ms mas fuerte (el final): por debajo del impacto


if __name__ == '__main__':
    import nivelar_eventos as N
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(raiz, 'criaturas', 'golpes')
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, '_medir.wav')
    for tipo, fn in TIPOS.items():
        x = fn()
        x *= np.clip(t / 0.05, 0, 1)                            # entra sin clic
        x[-int(SR * 0.015):] *= np.linspace(1, 0.3, int(SR * 0.015))   # el climax se corta: ahi entra el impacto
        for _ in range(6):
            C.guardar(tmp, x)
            x = 0.95 * np.tanh(x * 10 ** ((NIVEL - N.fuerte(tmp)) / 20) / 0.95)
        C.guardar(os.path.join(out, 'carga_%s.wav' % tipo), x)
        print('carga_%-11s %.1f dB' % (tipo, N.fuerte(os.path.join(out, 'carga_%s.wav' % tipo))))
    os.remove(tmp)
