"""(ISOPOD COLT) Set de animaciones del isopodo evolucionado + exportacion del .glb.

Mismos nombres e instantes de golpe que el Pup (asi el duelo y sus sonidos encajan), pero con el cuerpo del
Colt: largo, con pinzas en la boca y 5 pares de patas largas (las 3 de delante bajan hacia delante y las 2
de atras salen de lado, como las de una arana).
  idle 4 s (bucle)      respira, las patas cambian el peso en onda, chasquea las pinzas, antenas tanteando
  walk 1 s (bucle)      onda de patas: cada pata da el paso un poco despues de la de delante (5 pares)
  attack0 2.4 s         VENTOSA: se echa atras, se lanza con la boca y las pinzas abiertas y muerde a 0.96 s
  ataque_pisoton 3.2 s  RODILLO: se enrosca, rueda hacia delante (golpe a 1.52 s) y vuelve
  ataque_latido 2.8 s   CHORRO: se alza sobre las patas de atras, abre las pinzas y escupe a 1.44 s
  ataque_sobrecarga 3.6 s BOLA SISMICA: en bola, salta con voltereta y cae a 1.76 s
  impact 1.4 s          sacudida hacia atras, patas y antenas descontroladas
  victory 4 s           se alza, chasquea las pinzas en alto y da una vuelta entera
  defeat 3.6 s          se tambalea, cae panza arriba y patalea con sus 10 patas
  idle_action 3.6 s     se limpia la antena con la pinza y se sacude el agua
  shield 1 s (bucle)    enroscado en bola acorazada
  dodge 0.9 s           se escabulle de lado con las patas de arana
Patas: canales del mundo (anim_v2 'rz' adelante/atras, 'ry' arriba/abajo) porque unas bajan y otras salen
de lado: pata(ch, i, lado, adelante, sube, rodilla) en grados.
Uso: blender --background isopod_colt_trabajo.blend --python iso_colt_anim.py -- <salida.glb> [dir_renders|-]
"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from iso_anim_comun import T, sin, cos, PI2, LADOS, mix, respira, antenas, cola, temblor, boca_late
import iso_anim_comun as IC

args = sys.argv[sys.argv.index('--') + 1:]
GLB = args[0]
RENDERS = args[1] if len(args) > 1 and args[1] != '-' else None
IC.preparar('IsoColt_rig', 'IsoColt')
N_PATAS = 5


def pata(ch, i, lado, adelante=0.0, sube=0.0, rodilla=0.0):
    """adelante: la punta hacia -Y · sube: el pie hacia arriba y afuera · rodilla: dobla el tramo de abajo"""
    s = 1 if lado == 'L' else -1
    mix(ch, (f'pata{i}.{lado}', 'rz'), -s * adelante)
    mix(ch, (f'pata{i}.{lado}', 'ry'), -s * sube)
    mix(ch, (f'pie{i}.{lado}', 'ry'), -s * rodilla)


def onda(ch, fase, amp, sube=0.0, desfase=0.75):
    """onda metacronal: cada pata repite el movimiento de la de delante un poco despues"""
    for i in range(1, N_PATAS + 1):
        for lado, sg in LADOS:
            ph = fase - desfase * (i - 1) + (0.0 if lado == 'L' else math.pi)
            pata(ch, i, lado, amp * sin(ph), sube * max(0.0, cos(ph)), 0.5 * sube * max(0.0, cos(ph)))


def pinzas(ch, abre=0.0, sube=0.0):
    for lado, sg in LADOS:
        mix(ch, (f'pinza.{lado}', 'left'), sg * abre)
        mix(ch, (f'pinza.{lado}', 'up'), sube)


def chasquido(f, cada=18, dura=6):
    """1 -> 0 -> 1: las pinzas se cierran de golpe cada 'cada' fotogramas"""
    k = f % cada
    return 1.0 - max(0.0, 1.0 - abs(k - dura / 2) / (dura / 2)) if k < dura else 1.0


def bola(ch, k):
    """se enrosca: el cuerpo largo se dobla en anillo, patas recogidas bajo la panza, antenas pegadas"""
    mix(ch, ('spine', 'up'), -50 * k)
    mix(ch, ('head', 'up'), -70 * k)
    mix(ch, ('tail1', 'up'), -45 * k)
    mix(ch, ('tail2', 'up'), -60 * k)
    mix(ch, ('tail3', 'up'), -60 * k)
    mix(ch, ('hips', 'up'), 20 * k)
    mix(ch, ('root', 'wy'), -0.03 * k)
    for i in range(1, N_PATAS + 1):
        for lado, sg in LADOS:
            pata(ch, i, lado, (i - 3) * -12 * k, -40 * k, -50 * k)
    pinzas(ch, -10 * k, -20 * k)
    for lado, sg in LADOS:
        mix(ch, (f'ant1.{lado}', 'fwd'), -40 * k)
        mix(ch, (f'ant2.{lado}', 'fwd'), -35 * k)


# ----------------------------------------------------------------- animaciones ----
def idle(f, n):
    ch = {}
    respira(ch, f, n, 1.0, 2)
    onda(ch, PI2 * f / n * 2, 5.0, 4.0)
    antenas(ch, PI2 * f / n * 3, 6.0, abre=3.0)
    cola(ch, PI2 * f / n * 2, 4.0)
    pinzas(ch, 6 + 10 * chasquido(f, 50, 8), 4 * sin(PI2 * f / n * 2))
    return ch


def walk(f, n):
    ch = {}
    fa = PI2 * f / n
    for i in range(1, N_PATAS + 1):
        for lado, sg in LADOS:
            ph = fa - 1.25 * (i - 1) + (0.0 if lado == 'L' else math.pi)
            pata(ch, i, lado, 18 * sin(ph), 16 * max(0.0, cos(ph)), 10 * max(0.0, cos(ph)))
    mix(ch, ('hips', 'left'), 2.5 * sin(fa * 2))
    mix(ch, ('spine', 'left'), -2.0 * sin(fa * 2 - 0.4))
    mix(ch, ('head', 'left'), -2.0 * sin(fa * 2 - 0.8))
    mix(ch, ('hips', 'roll'), 1.5 * sin(fa * 2))
    mix(ch, ('root', 'wz'), 0.004 * abs(sin(fa * 2)))
    antenas(ch, fa * 2, 5.0, abre=3.0, fwd=6.0)
    cola(ch, fa * 2, 4.0)
    pinzas(ch, 8 + 4 * sin(fa * 2), 0)
    return ch


def attack0(f, n):                     # VENTOSA: muerde a f24 (0.96 s)
    ch = {}
    respira(ch, f, n, 0.5)
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (14, 0.10, 'out'), (24, -0.34, 'snap'), (40, -0.32, 'io'), (60, 0, 'io')], f))
    mix(ch, ('hips', 'up'), T([(0, 0, 'io'), (14, 5, 'out'), (24, -5, 'snap'), (40, -3, 'io'), (60, 0, 'io')], f))
    mix(ch, ('head', 'up'), T([(0, 0, 'io'), (14, 10, 'out'), (24, -14, 'snap'), (40, -8, 'io'), (60, 0, 'io')], f))
    mix(ch, ('boca', 'locy'), T([(0, 0, 'io'), (14, -0.01, 'out'), (22, 0.05, 'snap'), (26, 0.06, 'out'),
                                (40, 0.03, 'io'), (52, 0, 'io')], f))
    pinzas(ch, T([(0, 6, 'io'), (14, 35, 'out'), (22, 40, 'io'), (24, -12, 'snap'), (40, -8, 'io'), (60, 6, 'io')], f),
           T([(0, 0, 'io'), (14, 20, 'out'), (24, -10, 'snap'), (60, 0, 'io')], f))
    if 24 <= f <= 40:
        boca_late(ch, f, 0.012, 1.6)
        mix(ch, ('spine', 'up'), temblor(f, 2.0, 2.8))
    onda(ch, f * 0.6, T([(0, 3, 'io'), (14, 8, 'io'), (24, 16, 'io'), (40, 5, 'io'), (60, 3, 'io')], f), 8)
    antenas(ch, f * 0.3, 5.0, abre=T([(0, 3, 'io'), (14, 15, 'out'), (24, -6, 'snap'), (60, 3, 'io')], f),
            fwd=T([(0, 0, 'io'), (14, -18, 'out'), (24, 22, 'snap'), (60, 0, 'io')], f))
    cola(ch, f * 0.2, 3.0, sube=T([(0, 0, 'io'), (14, -8, 'out'), (24, 12, 'snap'), (60, 0, 'io')], f))
    return ch


def ataque_pisoton(f, n):              # RODILLO: rueda y golpea a f38 (1.52 s)
    ch = {}
    k = T([(0, 0, 'io'), (14, 1, 'out'), (62, 1, 'io'), (74, 0, 'out')], f)
    bola(ch, k)
    mix(ch, ('hips', 'up'), T([(0, 0, 'io'), (16, 0, 'io'), (20, 25, 'out'), (38, -360, 'in'), (42, -370, 'out'), (60, 0, 'io')], f))
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (16, 0, 'io'), (20, 0.06, 'out'), (38, -0.66, 'in'), (42, -0.64, 'out'),
                              (60, 0, 'io')], f))
    mix(ch, ('root', 'wz'), T([(0, 0, 'io'), (38, 0, 'io'), (41, 0.05, 'out'), (45, 0, 'in')], f))
    if 62 <= f <= 80:                                     # al abrirse se sacude y chasquea
        mix(ch, ('hips', 'roll'), temblor(f, 6.0, 2.6) * (80 - f) / 18)
        pinzas(ch, 20 * chasquido(f, 6, 3) * (80 - f) / 18)
    antenas(ch, f * 0.4, 4.0 * (1 - k))
    return ch


def ataque_latido(f, n):               # CHORRO: escupe a f36 (1.44 s)
    ch = {}
    sube = T([(0, 0, 'io'), (20, 1, 'out'), (36, 1, 'io'), (40, 0.8, 'out'), (58, 0, 'io')], f)
    mix(ch, ('hips', 'up'), 15 * sube)
    mix(ch, ('spine', 'up'), 6 * sube)
    mix(ch, ('head', 'up'), T([(0, 0, 'io'), (20, 6, 'out'), (34, 10, 'io'), (37, -10, 'snap'), (48, -4, 'io'), (70, 0, 'io')], f))
    mix(ch, ('tail1', 'up'), -18 * sube)
    mix(ch, ('tail2', 'up'), -12 * sube)
    mix(ch, ('root', 'wz'), 0.04 * sube)
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (34, 0, 'io'), (38, 0.07, 'snap'), (52, 0.02, 'io'), (70, 0, 'io')], f))
    for lado, sg in LADOS:                                 # las 3 de delante en el aire, amenazando
        for i in (1, 2, 3):
            pata(ch, i, lado, (20 - 5 * i) * sube + 8 * sube * sin(f * 0.5 + i), (40 - 8 * i) * sube, 20 * sube)
    pinzas(ch, T([(0, 6, 'io'), (20, 30, 'out'), (34, 40, 'io'), (37, 50, 'snap'), (60, 6, 'io')], f), 15 * sube)
    carga = T([(0, 0, 'io'), (8, 0.004, 'io'), (32, 0.02, 'in'), (34, -0.01, 'snap'), (37, 0.055, 'snap'),
               (46, 0.03, 'io'), (60, 0, 'io')], f)
    mix(ch, ('boca', 'locy'), carga)
    if 8 <= f <= 34:
        boca_late(ch, f, 0.004 + 0.01 * (f - 8) / 26, 0.6 + 1.2 * (f - 8) / 26)
        mix(ch, ('spine', 'roll'), temblor(f, 2.0 * (f - 8) / 26, 3.0))
    antenas(ch, f * 0.35, 6.0, abre=T([(0, 3, 'io'), (30, 18, 'io'), (37, 26, 'snap'), (70, 3, 'io')], f),
            fwd=T([(0, 0, 'io'), (30, -22, 'io'), (37, -30, 'snap'), (70, 0, 'io')], f))
    cola(ch, f * 0.3, 4.0)
    return ch


def ataque_sobrecarga(f, n):           # BOLA SISMICA: cae a f44 (1.76 s)
    ch = {}
    k = T([(0, 0, 'io'), (16, 1, 'out'), (66, 1, 'io'), (80, 0, 'out')], f)
    bola(ch, k)
    mix(ch, ('root', 'wz'), T([(0, 0, 'io'), (18, -0.03, 'out'), (22, 0, 'out'), (33, 0.6, 'out'), (44, 0, 'in'),
                              (48, 0.06, 'out'), (53, 0, 'in')], f))
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (22, 0, 'io'), (44, -0.42, 'io'), (66, -0.42, 'io'), (86, 0, 'io')], f))
    mix(ch, ('hips', 'up'), T([(0, 0, 'io'), (22, 0, 'io'), (42, -360, 'io'), (44, -360, 'io')], f))
    if 44 <= f <= 60:
        mix(ch, ('hips', 'roll'), temblor(f, 5.0, 3.1) * (60 - f) / 16)
    if 14 <= f <= 22:
        mix(ch, ('spine', 'roll'), temblor(f, 3.0, 3.5))
    antenas(ch, f * 0.4, 4.0 * (1 - k))
    return ch


def impact(f, n):
    ch = {}
    g = T([(0, 0, 'io'), (3, 1, 'snap'), (12, 0.4, 'out'), (35, 0, 'io')], f)
    mix(ch, ('root', 'wy'), 0.10 * g)
    mix(ch, ('hips', 'up'), 10 * g)
    mix(ch, ('spine', 'up'), 6 * g)
    mix(ch, ('head', 'up'), 16 * g)
    mix(ch, ('hips', 'roll'), 6 * g * sin(f * 0.9))
    mix(ch, ('boca', 'locy'), -0.01 * g)
    onda(ch, f * 1.3, 14 * g, 14 * g)
    pinzas(ch, 30 * g, 15 * g)
    antenas(ch, f * 1.1, 12 * g, abre=22 * g, fwd=-26 * g)
    cola(ch, f * 0.9, 8 * g, sube=18 * g)
    return ch


def victory(f, n):
    ch = {}
    respira(ch, f, n, 1.0, 3)
    alza = T([(0, 0, 'io'), (12, 1, 'out'), (40, 1, 'io'), (52, 0, 'io')], f)
    mix(ch, ('hips', 'up'), 20 * alza)
    mix(ch, ('spine', 'up'), 8 * alza)
    mix(ch, ('tail1', 'up'), -14 * alza)
    mix(ch, ('root', 'wz'), 0.03 * alza)
    for lado, sg in LADOS:                                # las de delante en alto, saludando
        for i in (1, 2):
            pata(ch, i, lado, alza * (25 + 15 * sin(f * 0.6 + i + (0 if lado == 'L' else 2.0))), alza * (45 - 10 * i), 25 * alza)
    pinzas(ch, 10 + alza * 30 * chasquido(f, 8, 4), 20 * alza)
    mix(ch, ('root', 'roll'), T([(0, 0, 'io'), (50, 0, 'io'), (92, 360, 'io')], f))
    gira = T([(50, 0, 'io'), (56, 1, 'io'), (88, 1, 'io'), (94, 0, 'io')], f)
    onda(ch, f * 0.9, 14 * gira, 12 * gira)                 # da la vuelta caminando
    antenas(ch, f * 0.9, 10.0, abre=10.0)
    cola(ch, f * 0.5, 8.0, sube=6 * alza)
    return ch


def defeat(f, n):
    ch = {}
    mareo = T([(0, 0, 'io'), (10, 1, 'io'), (34, 1, 'io'), (40, 0, 'io')], f)
    mix(ch, ('hips', 'roll'), mareo * 10 * sin(f * 0.35))
    mix(ch, ('head', 'left'), mareo * 10 * sin(f * 0.35 - 0.8))
    mix(ch, ('hips', 'roll'), T([(34, 0, 'io'), (48, 180, 'in'), (52, 172, 'out'), (56, 180, 'io')], f))
    mix(ch, ('root', 'wz'), T([(34, 0, 'io'), (42, 0.12, 'out'), (48, 0.03, 'in'), (52, 0.05, 'out'), (56, 0.03, 'io')], f))
    patalea = T([(48, 0, 'io'), (54, 1, 'out'), (74, 0.6, 'io'), (90, 0, 'io')], f)
    for i in range(1, N_PATAS + 1):
        for lado, sg in LADOS:
            ph = f * 0.9 + i * 1.3 + (0 if lado == 'L' else 2.1)
            pata(ch, i, lado, patalea * 22 * sin(ph), patalea * 18 * sin(ph + 1.0), patalea * 25 * sin(ph - 0.7))
    caido = T([(48, 0, 'io'), (90, 1, 'io')], f)
    pinzas(ch, 25 * caido, -10 * caido)
    antenas(ch, f * 0.6, 6 * (1 - caido), abre=18 * caido, fwd=-18 * caido)
    mix(ch, ('head', 'up'), -10 * caido)
    cola(ch, f * 0.4, 3 * (1 - caido), sube=-10 * caido)
    return ch


def idle_action(f, n):
    ch = {}
    respira(ch, f, n, 0.8, 2)
    tantea = T([(0, 0, 'io'), (12, 1, 'out'), (34, 1, 'io'), (42, 0, 'io')], f)
    mix(ch, ('hips', 'up'), 8 * tantea)
    mix(ch, ('head', 'up'), 6 * tantea + 5 * tantea * sin(f * 0.4))
    mix(ch, ('head', 'left'), 10 * tantea * sin(f * 0.22))
    antenas(ch, f * 0.55, 5 + 8 * tantea, abre=6 + 8 * tantea, fwd=12 * tantea)
    limpia = T([(38, 0, 'io'), (46, 1, 'out'), (62, 1, 'io'), (68, 0, 'io')], f)
    mix(ch, ('pinza.L', 'up'), limpia * (40 + 8 * sin(f * 1.3)))     # se peina la antena con la pinza
    mix(ch, ('pinza.L', 'left'), limpia * 20)
    mix(ch, ('ant1.L', 'fwd'), limpia * 35)
    mix(ch, ('ant1.L', 'left'), -limpia * 20)
    mix(ch, ('head', 'left'), limpia * 10)
    mix(ch, ('head', 'up'), -limpia * 6)
    sacude = T([(66, 0, 'io'), (70, 1, 'out'), (84, 1, 'io'), (90, 0, 'io')], f)
    mix(ch, ('hips', 'roll'), sacude * 8 * sin(f * 2.2))
    mix(ch, ('spine', 'roll'), sacude * 6 * sin(f * 2.2 - 0.6))
    mix(ch, ('head', 'roll'), sacude * 5 * sin(f * 2.2 - 1.2))
    cola(ch, f * 2.2 * sacude + f * 0.3, 4 + 7 * sacude)
    onda(ch, f * 0.4, 4.0, 3.0)
    pinzas(ch, 8 * chasquido(f, 30, 6) * (1 - limpia))
    return ch


def shield(f, n):
    ch = {}
    bola(ch, 1.0)
    fa = PI2 * f / n
    mix(ch, ('hips', 'up'), 1.5 * sin(fa))
    mix(ch, ('hips', 'roll'), 1.2 * sin(fa * 2))
    mix(ch, ('root', 'wz'), 0.004 * sin(fa))
    return ch


def dodge(f, n):
    ch = {}
    lado = T([(0, 0, 'io'), (8, 1, 'out'), (13, 1, 'io'), (22, 0, 'io')], f)
    mix(ch, ('root', 'wx'), 0.30 * lado)
    mix(ch, ('hips', 'roll'), -8 * lado)
    mix(ch, ('hips', 'left'), 10 * lado)
    mix(ch, ('head', 'left'), -8 * lado)
    onda(ch, f * 2.0, 16 * min(1.0, 3 * lado), 14 * min(1.0, 3 * lado))
    antenas(ch, f * 0.8, 8.0, abre=10 * lado, fwd=-14 * lado)
    cola(ch, f * 0.8, 6.0 * lado)
    return ch


ANIMS = [  # nombre, funcion, segundos, bucle
    ('idle', idle, 4.0, True), ('walk', walk, 1.0, True), ('attack0', attack0, 2.4, False),
    ('ataque_pisoton', ataque_pisoton, 3.2, False), ('ataque_latido', ataque_latido, 2.8, False),
    ('ataque_sobrecarga', ataque_sobrecarga, 3.6, False), ('impact', impact, 1.4, False),
    ('victory', victory, 4.0, False), ('defeat', defeat, 3.6, False), ('idle_action', idle_action, 3.6, False),
    ('shield', shield, 1.0, True), ('dodge', dodge, 0.9, False),
]


IC.hornear_todo(ANIMS, GLB, RENDERS, 'iso_colt')
