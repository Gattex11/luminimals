"""BIBLIOTECA DE IMPACTOS por TIPO DE GOLPE, ya mezclados (sonidos ORIGINALES, sintetizados desde cero).

Cada ataque de datos_combate.gd lleva "golpe": uno de estos tipos, y combate.gd hace sonar una variante
al azar del tipo cuando el ataque conecta (o le paran con el escudo, mas flojo). Asi un ataque nuevo
suena bien solo con elegir su tipo. Los sonidos del CUERPO (aletear, desenvainar, el clac de pinzas...)
siguen en el eventos.json de cada criatura.
  cortante    zarpazo / pinzas / mordisco: siseo corto, un "shink" de filo que suena poco y el crujido
              de la quitina (o la piel) que se raja
  cuchilla    hoja de metal: el tajo (chasquido + desgarro + la hoja zumbando) y un rascado metalico
  aplastante  golpe de peso: bombo grave que cae de tono, crujido de piedra y cascotes
  electrico   descarga: chasquido de chispa, zumbido roto de red electrica y crepitar que se apaga
  acuatico    golpe de agua: salpicon que cae de agudo a grave, un golpe sordo y burbujas que suben
  mordisco    dientes: chasquido doble de mandibula que se cierra, crujido que aprieta y un desgarro corto
  punzante    aguijon / lanza / pico: silbido muy corto que sube, un "tchk" seco que perfora y un golpe hueco
  fuego       llamarada: soplo grave que ruge (fwoosh), chisporroteo de brasas y un crepitar que se apaga
  hielo       cristal: golpe brillante de campanas inarmonicas, crujido de hielo que se agrieta y esquirlas
  veneno      acido: chapoteo viscoso grave, burbujeo espeso y un siseo que corroe
  sombra      oscuridad: un golpe sordo que "aspira" (crece al reves), zumbido grave que late y un eco hueco
  viento      rafaga: soplido que barre muy rapido de grave a agudo, silbido y un golpe de aire
  tierra      temblor: retumbo muy grave que vibra, rocas que se parten y gravilla que cae
3 variantes de cada uno (golpe_<tipo>_1..3.wav) para que no suene siempre igual.
Todos se guardan al MISMO volumen (NIVEL: el tramo de 100 ms mas fuerte, con un limitador suave), asi ningun
tipo tapa a otro; combate.gd los sube a la liga de los ataques (GOLPE_DB, ver nivelar_eventos.py).

Uso: python sfx_golpes.py [carpeta]   (por defecto criaturas/golpes)
"""
import sys, os
import numpy as np
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sfx_cuchillas as C
import sfx_bicho as B

SR = 44100
rng = np.random.default_rng(5)


def t_axis(d):
    return np.arange(int(SR * d)) / SR


def banda(x, f0, f1, orden=2):
    b, a = signal.butter(orden, [f0 / (SR / 2), min(f1 / (SR / 2), 0.99)], 'band')
    return signal.lfilter(b, a, x)


def bajo(x, f):
    b, a = signal.butter(2, f / (SR / 2), 'low')
    return signal.lfilter(b, a, x)


def unir(*partes):
    n = max(len(p) + int(SR * t) for t, g, p in partes)
    out = np.zeros(n)
    for t, g, p in partes:
        i = int(SR * t)
        out[i:i + len(p)] += g * p / (np.max(np.abs(p)) or 1)
    return out


def final(x, pico=0.89, k=1.5):
    x = np.tanh(k * x / (np.max(np.abs(x)) or 1)) / np.tanh(k)
    x[-int(SR * 0.01):] *= np.linspace(1, 0, int(SR * 0.01))
    return x / (np.max(np.abs(x)) or 1) * pico


# ------------------------------------------------------------------ tipos ----
def cortante(v):
    d = 0.5
    t = t_axis(d)
    siseo = banda(rng.standard_normal(len(t)), 2500, 9000) * np.clip(t / 0.004, 0, 1) * np.exp(-t / 0.035)
    golpe = np.zeros(len(t)); golpe[:int(SR * 0.002)] = rng.standard_normal(int(SR * 0.002))
    filo = C.modal(golpe, ganancias=[0.6, 0.6, 0.9, 1.0, 1.0, 0.9, 0.7, 0.5, 0.3], t60=0.28, afina=1.0 + 0.05 * v)
    return final(unir((0, 0.8, siseo), (0.004, 0.7, filo), (0.006, 0.9, B.pinchazo())))


