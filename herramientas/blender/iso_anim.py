"""(ISOPOD PUP) Set de animaciones PROPIO del isopodo marino + exportacion del .glb.

Mismos NOMBRES que el resto de criaturas (el duelo y el laboratorio los usan), pero movimientos de isopodo:
  idle 4 s (bucle)      respira, rema despacio con las patas en onda, antenas tanteando, la boca le late
  walk 1 s (bucle)      paso de tripode: tres patas a la vez (1 y 3 de un lado + 2 del otro), cuerpo meciendose
  attack0 2.4 s         VENTOSA: se echa atras y se lanza con la boca estirada; chupa a 0.96 s
  ataque_pisoton 3.2 s  RODILLO: se enrosca en bola, rueda hacia delante (golpe a 1.52 s) y vuelve rodando
  ataque_latido 2.8 s   CHORRO: se levanta sobre las patas de atras, la boca late cargandose y escupe a 1.44 s
  ataque_sobrecarga 3.6 s BOLA SISMICA: en bola, salta dando una voltereta y cae de golpe a 1.76 s
  impact 1.4 s          sacudida hacia atras, antenas y patas descontroladas
  victory 4 s           tres saltitos dando una vuelta entera y saluda con las patas de delante
  defeat 3.6 s          se tambalea, cae panza arriba y patalea hasta quedarse quieto
  idle_action 3.6 s     tantea con las antenas, se limpia una con la pata y se sacude el agua
  shield 1 s (bucle)    enroscado en bola acorazada
  dodge 0.9 s           se escabulle de lado y vuelve
Los instantes de golpe van en criaturas/propias/isopod_pup.rayos.json ("_golpes").
Canales de anim_v2.Rig: (hueso,'up'|'fwd'|'left'|'roll') en grados, (root,'wx'|'wy'|'wz') en metros
(wy + = hacia atras), (boca,'locy') estira el morro. Patas: 'fwd' + la lleva adelante, 'left' + la abre hacia
+X (en las .L la levanta, en las .R la baja). Antenas igual ('fwd' + inclina la punta hacia delante).
Uso: blender --background isopod_pup_trabajo.blend --python iso_anim.py -- <salida.glb> [dir_renders|-]
"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim_v2 as A
import fase1_pulir as P

args = sys.argv[sys.argv.index('--') + 1:]
GLB = args[0]
RENDERS = args[1] if len(args) > 1 and args[1] != '-' else None
FPS = 25
T = A.track
sin, cos, PI2 = math.sin, math.cos, 2 * math.pi

arm = bpy.data.objects['Iso_rig']
ob = bpy.data.objects['Iso']
bpy.context.scene.render.fps = FPS
rig = A.Rig(arm)
LADOS = (('L', 1), ('R', -1))


def mix(d, k, v):
    d[k] = d.get(k, 0.0) + v


def respira(ch, f, n, amp=1.0, vueltas=1):
    fa = PI2 * vueltas * f / n
    mix(ch, ('hips', 'up'), 1.2 * amp * sin(fa))
    mix(ch, ('spine', 'up'), 1.0 * amp * sin(fa - 0.5))
    mix(ch, ('head', 'up'), 1.5 * amp * sin(fa - 1.0))
    mix(ch, ('root', 'wz'), 0.003 * amp * sin(fa))
    return fa


def remar(ch, fase, amp, lift=0.0):
    """onda metacronal: cada par de patas rema un poco despues del de delante (como bajo el agua)"""
    for i in (1, 2, 3):
        for lado, sg in LADOS:
            ph = fase - 0.9 * (i - 1) + (0.0 if lado == 'L' else math.pi)
            mix(ch, (f'pata{i}.{lado}', 'fwd'), amp * sin(ph))
            mix(ch, (f'pata{i}.{lado}', 'left'), sg * lift * max(0.0, cos(ph)))
            mix(ch, (f'pie{i}.{lado}', 'fwd'), 0.6 * amp * sin(ph - 0.6))


def antenas(ch, fase, amp, abre=0.0, fwd=0.0):
    for lado, sg in LADOS:
        ph = fase + (0.0 if lado == 'L' else 1.7)
        mix(ch, (f'ant1.{lado}', 'fwd'), fwd + amp * sin(ph))
        mix(ch, (f'ant2.{lado}', 'fwd'), 0.5 * fwd + 1.3 * amp * sin(ph - 0.8))
        mix(ch, (f'ant1.{lado}', 'left'), sg * (abre + 0.6 * amp * sin(0.7 * ph + 0.4)))


def cola(ch, fase, amp, sube=0.0):
    for k in (1, 2, 3):
        mix(ch, (f'tail{k}', 'left'), amp * (0.4 + 0.3 * k) * sin(fase - 0.7 * k))
        mix(ch, (f'tail{k}', 'up'), sube * (0.5 + 0.25 * k))


def bola(ch, k):
    """se enrosca: cabeza y cola por debajo, patas recogidas, antenas pegadas. k 0..1"""
    mix(ch, ('spine', 'up'), -48 * k)
    mix(ch, ('head', 'up'), -72 * k)
    mix(ch, ('tail1', 'up'), -38 * k)
    mix(ch, ('tail2', 'up'), -55 * k)
    mix(ch, ('tail3', 'up'), -60 * k)
    mix(ch, ('hips', 'up'), 18 * k)                     # el tronco se arquea: la bola queda redonda
    mix(ch, ('root', 'wy'), -0.04 * k)
    for i, d in ((1, -25), (2, 0), (3, 25)):
        for lado, sg in LADOS:
            mix(ch, (f'pata{i}.{lado}', 'fwd'), d * k)
            mix(ch, (f'pata{i}.{lado}', 'left'), -sg * 35 * k)
            mix(ch, (f'pie{i}.{lado}', 'left'), -sg * 40 * k)
    for lado, sg in LADOS:
        mix(ch, (f'ant1.{lado}', 'fwd'), -45 * k)
        mix(ch, (f'ant1.{lado}', 'left'), -sg * 15 * k)
        mix(ch, (f'ant2.{lado}', 'fwd'), -40 * k)


def temblor(f, amp, vel=2.3):
    return amp * sin(f * vel) * cos(f * vel * 0.37)


def boca_late(ch, f, amp, vel=0.9):
    mix(ch, ('boca', 'locy'), amp * max(0.0, sin(f * vel)))


# ----------------------------------------------------------------- animaciones ----
def idle(f, n):
    ch = {}
    fa = respira(ch, f, n, 1.0, 2)
    remar(ch, PI2 * f / n * 2, 7.0, 6.0)
    antenas(ch, PI2 * f / n * 3, 7.0, abre=4.0)
    cola(ch, PI2 * f / n * 2, 4.0)
    mix(ch, ('boca', 'locy'), 0.006 * max(0.0, sin(PI2 * f / n * 4)))
    return ch


def walk(f, n):
    ch = {}
    fa = PI2 * f / n
    for i in (1, 2, 3):
        for lado, sg in LADOS:
            grupo = (i % 2 == 1) == (lado == 'L')           # tripode A: L1, R2, L3 / tripode B: R1, L2, R3
            ph = fa + (0.0 if grupo else math.pi)
            mix(ch, (f'pata{i}.{lado}', 'fwd'), 22 * sin(ph))
            mix(ch, (f'pata{i}.{lado}', 'left'), sg * 18 * max(0.0, cos(ph)))
            mix(ch, (f'pie{i}.{lado}', 'fwd'), 10 * sin(ph - 0.5))
    mix(ch, ('hips', 'left'), 3.0 * sin(fa))
    mix(ch, ('spine', 'left'), -2.0 * sin(fa - 0.4))
    mix(ch, ('head', 'left'), -2.5 * sin(fa - 0.8))
    mix(ch, ('hips', 'roll'), 2.5 * sin(fa))
    mix(ch, ('root', 'wz'), 0.008 * abs(sin(fa)))
    antenas(ch, fa * 2, 6.0, abre=4.0, fwd=8.0)
    cola(ch, fa, 5.0)
    return ch


def attack0(f, n):                     # VENTOSA: chupa a f24 (0.96 s)
    ch = {}
    respira(ch, f, n, 0.5)
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (14, 0.09, 'out'), (24, -0.32, 'snap'), (40, -0.30, 'io'), (60, 0, 'io')], f))
    mix(ch, ('hips', 'up'), T([(0, 0, 'io'), (14, 4, 'out'), (24, -6, 'snap'), (40, -4, 'io'), (60, 0, 'io')], f))
    mix(ch, ('head', 'up'), T([(0, 0, 'io'), (14, 8, 'out'), (24, -12, 'snap'), (40, -8, 'io'), (60, 0, 'io')], f))
    mix(ch, ('boca', 'locy'), T([(0, 0, 'io'), (14, -0.012, 'out'), (22, 0.05, 'snap'), (26, 0.06, 'out'),
                                (40, 0.03, 'io'), (52, 0, 'io')], f))
    if 24 <= f <= 40:                                       # chupa: la boca late rapido
        boca_late(ch, f, 0.015, 1.6)
        mix(ch, ('spine', 'up'), temblor(f, 2.5, 2.8))
    remar(ch, f * 0.5, T([(0, 4, 'io'), (14, 10, 'io'), (24, 18, 'io'), (40, 6, 'io'), (60, 4, 'io')], f), 10)
    antenas(ch, f * 0.3, 5.0, abre=T([(0, 4, 'io'), (14, 18, 'out'), (24, -6, 'snap'), (60, 4, 'io')], f),
            fwd=T([(0, 0, 'io'), (14, -20, 'out'), (24, 25, 'snap'), (60, 0, 'io')], f))
    cola(ch, f * 0.2, 3.0, sube=T([(0, 0, 'io'), (14, -8, 'out'), (24, 14, 'snap'), (60, 0, 'io')], f))
    return ch


def ataque_pisoton(f, n):              # RODILLO: rueda y golpea a f38 (1.52 s)
    ch = {}
    k = T([(0, 0, 'io'), (14, 1, 'out'), (62, 1, 'io'), (74, 0, 'out')], f)
    bola(ch, k)
    gira = T([(0, 0, 'io'), (16, 0, 'io'), (20, 25, 'out'), (38, -360, 'in'), (42, -370, 'out'), (60, 0, 'io')], f)
    mix(ch, ('hips', 'up'), gira)
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (16, 0, 'io'), (20, 0.06, 'out'), (38, -0.62, 'in'), (42, -0.60, 'out'),
                              (60, 0, 'io')], f))
    mix(ch, ('root', 'wz'), T([(0, 0, 'io'), (38, 0, 'io'), (41, 0.05, 'out'), (45, 0, 'in')], f))
    if 62 <= f <= 80:                                     # al abrirse se sacude
        mix(ch, ('hips', 'roll'), temblor(f, 6.0, 2.6) * (80 - f) / 18)
    antenas(ch, f * 0.4, 4.0 * (1 - k))
    return ch


def ataque_latido(f, n):               # CHORRO: escupe a f36 (1.44 s)
    ch = {}
    sube = T([(0, 0, 'io'), (20, 1, 'out'), (36, 1, 'io'), (40, 0.8, 'out'), (58, 0, 'io')], f)
    mix(ch, ('hips', 'up'), 26 * sube)
    mix(ch, ('spine', 'up'), 8 * sube)
    mix(ch, ('head', 'up'), T([(0, 0, 'io'), (20, 6, 'out'), (34, 10, 'io'), (37, -10, 'snap'), (48, -4, 'io'), (70, 0, 'io')], f))
    mix(ch, ('tail1', 'up'), -20 * sube)
    mix(ch, ('tail2', 'up'), -14 * sube)
    mix(ch, ('root', 'wz'), 0.05 * sube)
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (34, 0, 'io'), (38, 0.07, 'snap'), (52, 0.02, 'io'), (70, 0, 'io')], f))
    for lado, sg in LADOS:                                 # las patas de delante en el aire, remando
        mix(ch, ('pata1.%s' % lado, 'fwd'), 35 * sube + 12 * sube * sin(f * 0.5))
        mix(ch, ('pata1.%s' % lado, 'left'), sg * 10 * sube)
        mix(ch, ('pata2.%s' % lado, 'fwd'), 15 * sube)
    carga = T([(0, 0, 'io'), (8, 0.004, 'io'), (32, 0.02, 'in'), (34, -0.01, 'snap'), (37, 0.055, 'snap'),
               (46, 0.03, 'io'), (60, 0, 'io')], f)
    mix(ch, ('boca', 'locy'), carga)
    if 8 <= f <= 34:
        boca_late(ch, f, 0.004 + 0.012 * (f - 8) / 26, 0.6 + 1.2 * (f - 8) / 26)
        mix(ch, ('spine', 'roll'), temblor(f, 2.0 * (f - 8) / 26, 3.0))
    antenas(ch, f * 0.35, 6.0, abre=T([(0, 4, 'io'), (30, 20, 'io'), (37, 30, 'snap'), (70, 4, 'io')], f),
            fwd=T([(0, 0, 'io'), (30, -25, 'io'), (37, -35, 'snap'), (70, 0, 'io')], f))
    cola(ch, f * 0.3, 4.0)
    return ch


def ataque_sobrecarga(f, n):           # BOLA SISMICA: cae a f44 (1.76 s)
    ch = {}
    k = T([(0, 0, 'io'), (16, 1, 'out'), (66, 1, 'io'), (80, 0, 'out')], f)
    bola(ch, k)
    mix(ch, ('root', 'wz'), T([(0, 0, 'io'), (18, -0.03, 'out'), (22, 0, 'out'), (33, 0.55, 'out'), (44, 0, 'in'),
                              (48, 0.06, 'out'), (53, 0, 'in')], f))
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (22, 0, 'io'), (44, -0.40, 'io'), (66, -0.40, 'io'), (86, 0, 'io')], f))
    mix(ch, ('hips', 'up'), T([(0, 0, 'io'), (22, 0, 'io'), (42, -360, 'io'), (44, -360, 'io')], f))
    if 44 <= f <= 60:                                     # el golpe retumba en el caparazon
        mix(ch, ('hips', 'roll'), temblor(f, 5.0, 3.1) * (60 - f) / 16)
    if 14 <= f <= 22:
        mix(ch, ('spine', 'roll'), temblor(f, 3.0, 3.5))
    antenas(ch, f * 0.4, 4.0 * (1 - k))
    return ch


def impact(f, n):
    ch = {}
    g = T([(0, 0, 'io'), (3, 1, 'snap'), (12, 0.4, 'out'), (35, 0, 'io')], f)
    mix(ch, ('root', 'wy'), 0.10 * g)
    mix(ch, ('hips', 'up'), 12 * g)
    mix(ch, ('spine', 'up'), 6 * g)
    mix(ch, ('head', 'up'), 18 * g)
    mix(ch, ('hips', 'roll'), 6 * g * sin(f * 0.9))
    mix(ch, ('boca', 'locy'), -0.01 * g)
    remar(ch, f * 1.2, 18 * g, 15 * g)
    antenas(ch, f * 1.1, 14 * g, abre=25 * g, fwd=-30 * g)
    cola(ch, f * 0.9, 8 * g, sube=20 * g)
    return ch


def victory(f, n):
    ch = {}
    respira(ch, f, n, 1.0, 3)
    for c in (6, 26, 46):                                 # tres saltitos
        mix(ch, ('root', 'wz'), T([(c, 0, 'io'), (c + 7, 0.16, 'out'), (c + 14, 0, 'in'), (c + 17, 0, 'io')], f))
        mix(ch, ('hips', 'up'), T([(c - 3, 0, 'io'), (c, -6, 'io'), (c + 6, 8, 'out'), (c + 14, -6, 'in'), (c + 18, 0, 'io')], f))
    mix(ch, ('root', 'roll'), T([(0, 0, 'io'), (6, 0, 'io'), (60, 360, 'io')], f))
    final = T([(62, 0, 'io'), (72, 1, 'out'), (92, 1, 'io'), (100, 0, 'io')], f)
    mix(ch, ('hips', 'up'), 22 * final)
    mix(ch, ('tail1', 'up'), -16 * final)
    mix(ch, ('root', 'wz'), 0.04 * final)
    for lado, sg in LADOS:                                # saluda con las de delante
        mix(ch, ('pata1.%s' % lado, 'fwd'), final * (35 + 20 * sin(f * 0.7 + (0 if lado == 'L' else 2.0))))
        mix(ch, ('pata1.%s' % lado, 'left'), sg * final * 25)
    remar(ch, f * 0.45, 10 * (1 - final), 10)
    antenas(ch, f * 0.9, 12.0, abre=12.0)
    cola(ch, f * 0.5, 9.0, sube=6 * final)
    mix(ch, ('boca', 'locy'), 0.012 * max(0.0, sin(f * 0.5)))
    return ch


def defeat(f, n):
    ch = {}
    mareo = T([(0, 0, 'io'), (10, 1, 'io'), (34, 1, 'io'), (40, 0, 'io')], f)
    mix(ch, ('hips', 'roll'), mareo * 12 * sin(f * 0.35))
    mix(ch, ('head', 'left'), mareo * 10 * sin(f * 0.35 - 0.8))
    vuelta = T([(34, 0, 'io'), (48, 180, 'in'), (52, 172, 'out'), (56, 180, 'io')], f)
    mix(ch, ('hips', 'roll'), vuelta)
    mix(ch, ('root', 'wz'), T([(34, 0, 'io'), (42, 0.14, 'out'), (48, 0.03, 'in'), (52, 0.06, 'out'), (56, 0.03, 'io')], f))
    patalea = T([(48, 0, 'io'), (54, 1, 'out'), (74, 0.6, 'io'), (90, 0, 'io')], f)
    for i in (1, 2, 3):
        for lado, sg in LADOS:
            ph = f * 0.9 + i * 1.3 + (0 if lado == 'L' else 2.1)
            mix(ch, (f'pata{i}.{lado}', 'fwd'), patalea * 28 * sin(ph))
            mix(ch, (f'pie{i}.{lado}', 'fwd'), patalea * 22 * sin(ph - 0.7))
    caido = T([(48, 0, 'io'), (90, 1, 'io')], f)
    antenas(ch, f * 0.6, 6 * (1 - caido), abre=20 * caido, fwd=-20 * caido)
    mix(ch, ('head', 'up'), -10 * caido)
    cola(ch, f * 0.4, 3 * (1 - caido), sube=-10 * caido)
    return ch


def idle_action(f, n):
    ch = {}
    respira(ch, f, n, 0.8, 2)
    tantea = T([(0, 0, 'io'), (12, 1, 'out'), (34, 1, 'io'), (42, 0, 'io')], f)
    mix(ch, ('hips', 'up'), 10 * tantea)
    mix(ch, ('head', 'up'), 6 * tantea + 6 * tantea * sin(f * 0.4))
    mix(ch, ('head', 'left'), 12 * tantea * sin(f * 0.22))
    antenas(ch, f * 0.55, 6 + 10 * tantea, abre=8 + 10 * tantea, fwd=15 * tantea)
    boca_late(ch, f, 0.008 * tantea, 1.4)
    limpia = T([(38, 0, 'io'), (46, 1, 'out'), (62, 1, 'io'), (68, 0, 'io')], f)
    mix(ch, ('pata1.L', 'fwd'), limpia * (55 + 10 * sin(f * 1.3)))     # se peina la antena izquierda
    mix(ch, ('pata1.L', 'left'), limpia * 30)
    mix(ch, ('pie1.L', 'fwd'), limpia * 30)
    mix(ch, ('ant1.L', 'fwd'), limpia * 25)
    mix(ch, ('ant1.L', 'left'), -limpia * 15)
    mix(ch, ('head', 'left'), limpia * 8)
    sacude = T([(66, 0, 'io'), (70, 1, 'out'), (84, 1, 'io'), (90, 0, 'io')], f)   # se sacude el agua
    mix(ch, ('hips', 'roll'), sacude * 9 * sin(f * 2.2))
    mix(ch, ('spine', 'roll'), sacude * 7 * sin(f * 2.2 - 0.6))
    mix(ch, ('head', 'roll'), sacude * 6 * sin(f * 2.2 - 1.2))
    cola(ch, f * 2.2 * sacude + f * 0.3, 4 + 8 * sacude)
    remar(ch, f * 0.4, 5.0, 4.0)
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
    mix(ch, ('root', 'wx'), 0.28 * lado)
    mix(ch, ('hips', 'roll'), -10 * lado)
    mix(ch, ('hips', 'left'), 12 * lado)
    mix(ch, ('head', 'left'), -10 * lado)
    for i in (1, 2, 3):
        for l, sg in LADOS:
            ph = f * 1.6 + (0 if (i % 2 == 1) == (l == 'L') else math.pi)
            mix(ch, (f'pata{i}.{l}', 'fwd'), 18 * sin(ph) * min(1.0, 3 * lado))
            mix(ch, (f'pata{i}.{l}', 'left'), sg * 16 * max(0.0, cos(ph)) * min(1.0, 3 * lado))
    antenas(ch, f * 0.8, 8.0, abre=10 * lado, fwd=-15 * lado)
    cola(ch, f * 0.8, 6.0 * lado)
    return ch


ANIMS = [  # nombre, funcion, segundos, bucle
    ('idle', idle, 4.0, True), ('walk', walk, 1.0, True), ('attack0', attack0, 2.4, False),
    ('ataque_pisoton', ataque_pisoton, 3.2, False), ('ataque_latido', ataque_latido, 2.8, False),
    ('ataque_sobrecarga', ataque_sobrecarga, 3.6, False), ('impact', impact, 1.4, False),
    ('victory', victory, 4.0, False), ('defeat', defeat, 3.6, False), ('idle_action', idle_action, 3.6, False),
    ('shield', shield, 1.0, True), ('dodge', dodge, 0.9, False),
]


def secundario(frames, bucle):
    """inercia: las antenas y el abanico de la cola se quedan atras cuando el cuerpo cabecea o salta"""
    n = len(frames)
    cab = [-(fr.get(('head', 'up'), 0) + fr.get(('spine', 'up'), 0) + fr.get(('hips', 'up'), 0)) for fr in frames]
    sal = [fr.get(('root', 'wz'), 0.0) * 400 for fr in frames]
    for serie, destino in ((cab, ('ant', 'fwd')), (sal, ('tail', 'up'))):
        if bucle:
            muelle = A.spring(serie * 3, k=0.16, damp=0.70)[n:2 * n]
        else:
            muelle = A.spring(serie, k=0.16, damp=0.70)
        for i, fr in enumerate(frames):
            atras = max(-30.0, min(30.0, muelle[i] - serie[i]))
            if destino[0] == 'ant':
                for l, _ in LADOS:
                    mix(fr, ('ant1.' + l, 'fwd'), 0.5 * atras)
                    mix(fr, ('ant2.' + l, 'fwd'), 0.8 * atras)
            else:
                mix(fr, ('tail2', 'up'), 0.4 * atras)
                mix(fr, ('tail3', 'up'), 0.7 * atras)


def zmin():
    dg = bpy.context.evaluated_depsgraph_get()
    oe = ob.evaluated_get(dg)
    m = oe.to_mesh()
    z = min((ob.matrix_world @ v.co).z for v in m.vertices)
    oe.to_mesh_clear()
    return z


def hornear(nombre, fn, seg, bucle):
    """('root','wz') es la ALTURA SOBRE EL SUELO (saltos), no un desplazamiento: cada fotograma se
    mide la malla deformada y se apoya el punto mas bajo justo en z=0 (ni flota en bola ni se hunde
    al levantarse o al quedar panza arriba)."""
    n = int(round(seg * FPS))
    ad = arm.animation_data_create()
    old = bpy.data.actions.get(nombre)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(nombre)
    act.use_fake_user = True
    ad.action = act
    frames = [fn(f, n) for f in range(n if bucle else n + 1)]
    secundario(frames, bucle)
    if bucle:
        frames.append(dict(frames[0]))
    scn = bpy.context.scene
    for f, chans in enumerate(frames):
        aire = max(0.0, chans.pop(('root', 'wz'), 0.0))
        rig.apply(f + 1, chans)
        scn.frame_set(f + 1)
        chans[('root', 'wz')] = aire - zmin()
        rig.apply(f + 1, chans)
    return act


def suelo(act, cada=2):
    """z minima de la malla deformada a lo largo de la animacion (para no meterse en el suelo)"""
    arm.animation_data.action = act
    scn = bpy.context.scene
    lo, peor = 9.0, 0
    f0, f1 = map(int, act.frame_range)
    for f in range(f0, f1 + 1, cada):
        scn.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        m = ob.evaluated_get(dg).to_mesh()
        z = min((ob.matrix_world @ v.co).z for v in m.vertices)
        ob.evaluated_get(dg).to_mesh_clear()
        if z < lo:
            lo, peor = z, f
    return lo, peor


acts = {}
for nombre, fn, seg, bucle in ANIMS:
    acts[nombre] = hornear(nombre, fn, seg, bucle)
    z, f = suelo(acts[nombre])
    print('[iso] %-18s %3d fotogramas  z min %+.3f (f%d)' % (nombre, int(seg * FPS), z, f))

if RENDERS:
    scn = bpy.context.scene
    scn.render.engine = 'BLENDER_EEVEE'
    scn.render.resolution_x, scn.render.resolution_y = 360, 240
    from mathutils import Vector, Euler
    for o in [o for o in scn.objects if o.type in ('CAMERA', 'LIGHT')]:
        bpy.data.objects.remove(o, do_unlink=True)
    w = bpy.data.worlds.new('w'); scn.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.12, 0.14, 0.2, 1)
    ld = bpy.data.lights.new('s', 'SUN'); ld.energy = 3.5
    lo_ = bpy.data.objects.new('s', ld); scn.collection.objects.link(lo_)
    lo_.rotation_euler = Euler((math.radians(50), 0, math.radians(35)))
    cd = bpy.data.cameras.new('c'); cam = bpy.data.objects.new('c', cd); scn.collection.objects.link(cam)
    scn.camera = cam; cd.lens = 45
    c = Vector((0, -0.15, 0.25))
    cam.location = c + Vector((-0.9, -0.55, 0.35)).normalized() * 2.2
    cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0))
    for nombre, fn, seg, bucle in ANIMS:
        arm.animation_data.action = acts[nombre]
        n = int(round(seg * FPS))
        for i in range(6):
            scn.frame_set(1 + int(i * n / 5))
            scn.render.filepath = os.path.join(RENDERS, '%s_%d.png' % (nombre, i))
            bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(bpy.data.objects['Plane'], do_unlink=True)

arm.animation_data.action = acts['idle']
bpy.context.scene.frame_set(1)
P.export(arm, ob, GLB)
bpy.ops.wm.save_mainfile()
print('[iso] glb ->', GLB)
