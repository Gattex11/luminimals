"""(ISOPOD MAX) Set de animaciones de la forma final del isopodo + exportacion del .glb.

Mismos nombres e instantes de golpe que el Pup y el Colt (el duelo y sus sonidos encajan), con el cuerpo del
Max: largo como un ciempies (1.25 m), un par de garras delante y 7 pares de patas cortas debajo.
  idle 4 s (bucle)      respira, ondula el cuerpo, las garras se abren y cierran despacio, antenas tanteando
  walk 1 s (bucle)      onda de patas de delante a atras (7 pares) y el cuerpo serpentea de lado
  attack0 2.4 s         VENTOSA: se echa atras y se lanza con la boca abierta y las garras; muerde a 0.96 s
  ataque_pisoton 3.2 s  RODILLO: se enrolla como una rueda, rueda hacia delante (golpe a 1.52 s) y vuelve
  ataque_latido 2.8 s   CHORRO: alza la mitad de delante, abre las garras y escupe a 1.44 s
  ataque_sobrecarga 3.6 s BOLA SISMICA: enrollado, salta con voltereta y cae a 1.76 s
  impact 1.4 s          latigazo hacia atras de todo el cuerpo, patas descontroladas
  victory 4 s           se alza, golpea el aire con las garras y da una vuelta entera serpenteando
  defeat 3.6 s          se retuerce, cae panza arriba y patalea con sus 14 patas
  idle_action 3.6 s     se limpia la antena con la garra y sacude el cuerpo de la cabeza a la cola
  shield 1 s (bucle)    enrollado en rueda acorazada
  dodge 0.9 s           se escurre de lado serpenteando
Patas: casi verticales bajo el cuerpo -> canales del mundo de anim_v2: 'rx' adelante/atras (negativo =
la punta hacia -Y) y 'ry' arriba/afuera. pata(ch, i, lado, adelante, sube, rodilla) en grados.
PERFIL 'dark' (Isopod Oscuro, isodark_rig.py): las mismas animaciones con su cuerpo: 6 pares de patas (la
primera es la garrita de delante), sin antenas (sus canales se ignoran) y un hacha rigida en la cola.
  Su attack0 es un AGARRE: abre las pinzas de par en par mientras se echa atras, se lanza y las cierra de golpe
  sobre la presa a 0.96 s (punta y gancho a la vez), la zarandea un momento y la suelta.
Uso: blender --background isopod_max_trabajo.blend --python iso_max_anim.py -- <salida.glb> [dir_renders|-] [max|dark]
"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from iso_anim_comun import T, sin, cos, PI2, LADOS, mix, respira, antenas, cola, temblor, boca_late
import iso_anim_comun as IC

args = sys.argv[sys.argv.index('--') + 1:]
GLB = args[0]
RENDERS = args[1] if len(args) > 1 and args[1] != '-' else None
PERFIL = args[2] if len(args) > 2 else 'max'
RIG, MALLA, N_PATAS, TAG = {'max': ('IsoMax_rig', 'IsoMax', 7, 'iso_max'),
                            'dark': ('IsoDark_rig', 'IsoDark', 6, 'iso_dark')}[PERFIL]
# cuanto suben las garras: las del Oscuro son guadanas largas hacia delante y, alzadas del todo, se deforman
ALZA_GARRA = {'max': 1.0, 'dark': 0.45}[PERFIL]
IC.preparar(RIG, MALLA)


def pata(ch, i, lado, adelante=0.0, sube=0.0, rodilla=0.0):
    """adelante: el pie hacia -Y · sube: el pie hacia arriba y afuera · rodilla: dobla el tramo de abajo"""
    s = 1 if lado == 'L' else -1
    mix(ch, (f'pata{i}.{lado}', 'rx'), -adelante)
    mix(ch, (f'pata{i}.{lado}', 'ry'), -s * sube)
    mix(ch, (f'pie{i}.{lado}', 'ry'), -s * rodilla)


def onda(ch, fase, amp, sube=0.0, desfase=0.9):
    """onda metacronal: cada pata repite el paso de la de delante un poco despues"""
    for i in range(1, N_PATAS + 1):
        for lado, sg in LADOS:
            ph = fase - desfase * (i - 1) + (0.0 if lado == 'L' else math.pi)
            pata(ch, i, lado, amp * sin(ph), sube * max(0.0, cos(ph)), 0.6 * sube * max(0.0, cos(ph)))


def serpentea(ch, fase, amp):
    """el cuerpo largo ondula de lado como una serpiente (la onda va de la cabeza a la cola)"""
    for k, b in enumerate(('head', 'spine2', 'spine', 'hips', 'tail1', 'tail2', 'tail3', 'tail4')):
        mix(ch, (b, 'left'), amp * (0.6 if k == 0 else 1.0) * sin(fase - 0.8 * k))


def garras(ch, alza=0.0, abre=0.0, cierra=0.0):
    """alza: las garras arriba y adelante · abre: hacia afuera · cierra: dobla la punta hacia el cuerpo"""
    for lado, sg in LADOS:
        mix(ch, (f'garra.{lado}', 'rx'), -alza * ALZA_GARRA)
        mix(ch, (f'garra.{lado}', 'ry'), -sg * abre)
        mix(ch, (f'garra2.{lado}', 'rx'), cierra)


def chasquido(f, cada=18, dura=6):
    """1 -> 0 -> 1: golpe seco cada 'cada' fotogramas"""
    k = f % cada
    return 1.0 - max(0.0, 1.0 - abs(k - dura / 2) / (dura / 2)) if k < dura else 1.0


def rueda(ch, k):
    """se enrolla: cabeza y cola se doblan hacia la panza hasta cerrar una rueda acorazada"""
    for b, a in (('spine', -42), ('spine2', -48), ('head', -60), ('tail1', -42), ('tail2', -50), ('tail3', -55),
                 ('tail4', -50)):
        mix(ch, (b, 'up'), a * k)
    mix(ch, ('root', 'wy'), 0.06 * k)
    for i in range(1, N_PATAS + 1):
        for lado, sg in LADOS:
            pata(ch, i, lado, 0, -25 * k, -35 * k)
    garras(ch, -25 * k, -10 * k, 40 * k)
    for lado, sg in LADOS:
        mix(ch, (f'ant1.{lado}', 'fwd'), -40 * k)
        mix(ch, (f'ant2.{lado}', 'fwd'), -35 * k)


# ----------------------------------------------------------------- animaciones ----
def idle(f, n):
    ch = {}
    fa = respira(ch, f, n, 1.0, 2)
    mix(ch, ('spine2', 'up'), 1.0 * sin(fa - 0.7))
    serpentea(ch, PI2 * f / n, 2.0)
    onda(ch, PI2 * f / n * 2, 4.0, 3.0)
    antenas(ch, PI2 * f / n * 3, 6.0, abre=3.0)
    cola(ch, PI2 * f / n * 2, 3.0)
    mix(ch, ('tail4', 'left'), 5 * sin(PI2 * f / n * 2 - 2.8))
    garras(ch, 6 + 4 * sin(PI2 * f / n * 2), 4 * sin(PI2 * f / n), 10 * (1 - chasquido(f, 50, 8)))
    return ch


def walk(f, n):
    ch = {}
    fa = PI2 * f / n
    for i in range(1, N_PATAS + 1):
        for lado, sg in LADOS:
            ph = fa - 0.9 * (i - 1) + (0.0 if lado == 'L' else math.pi)
            pata(ch, i, lado, 16 * sin(ph), 14 * max(0.0, cos(ph)), 10 * max(0.0, cos(ph)))
    serpentea(ch, fa, 4.0)
    mix(ch, ('hips', 'roll'), 1.5 * sin(fa * 2))
    mix(ch, ('root', 'wz'), 0.003 * abs(sin(fa * 2)))
    for lado, sg in LADOS:                                 # las garras tantean el suelo por turnos
        ph = fa + (0.0 if lado == 'L' else math.pi)
        mix(ch, (f'garra.{lado}', 'rx'), -10 * sin(ph))
    antenas(ch, fa * 2, 5.0, abre=3.0, fwd=6.0)
    mix(ch, ('tail4', 'left'), 6 * sin(fa - 5.0))
    return ch


def attack0(f, n):                     # VENTOSA: muerde a f24 (0.96 s)
    ch = {}
    respira(ch, f, n, 0.5)
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (14, 0.12, 'out'), (24, -0.36, 'snap'), (40, -0.34, 'io'), (60, 0, 'io')], f))
    mix(ch, ('spine', 'up'), T([(0, 0, 'io'), (14, 8, 'out'), (24, -6, 'snap'), (40, -3, 'io'), (60, 0, 'io')], f))
    mix(ch, ('spine2', 'up'), T([(0, 0, 'io'), (14, 10, 'out'), (24, -8, 'snap'), (40, -4, 'io'), (60, 0, 'io')], f))
    mix(ch, ('head', 'up'), T([(0, 0, 'io'), (14, 12, 'out'), (24, -14, 'snap'), (40, -8, 'io'), (60, 0, 'io')], f))
    mix(ch, ('boca', 'locy'), T([(0, 0, 'io'), (14, -0.01, 'out'), (22, 0.05, 'snap'), (26, 0.06, 'out'),
                                (40, 0.03, 'io'), (52, 0, 'io')], f))
    if PERFIL == 'dark':                 # AGARRE: pinzas abiertas de par en par... y se cierran sobre la presa
        garras(ch, T([(0, 5, 'io'), (14, 30, 'out'), (22, 34, 'io'), (24, 12, 'snap'), (40, 10, 'io'), (60, 5, 'io')], f),
               T([(0, 0, 'io'), (14, 38, 'out'), (22, 44, 'io'), (24, -14, 'snap'), (40, -10, 'io'), (52, -4, 'io'),
                  (60, 0, 'io')], f),
               T([(0, 0, 'io'), (14, -22, 'out'), (22, -26, 'io'), (24, 42, 'snap'), (40, 36, 'io'), (52, 20, 'io'),
                  (60, 0, 'io')], f))
        gancho = T([(0, 0, 'io'), (14, -18, 'out'), (22, -20, 'io'), (24, 30, 'snap'), (40, 26, 'io'), (60, 0, 'io')], f)
        for lado, sg in LADOS:
            mix(ch, (f'garra3.{lado}', 'rx'), gancho)
        if 24 <= f <= 40:                # la zarandea
            mix(ch, ('head', 'left'), 7 * sin((f - 24) * 1.1) * (40 - f) / 16)
            mix(ch, ('spine2', 'left'), 4 * sin((f - 24) * 1.1 - 0.6) * (40 - f) / 16)
    else:
        garras(ch, T([(0, 5, 'io'), (14, 45, 'out'), (22, 50, 'io'), (24, -10, 'snap'), (40, -5, 'io'), (60, 5, 'io')], f),
               T([(0, 0, 'io'), (14, 18, 'out'), (24, -6, 'snap'), (60, 0, 'io')], f),
               T([(0, 0, 'io'), (14, -15, 'out'), (24, 35, 'snap'), (40, 25, 'io'), (60, 0, 'io')], f))
    if 24 <= f <= 40:
        boca_late(ch, f, 0.012, 1.6)
        mix(ch, ('spine', 'up'), temblor(f, 2.0, 2.8))
    onda(ch, f * 0.6, T([(0, 3, 'io'), (14, 8, 'io'), (24, 14, 'io'), (40, 5, 'io'), (60, 3, 'io')], f), 6)
    serpentea(ch, f * 0.25, T([(0, 2, 'io'), (24, 6, 'io'), (60, 2, 'io')], f))
    antenas(ch, f * 0.3, 5.0, abre=T([(0, 3, 'io'), (14, 15, 'out'), (24, -6, 'snap'), (60, 3, 'io')], f),
            fwd=T([(0, 0, 'io'), (14, -18, 'out'), (24, 22, 'snap'), (60, 0, 'io')], f))
    cola(ch, f * 0.2, 3.0, sube=T([(0, 0, 'io'), (14, -6, 'out'), (24, 10, 'snap'), (60, 0, 'io')], f))
    return ch


def ataque_pisoton(f, n):              # RODILLO: rueda y golpea a f38 (1.52 s)
    ch = {}
    k = T([(0, 0, 'io'), (14, 1, 'out'), (62, 1, 'io'), (74, 0, 'out')], f)
    rueda(ch, k)
    mix(ch, ('hips', 'up'), T([(0, 0, 'io'), (16, 0, 'io'), (20, 25, 'out'), (38, -360, 'in'), (42, -370, 'out'), (60, 0, 'io')], f))
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (16, 0, 'io'), (20, 0.06, 'out'), (38, -0.66, 'in'), (42, -0.64, 'out'),
                              (60, 0, 'io')], f))
    mix(ch, ('root', 'wz'), T([(0, 0, 'io'), (38, 0, 'io'), (41, 0.05, 'out'), (45, 0, 'in')], f))
    if 62 <= f <= 80:                                     # al desenrollarse se sacude de la cabeza a la cola
        serpentea(ch, f * 1.4, 8.0 * (80 - f) / 18)
        garras(ch, 0, 0, 30 * (1 - chasquido(f, 6, 3)) * (80 - f) / 18)
    antenas(ch, f * 0.4, 4.0 * (1 - k))
    return ch


def ataque_latido(f, n):               # CHORRO: escupe a f36 (1.44 s)
    ch = {}
    sube = T([(0, 0, 'io'), (20, 1, 'out'), (36, 1, 'io'), (40, 0.8, 'out'), (58, 0, 'io')], f)
    mix(ch, ('spine', 'up'), 16 * sube)                   # alza la mitad de delante, la de atras se queda en el suelo
    mix(ch, ('spine2', 'up'), 12 * sube)
    mix(ch, ('head', 'up'), T([(0, 0, 'io'), (20, -12, 'out'), (34, -8, 'io'), (37, -24, 'snap'), (48, -14, 'io'), (70, 0, 'io')], f))
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (34, 0, 'io'), (38, 0.06, 'snap'), (52, 0.02, 'io'), (70, 0, 'io')], f))
    for lado, sg in LADOS:                                # las patas de delante en el aire
        for i in (1, 2):
            pata(ch, i, lado, (25 - 8 * i) * sube + 8 * sube * sin(f * 0.5 + i), (30 - 8 * i) * sube, 20 * sube)
    garras(ch, T([(0, 5, 'io'), (20, 40, 'out'), (34, 45, 'io'), (37, 55, 'snap'), (60, 5, 'io')], f),
           T([(0, 0, 'io'), (20, 20, 'out'), (37, 30, 'snap'), (60, 0, 'io')], f), -15 * sube)
    carga = T([(0, 0, 'io'), (8, 0.004, 'io'), (32, 0.02, 'in'), (34, -0.01, 'snap'), (37, 0.055, 'snap'),
               (46, 0.03, 'io'), (60, 0, 'io')], f)
    mix(ch, ('boca', 'locy'), carga)
    if 8 <= f <= 34:
        boca_late(ch, f, 0.004 + 0.01 * (f - 8) / 26, 0.6 + 1.2 * (f - 8) / 26)
        mix(ch, ('spine2', 'roll'), temblor(f, 2.0 * (f - 8) / 26, 3.0))
    antenas(ch, f * 0.35, 6.0, abre=T([(0, 3, 'io'), (30, 18, 'io'), (37, 26, 'snap'), (70, 3, 'io')], f),
            fwd=T([(0, 0, 'io'), (30, -22, 'io'), (37, -30, 'snap'), (70, 0, 'io')], f))
    cola(ch, f * 0.3, 4.0)
    return ch


def ataque_sobrecarga(f, n):           # BOLA SISMICA: cae a f44 (1.76 s)
    ch = {}
    k = T([(0, 0, 'io'), (16, 1, 'out'), (66, 1, 'io'), (80, 0, 'out')], f)
    rueda(ch, k)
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
    mix(ch, ('spine', 'up'), 8 * g)
    mix(ch, ('spine2', 'up'), 8 * g)
    mix(ch, ('head', 'up'), 14 * g)
    mix(ch, ('hips', 'roll'), 6 * g * sin(f * 0.9))
    mix(ch, ('boca', 'locy'), -0.01 * g)
    serpentea(ch, f * 1.2, 10 * g)
    onda(ch, f * 1.3, 12 * g, 12 * g)
    garras(ch, 30 * g, 15 * g, -15 * g)
    antenas(ch, f * 1.1, 12 * g, abre=22 * g, fwd=-26 * g)
    cola(ch, f * 0.9, 8 * g, sube=14 * g)
    return ch


def victory(f, n):
    ch = {}
    respira(ch, f, n, 1.0, 3)
    alza = T([(0, 0, 'io'), (12, 1, 'out'), (40, 1, 'io'), (52, 0, 'io')], f)
    mix(ch, ('spine', 'up'), 16 * alza)
    mix(ch, ('spine2', 'up'), 10 * alza)
    mix(ch, ('head', 'up'), -10 * alza)
    for lado, sg in LADOS:                                # golpea el aire con las garras, por turnos
        ph = f * 0.55 + (0.0 if lado == 'L' else math.pi)
        mix(ch, (f'garra.{lado}', 'rx'), -alza * (45 + 25 * sin(ph)) * ALZA_GARRA)
        mix(ch, (f'garra.{lado}', 'ry'), -sg * alza * 15)
        mix(ch, (f'garra2.{lado}', 'rx'), alza * 30 * (1 - chasquido(f, 8, 4)))
        pata(ch, 1, lado, alza * 20, alza * 25, 20 * alza)
    mix(ch, ('root', 'roll'), T([(0, 0, 'io'), (50, 0, 'io'), (92, 360, 'io')], f))
    gira = T([(50, 0, 'io'), (56, 1, 'io'), (88, 1, 'io'), (94, 0, 'io')], f)
    onda(ch, f * 0.9, 14 * gira, 12 * gira)               # da la vuelta caminando
    serpentea(ch, f * 0.45, 3 + 4 * gira)
    antenas(ch, f * 0.9, 10.0, abre=10.0)
    cola(ch, f * 0.5, 8.0, sube=6 * alza)
    return ch


def defeat(f, n):
    ch = {}
    mareo = T([(0, 0, 'io'), (10, 1, 'io'), (34, 1, 'io'), (40, 0, 'io')], f)
    serpentea(ch, f * 0.35, 9 * mareo)
    mix(ch, ('hips', 'roll'), mareo * 8 * sin(f * 0.35))
    mix(ch, ('hips', 'roll'), T([(34, 0, 'io'), (48, 180, 'in'), (52, 172, 'out'), (56, 180, 'io')], f))
    mix(ch, ('root', 'wz'), T([(34, 0, 'io'), (42, 0.12, 'out'), (48, 0.03, 'in'), (52, 0.05, 'out'), (56, 0.03, 'io')], f))
    patalea = T([(48, 0, 'io'), (54, 1, 'out'), (74, 0.6, 'io'), (90, 0, 'io')], f)
    for i in range(1, N_PATAS + 1):
        for lado, sg in LADOS:
            ph = f * 0.9 + i * 1.3 + (0 if lado == 'L' else 2.1)
            pata(ch, i, lado, patalea * 20 * sin(ph), patalea * 16 * sin(ph + 1.0), patalea * 22 * sin(ph - 0.7))
    caido = T([(48, 0, 'io'), (90, 1, 'io')], f)
    garras(ch, patalea * 25 * sin(f * 0.7), 15 * caido, 30 * caido)
    antenas(ch, f * 0.6, 6 * (1 - caido), abre=18 * caido, fwd=-18 * caido)
    mix(ch, ('head', 'up'), -10 * caido)
    cola(ch, f * 0.4, 3 * (1 - caido), sube=-10 * caido)
    return ch


def idle_action(f, n):
    ch = {}
    respira(ch, f, n, 0.8, 2)
    tantea = T([(0, 0, 'io'), (12, 1, 'out'), (34, 1, 'io'), (42, 0, 'io')], f)
    mix(ch, ('spine2', 'up'), 8 * tantea)
    mix(ch, ('head', 'up'), 4 * tantea + 5 * tantea * sin(f * 0.4))
    mix(ch, ('head', 'left'), 10 * tantea * sin(f * 0.22))
    antenas(ch, f * 0.55, 5 + 8 * tantea, abre=6 + 8 * tantea, fwd=12 * tantea)
    limpia = T([(38, 0, 'io'), (46, 1, 'out'), (62, 1, 'io'), (68, 0, 'io')], f)
    mix(ch, ('garra.L', 'rx'), -limpia * (70 + 8 * sin(f * 1.3)) * ALZA_GARRA)    # se peina la antena con la garra
    mix(ch, ('garra.L', 'ry'), limpia * 10)
    mix(ch, ('garra2.L', 'rx'), limpia * 30)
    mix(ch, ('ant1.L', 'fwd'), limpia * 30)
    mix(ch, ('ant1.L', 'left'), -limpia * 15)
    mix(ch, ('head', 'left'), limpia * 10)
    mix(ch, ('head', 'up'), -limpia * 8)
    sacude = T([(66, 0, 'io'), (70, 1, 'out'), (84, 1, 'io'), (90, 0, 'io')], f)
    serpentea(ch, f * 2.0, 8 * sacude)                    # la sacudida recorre el cuerpo hasta la cola
    mix(ch, ('hips', 'roll'), sacude * 6 * sin(f * 2.2))
    cola(ch, f * 2.2 * sacude + f * 0.3, 3 + 6 * sacude)
    onda(ch, f * 0.4, 4.0, 3.0)
    garras(ch, 5, 0, 15 * (1 - chasquido(f, 30, 6)) * (1 - limpia))
    return ch


def shield(f, n):
    ch = {}
    rueda(ch, 1.0)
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
    serpentea(ch, f * 0.9, 12 * lado)
    onda(ch, f * 2.0, 14 * min(1.0, 3 * lado), 12 * min(1.0, 3 * lado))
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


IC.hornear_todo(ANIMS, GLB, RENDERS, TAG)