def cuchilla(v):
    return final(unir((0, 1.0, C.tajo()), (0.03, 0.55, C.rasca(0.45 + 0.05 * v))))


def aplastante(v):
    d = 0.8
    t = t_axis(d)
    f = 70 + 25 * np.exp(-t / 0.04) - 4 * v                       # el bombo cae de tono
    bombo = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.16)
    crujido = bajo(rng.standard_normal(len(t)), 1800) * np.exp(-t / 0.05)
    cascotes = np.zeros(len(t))
    for _ in range(14):                                           # piedrecitas que caen despues
        i = int(SR * rng.uniform(0.04, 0.5))
        k = int(SR * 0.004)
        cascotes[i:i + k] += rng.uniform(0.2, 1) * rng.standard_normal(k) * np.linspace(1, 0, k)
    cascotes = banda(cascotes, 800, 5000) * np.exp(-t / 0.3)
    return final(unir((0, 1.0, bombo), (0, 0.55, crujido), (0, 0.25, cascotes)), k=2.2)


def electrico(v):
    d = 0.6
    t = t_axis(d)
    chispa = np.zeros(len(t)); chispa[:int(SR * 0.003)] = rng.standard_normal(int(SR * 0.003))
    corte = np.repeat(rng.random(len(t) // 220 + 1) < 0.55, 220)[:len(t)]    # el arco se corta a saltos
    zumbido = signal.sawtooth(2 * np.pi * (100 + 20 * v) * t) * corte
    zumbido = banda(np.tanh(3 * zumbido), 300, 6000) * np.exp(-t / 0.1)
    crepita = (rng.random(len(t)) < 0.02 * np.exp(-t / 0.18)).astype(float) * rng.standard_normal(len(t))
    crepita = banda(signal.lfilter([1], [1, -0.5], crepita), 2000, 14000)
    return final(unir((0, 1.0, banda(chispa, 1000, 15000)), (0, 0.45, zumbido), (0.004, 0.9, crepita)), k=2.0)


def acuatico(v):
    d = 0.75
    t = t_axis(d)
    centro = 3200 * np.exp(-t / 0.08) + 500
    salpicon = C.barrido(rng.standard_normal(len(t)) * np.clip(t / 0.005, 0, 1) * np.exp(-t / 0.14), centro, q=1.2)
    sordo = np.sin(2 * np.pi * 85 * t) * np.exp(-t / 0.06)
    burbujas = np.zeros(len(t))
    for _ in range(9 + 2 * v):
        t0 = rng.uniform(0.05, 0.45); dur = rng.uniform(0.02, 0.05); f0 = rng.uniform(500, 1300)
        tt = t_axis(dur)
        b = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 2.5 * tt / dur)) / SR) * np.sin(np.pi * tt / dur) ** 2
        i = int(SR * t0); burbujas[i:i + len(b)] += rng.uniform(0.3, 1) * b
    return final(unir((0, 1.0, salpicon), (0, 0.6, sordo), (0.02, 0.35, burbujas)))


def ruido(d):
    return rng.standard_normal(len(t_axis(d)))


def clics(t, n, desde, hasta, largo=0.003, lo=800, hi=8000, caida=0.3):
    x = np.zeros(len(t))
    for _ in range(n):
        i = int(SR * rng.uniform(desde, hasta)); k = int(SR * largo)
        x[i:i + k] += rng.uniform(0.2, 1) * rng.standard_normal(len(x[i:i + k])) * np.linspace(1, 0, len(x[i:i + k]))
    return banda(x, lo, hi) * np.exp(-t / caida)


def mordisco(v):
    d = 0.5
    t = t_axis(d)
    cierre = np.zeros(len(t))
    for i0, g in ((0.0, 1.0), (0.035 + 0.005 * v, 0.8)):              # clac-CLAC de los dientes
        c = np.zeros(len(t)); c[int(SR * i0):int(SR * i0) + 90] = rng.standard_normal(90) * g
        cierre += B.reson(c, 1300, 0.03) + B.reson(c, 2600, 0.02) + 0.4 * banda(c, 2000, 12000)
    aprieta = clics(t, 18, 0.04, 0.2, 0.002, 600, 4000, 0.12)          # crujido al apretar
    desgarro = banda(ruido(d), 400, 2500) * np.clip((t - 0.08) / 0.02, 0, 1) * np.exp(-np.clip(t - 0.08, 0, None) / 0.07)
    sordo = np.sin(2 * np.pi * 110 * t) * np.exp(-t / 0.05)
    return final(unir((0, 1.0, cierre), (0, 0.5, aprieta), (0, 0.4, desgarro), (0, 0.45, sordo)))


def punzante(v):
    d = 0.45
    t = t_axis(d)
    silba = np.sin(2 * np.pi * np.cumsum(np.interp(t, [0, 0.03], [2500, 5200 + 300 * v])) / SR) * (t < 0.03) * (t / 0.03)
    tchk = np.zeros(len(t)); tchk[int(SR * 0.03):int(SR * 0.03) + 60] = rng.standard_normal(60)
    perfora = B.caparazon(tchk, modos=((1900, 0.02), (3300, 0.015), (5200, 0.01))) + 0.6 * banda(tchk, 3000, 15000)
    hueco = np.sin(2 * np.pi * np.interp(t, [0.03, 0.15], [260, 140]).cumsum() / SR) * (t > 0.03) * np.exp(-np.clip(t - 0.03, 0, None) / 0.06)
    return final(unir((0, 0.35, silba), (0, 1.0, perfora), (0, 0.5, hueco)))


def fuego(v):
    d = 0.9
    t = t_axis(d)
    env = np.clip(t / 0.03, 0, 1) * np.exp(-t / 0.28)
    ruge = C.barrido(ruido(d) * env, np.interp(t, [0, 0.08, d], [300, 1400, 500]), q=0.9)
    grave = bajo(ruido(d), 200) * env * (1 + 0.5 * np.sin(2 * np.pi * (9 + v) * t))
    brasas = clics(t, 40 + 5 * v, 0.03, 0.8, 0.0015, 2500, 12000, 0.35)
    return final(unir((0, 1.0, ruge), (0, 0.8, grave), (0, 0.45, brasas)), k=1.8)


def hielo(v):
    d = 1.0
    t = t_axis(d)
    golpe = np.zeros(len(t)); golpe[:60] = rng.standard_normal(60)
    cristal = sum(B.reson(golpe, f * (1 + 0.03 * v), tt) for f, tt in ((2730, 0.5), (4110, 0.4), (5890, 0.3), (7420, 0.25), (9300, 0.2)))
    grieta = clics(t, 25, 0.01, 0.25, 0.001, 1500, 9000, 0.15)        # se agrieta en un racimo rapido
    esquirlas = clics(t, 12, 0.15, 0.7, 0.002, 4000, 14000, 0.4)
    sordo = np.sin(2 * np.pi * 140 * t) * np.exp(-t / 0.04)
    return final(unir((0, 1.0, cristal), (0, 0.6, grieta), (0, 0.3, esquirlas), (0, 0.4, sordo)))


def veneno(v):
    d = 0.9
    t = t_axis(d)
    chof = C.barrido(ruido(d) * np.clip(t / 0.01, 0, 1) * np.exp(-t / 0.1), np.interp(t, [0, 0.2], [900, 250]), q=1.6)
    burbujeo = np.zeros(len(t))
    for _ in range(14 + 2 * v):                                       # burbujas gordas y lentas (espeso)
        t0 = rng.uniform(0.05, 0.7); dd = rng.uniform(0.04, 0.09); f0 = rng.uniform(180, 420); tt = t_axis(dd)
        b = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 1.2 * tt / dd)) / SR) * np.sin(np.pi * tt / dd) ** 2
        i = int(SR * t0); burbujeo[i:i + len(b)] += rng.uniform(0.3, 1) * b[:len(burbujeo[i:i + len(b)])]
    siseo = banda(ruido(d), 4000, 11000) * np.clip((t - 0.05) / 0.05, 0, 1) * np.exp(-t / 0.12)
    return final(unir((0, 1.0, chof), (0, 0.8, burbujeo), (0, 0.12, siseo)))


def sombra(v):
    d = 1.0
    t = t_axis(d)
    aspira = bajo(ruido(d), 900) * (t / 0.18) ** 3 * (t < 0.18)          # crece al reves hasta el golpe
    golpe = np.sin(2 * np.pi * np.cumsum(np.interp(t, [0.18, 0.5], [75, 45])) / SR) * (t >= 0.18) * np.exp(-np.clip(t - 0.18, 0, None) / 0.3)
    late = np.sin(2 * np.pi * (55 + 3 * v) * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 6 * t)) * np.exp(-np.clip(t - 0.18, 0, None) / 0.35) * (t >= 0.15)
    eco = banda(ruido(d), 300, 1200) * (t >= 0.18) * np.exp(-np.clip(t - 0.18, 0, None) / 0.25)
    roto = banda(np.tanh(6 * golpe), 200, 2500)                          # armonicos: que se oiga en altavoces pequenos
    return final(unir((0, 0.6, aspira), (0, 1.0, golpe), (0, 0.5, roto), (0, 0.4, late), (0, 0.5, eco)), k=1.8)


def viento(v):
    d = 0.6
    t = t_axis(d)
    env = np.clip(t / 0.05, 0, 1) * np.exp(-t / 0.12)
    rafaga = C.barrido(ruido(d) * env, np.interp(t, [0, 0.06, d], [400, 2800 + 200 * v, 900]), q=1.8)
    silbido = np.sin(2 * np.pi * np.cumsum(np.interp(t, [0, 0.06, 0.3], [900, 2200, 1500])) / SR) * env * 0.5
    golpe = bajo(ruido(d), 300) * np.exp(-t / 0.04)
    return final(unir((0, 1.0, rafaga), (0, 0.35, silbido), (0, 0.6, golpe)))


def tierra(v):
    d = 1.1
    t = t_axis(d)
    retumbo = np.sin(2 * np.pi * np.cumsum(45 + 10 * np.exp(-t / 0.1) - 3 * v) / SR) * np.exp(-t / 0.4)
    retumbo *= 1 + 0.4 * bajo(ruido(d), 25) / 0.05
    rocas = clics(t, 10, 0.0, 0.15, 0.012, 150, 2500, 0.25)            # se parten (golpes gruesos)
    gravilla = clics(t, 45, 0.1, 0.95, 0.002, 1500, 8000, 0.5)
    return final(unir((0, 1.0, retumbo), (0, 1.0, rocas), (0, 0.4, gravilla), (0, 0.4, banda(np.tanh(5 * retumbo), 150, 1500))), k=2.2)


TIPOS = {'cortante': cortante, 'cuchilla': cuchilla, 'aplastante': aplastante, 'electrico': electrico, 'acuatico': acuatico,
         'mordisco': mordisco, 'punzante': punzante, 'fuego': fuego, 'hielo': hielo, 'veneno': veneno, 'sombra': sombra,
         'viento': viento, 'tierra': tierra}
AFINA = {1: 1.0, 2: 0.93, 3: 1.07}
NIVEL = -10.0                                                     # dB del tramo de 100 ms mas fuerte


def nivelar(x):
    import nivelar_eventos as N
    for _ in range(6):                                            # sube/baja y limita suave hasta clavar NIVEL
        C.guardar(_TMP, x)
        x = 0.95 * np.tanh(x * 10 ** ((NIVEL - N.fuerte(_TMP)) / 20) / 0.95)
    os.remove(_TMP)
    return x                                # cada variante, un pelin mas grave o mas aguda

if __name__ == '__main__':
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(raiz, 'criaturas', 'golpes')
    os.makedirs(out, exist_ok=True)
    _TMP = os.path.join(out, '_medir.wav')
    for tipo, fn in TIPOS.items():
        for v, k in AFINA.items():
            x = nivelar(C.afinar(fn(v), k))
            C.guardar(os.path.join(out, 'golpe_%s_%d.wav' % (tipo, v)), x)
            print('golpe_%s_%d  %.2f s' % (tipo, v, len(x) / SR))
