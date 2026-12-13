"""(SKYLANCE, pez volador) Las 12 animaciones del Lightdrog en version pez volador + exportacion del .glb.

Mismos NOMBRES y DURACIONES que el Lightdrog (el duelo, el laboratorio y los rayos las usan igual):
  idle 5.4 s (bucle)   flota en el sitio con aleteos lentos, respira con la boca
  walk 1 s (bucle)     aleteo rapido y el cuerpo ondulando como al nadar
  attack0 4 s          SALTO RELAMPAGO -> embestida: se echa atras y se lanza con el pico; muerde a 1.05 s
  ataque_pisoton 3 s   PISOTON -> coletazo: sube, se da la vuelta y golpea con la cola a 1.3 s
  ataque_latido 3 s    LATIDO -> abre las alas, se carga temblando y escupe un chorro a 1.65 s
  ataque_sobrecarga 4 s se envuelve en las alas, revienta a 1.05 s (ola) y tiembla
  impact 2 s           sacudida hacia atras con las alas descontroladas
  victory 6 s          sube, da un tonel (barrel roll) y aletea feliz con la boca abierta
  defeat 4.6 s         mareado, pierde el aleteo y cae al suelo de lado
  idle_action 4 s      se luce: gira en el aire y ruge
  shield 1 s (bucle)   se envuelve con las alas por delante
  dodge 1 s            se aparta hacia atras ladeandose y vuelve
  ataque_cuchillas 2.4 s TAJO DE ALETAS (su ataque rapido): despliega las alas como cuchillas rigidas, se lanza
                       girando en tonel y raja al rival al pasar a 0.88 s; sigue de largo y vuelve
Canales semanticos de anim_v2.Rig: (hueso,'up'|'left'|'roll') en grados y (root,'wx'|'wy'|'wz') en metros.
En este rig: jaw 'up' + cierra / - abre; ala 'up' sube el ala; ala.L 'left' + la lleva hacia delante
(ala.R al reves); hips orienta TODO el cuerpo (up = morro arriba, left = gira, roll = tonel).

Uso: blender --background pez_rig.blend --python pez_anim.py -- <salida.glb> [dir_renders|-] [pup|colt|max|dark]
"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim_v2 as A
import fase1_pulir as P

args = sys.argv[sys.argv.index('--') + 1:]
GLB = args[0]
RENDERS = args[1] if len(args) > 1 and args[1] != '-' else None
PERFIL = args[2] if len(args) > 2 else 'pup'
# lo que baja el cuerpo al caer derrotado (hasta apoyar el vientre en el suelo) segun la fase
CAIDA = {'pup': 0.42, 'colt': 0.48, 'max': 0.18, 'dark': 0.12}[PERFIL]
# y cuanto se pliega hacia atras el lobulo inferior de la cola al tumbarse (el del Colt es mas largo)
LOBULO = {'pup': 80.0, 'colt': 105.0, 'max': 95.0, 'dark': 0.0}[PERFIL]
# el Max tiene el cuerpo muy bajo (z 0.37, las aletas de debajo de la cabeza tocan el suelo) y alas enormes: todo
# un poco mas alto, si no al aletear y en los ataques se mete en el suelo
ELEVA = {'pup': 0.0, 'colt': 0.0, 'max': 0.20, 'dark': 0.22}[PERFIL]   # el oscuro: aletas de abajo casi en el suelo
# en el tonel del Tajo de aletas un ala queda vertical hacia abajo: sube lo que mide (media envergadura)
TONEL_SUBE = {'pup': 0.32, 'colt': 0.05, 'max': 0.6, 'dark': 0.0}[PERFIL]
# el Colt viene modelado como un platano: el morro sube ~22 grados y la cola cae ~40 justo detras de la cadera.
# Pose base que lo endereza (se suma a TODAS las animaciones). Calculada con las alturas de los huesos en reposo:
# hips baja el morro (y sube la cola entera); spine/neck/head devuelven la cabeza a la horizontal y la cadena de
# la cola se levanta tras la cadera y se relaja al final (era una S), para que todo quede casi en linea.
# Al final, tail3/tail4 suben la aleta de la cola ~30 grados sobre eso para que quede una horquilla simetrica (antes
# el lobulo de abajo colgaba casi vertical y el de arriba iba tumbado hacia atras).
# El lobulo inferior de la aleta (cola_inf) cuelga de tail2: gira lo mismo que tail3 + tail4 (1.6), si no las dos
# mitades de la aleta se separan y la membrana de arriba se arruga
RECTO = {
    'colt': {('hips', 'up'): -17.8, ('spine', 'up'): 7.7, ('neck', 'up'): 2.1, ('head', 'up'): 6.6,
             ('tail1', 'up'): 12.9, ('tail2', 'up'): 5.3, ('tail3', 'up'): -1.4, ('tail4', 'up'): 3.0,
             ('cola_inf', 'up'): 1.6},
}.get(PERFIL, {})
FPS = 25
T = A.track
sin, cos, PI2 = math.sin, math.cos, 2 * math.pi

arm = bpy.data.objects['Pez_rig']
ob = bpy.data.objects['Pez']
bpy.context.scene.render.fps = FPS
# en reposo la boca venia entreabierta (cerrar 12 como mucho); si pez_cerrar_boca.py ya la cerro, casi nada
arm['mandibula_cierre_max'] = 1.0 if 'boca_cerrada_grados' in arm else 12.0
rig = A.Rig(arm)

ALTO = 0.12                               # flota un poco sobre el suelo
PERIODO = 135 / 4.0                       # aleteo tranquilo: 4 por cada idle


def mix(d, k, v):
    d[k] = d.get(k, 0.0) + v


def alas(ch, fase, amp, base=0.0, barrido=0.0, pliegue=0.0, asim=0.0):
    """ala1 manda y ala2/ala3 llegan tarde (efecto latigo). pliegue + dobla las puntas hacia abajo;
    asim: un ala mas arriba que la otra (en grados)."""
    for side, sg in (('L', 1), ('R', -1)):
        b = base + asim * sg
        mix(ch, (f'ala1.{side}', 'up'), b + amp * sin(fase))
        mix(ch, (f'ala2.{side}', 'up'), 0.2 * b + 0.40 * amp * sin(fase - 0.7) - 0.5 * pliegue)
        mix(ch, (f'ala3.{side}', 'up'), 0.1 * b + 0.35 * amp * sin(fase - 1.3) - pliegue)
        mix(ch, (f'ala1.{side}', 'left'), sg * barrido)


def aletas(ch, fase, amp):
    """aletas pelvicas y lobulo de la cola: pequeno aleteo de equilibrio"""
    mix(ch, ('aleta_pel.L', 'up'), amp * sin(fase + 1.0))
    mix(ch, ('aleta_pel.R', 'up'), amp * sin(fase + 1.0))


def ondula(ch, fase, amp):
    """onda de nado que viaja de la cabeza a la cola"""
    mix(ch, ('spine', 'left'), 0.25 * amp * sin(fase))
    for k in range(5):
        mix(ch, (f'tail{k + 1}', 'left'), amp * (0.45 + 0.2 * k) * sin(fase - 0.8 * (k + 1)))
    mix(ch, ('cola_inf', 'left'), amp * 0.6 * sin(fase - 2.0))


def flotar(ch, f, amp=22.0, periodo=PERIODO, alto=ALTO, sube=0.035, onda=5.0):
    """vuelo suspendido: aleteo + el cuerpo sube un poco tras cada bajada del ala"""
    fa = PI2 * f / periodo
    alas(ch, fa, amp, base=6.0)
    aletas(ch, fa, 8.0)
    ondula(ch, fa * 0.5, onda)
    mix(ch, ('root', 'wz'), alto + sube * sin(fa - 0.9))
    mix(ch, ('hips', 'up'), 2.0 * sin(fa - 1.6))
    return fa


def temblor(f, amp, vel=2.3):
    return amp * sin(f * vel) * cos(f * vel * 0.37)


# ----------------------------------------------------------------- animaciones ----
def idle(f, n):
    ch = {}
    ph = PI2 * f / n
    flotar(ch, f)
    mix(ch, ('hips', 'left'), 4.0 * sin(ph))
    mix(ch, ('head', 'left'), 3.0 * sin(2 * ph + 1.0))
    mix(ch, ('head', 'up'), 2.0 * sin(3 * ph))
    mix(ch, ('jaw', 'up'), -3.0 - 3.0 * (0.5 + 0.5 * sin(2 * ph)))     # respira por la boca
    return ch


def walk(f, n):
    ch = {}
    ph = PI2 * f / n
    alas(ch, 2 * ph, 36.0, base=4.0)
    aletas(ch, 2 * ph, 12.0)
    ondula(ch, ph, 13.0)
    mix(ch, ('root', 'wz'), ALTO + 0.045 * sin(2 * ph - 0.9))
    mix(ch, ('hips', 'up'), -6.0 + 2.5 * sin(2 * ph - 1.6))
    mix(ch, ('head', 'left'), -2.5 * sin(ph))
    mix(ch, ('jaw', 'up'), -3.0)
    return ch


def attack0(f, n):
    """embestida con el pico: muerde a los 1.05 s (fotograma 26)"""
    ch = {}
    amp = T([(0, 22, 'io'), (10, 40, 'io'), (16, 10, 'io'), (30, 10, 'io'), (45, 30, 'io'), (90, 22, 'io')], f)
    flotar(ch, f, amp=amp)
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (12, 0.28, 'out'), (25, -0.95, 'snap'), (30, -0.85, 'out'),
                               (58, 0.0, 'io')], f))
    mix(ch, ('root', 'wz'), T([(0, 0, 'io'), (12, 0.10, 'out'), (25, 0.0, 'in'), (32, 0.03, 'out'), (58, 0, 'io')], f))
    mix(ch, ('hips', 'up'), T([(0, 0, 'io'), (12, 14, 'out'), (24, -14, 'in'), (32, -8, 'out'), (58, 0, 'io')], f))
    mix(ch, ('head', 'up'), T([(0, 0, 'io'), (12, 8, 'out'), (24, -6, 'in'), (40, 0, 'io')], f))
    # alas: armadas arriba al prepararse, pegadas hacia atras en la embestida
    alas(ch, 0, 0, base=T([(0, 0, 'io'), (12, 32, 'out'), (24, -10, 'in'), (36, 0, 'io')], f),
         barrido=T([(0, 0, 'io'), (12, 8, 'out'), (24, -28, 'in'), (40, 0, 'io')], f))
    mix(ch, ('jaw', 'up'), T([(0, -3, 'io'), (12, -8, 'io'), (22, -24, 'out'), (26, 10, 'snap'), (30, 6, 'out'),
                              (40, -4, 'io'), (60, -3, 'io')], f))
    # sacude la presa
    mix(ch, ('head', 'left'), T([(26, 0, 'io'), (29, 10, 'out'), (32, -9, 'io'), (35, 6, 'io'), (38, 0, 'io')], f))
    return ch


def ataque_pisoton(f, n):
    """coletazo: sube, levanta el morro y azota con la cola hacia abajo a los 1.3 s (fotograma 32)"""
    ch = {}
    amp = T([(0, 22, 'io'), (18, 42, 'io'), (30, 5, 'io'), (40, 5, 'io'), (55, 26, 'io')], f)
    flotar(ch, f, amp=amp)
    mix(ch, ('root', 'wz'), T([(0, 0, 'io'), (22, 0.34, 'out'), (32, -0.02, 'snap'), (37, 0.06, 'out'),
                               (60, 0, 'io')], f))
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (22, 0.12, 'out'), (32, -0.35, 'in'), (60, 0, 'io')], f))
    mix(ch, ('hips', 'up'), T([(0, 0, 'io'), (22, -10, 'out'), (32, 22, 'snap'), (38, 14, 'out'), (60, 0, 'io')], f))
    for k in range(5):
        mix(ch, (f'tail{k + 1}', 'up'), T([(0, 0, 'io'), (22, 14, 'out'), (31 + k * 0.4, -20, 'snap'),
                                          (38, 4, 'out'), (55, 0, 'io')], f))
    mix(ch, ('cola_inf', 'up'), T([(0, 0, 'io'), (22, 10, 'out'), (32, -12, 'snap'), (50, 0, 'io')], f))
    alas(ch, 0, 0, base=T([(0, 0, 'io'), (20, 38, 'out'), (31, -30, 'snap'), (45, 0, 'io')], f))
    mix(ch, ('jaw', 'up'), T([(0, -3, 'io'), (20, -16, 'out'), (32, 8, 'snap'), (45, -3, 'io')], f))
    mix(ch, ('hips', 'roll'), T([(32, 0, 'io'), (34, 5, 'io'), (36, -4, 'io'), (39, 0, 'io')], f))
    return ch


def ataque_latido(f, n):
    """se carga con las alas abiertas y escupe un chorro por la boca a los 1.65 s (fotograma 41)"""
    ch = {}
    carga = T([(0, 0, 'io'), (12, 1, 'out'), (40, 1, 'io'), (44, 0.4, 'out'), (55, 0.4, 'io'), (68, 0, 'io')], f)
    flotar(ch, f, amp=22 * (1 - carga) + 3 * carga)
    alas(ch, 0, 0, base=30 * carga, barrido=-8 * carga)
    tr = temblor(f, 2.5 * T([(0, 0, 'io'), (38, 1, 'in'), (41, 0, 'io')], f), vel=3.1)
    for side in ('L', 'R'):
        mix(ch, (f'ala2.{side}', 'up'), tr * 1.5)
    mix(ch, ('spine', 'left'), tr)
    mix(ch, ('hips', 'up'), T([(0, 0, 'io'), (36, 10, 'io'), (41, -6, 'snap'), (50, -3, 'out'), (68, 0, 'io')], f))
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (36, 0.1, 'io'), (41, -0.15, 'snap'), (48, 0.05, 'out'),
                               (68, 0, 'io')], f))
    mix(ch, ('jaw', 'up'), T([(0, -3, 'io'), (36, -9, 'io'), (41, -26, 'snap'), (52, -22, 'io'), (64, -3, 'io')], f))
    mix(ch, ('head', 'up'), T([(0, 0, 'io'), (36, 8, 'io'), (41, -4, 'snap'), (60, 0, 'io')], f))
    return ch


def ataque_sobrecarga(f, n):
    """se envuelve en las alas, revienta a los 1.05 s (fotograma 26) y aguanta la tormenta hasta 1.85 s"""
    ch = {}
    env = T([(0, 0, 'io'), (22, 1, 'out'), (25, 1, 'io'), (27, 0, 'snap')], f)
    abre = T([(25, 0, 'io'), (27, 1, 'snap'), (46, 1, 'io'), (70, 0, 'io')], f)
    flotar(ch, f, amp=22 * (1 - env) * (1 - abre) + 4 * abre)
    alas(ch, 0, 0, base=-8 * env + 46 * abre, barrido=34 * env - 12 * abre, pliegue=40 * env - 10 * abre)
    mix(ch, ('root', 'wz'), 0.25 * env + 0.12 * abre)
    mix(ch, ('hips', 'up'), -10 * env + 18 * abre)
    for k in range(5):
        mix(ch, (f'tail{k + 1}', 'up'), 12 * env - 6 * abre)
    mix(ch, ('jaw', 'up'), -3 + 10 * env - 26 * abre)
    tr = temblor(f, 1.5 * env + 4.0 * T([(26, 0, 'io'), (27, 1, 'snap'), (46, 1, 'io'), (52, 0, 'io')], f), vel=2.9)
    mix(ch, ('hips', 'left'), tr)
    mix(ch, ('hips', 'roll'), tr * 0.7)
    for side in ('L', 'R'):
        mix(ch, (f'ala2.{side}', 'up'), tr * 1.4)
    return ch


def impact(f, n):
    ch = {}
    golpe = T([(0, 0, 'io'), (3, 1, 'out'), (14, 0.5, 'io'), (30, 0, 'io')], f)
    flotar(ch, f, amp=22 + 10 * golpe)
    mix(ch, ('root', 'wy'), 0.24 * golpe)
    mix(ch, ('root', 'wz'), 0.02 * golpe)
    mix(ch, ('hips', 'up'), 18 * golpe)
    mix(ch, ('hips', 'roll'), T([(0, 0, 'io'), (4, -12, 'out'), (14, 6, 'io'), (26, 0, 'io')], f))
    mix(ch, ('head', 'up'), 10 * golpe)
    mix(ch, ('jaw', 'up'), -3 - 12 * golpe)
    alas(ch, 0, 0, base=28 * golpe, pliegue=-14 * golpe, asim=12 * golpe)
    return ch


def victory(f, n):
    ch = {}
    rapido = T([(0, 0, 'io'), (10, 1, 'io'), (130, 1, 'io'), (150, 0, 'io')], f)
    flotar(ch, f, amp=22 + 14 * rapido, periodo=PERIODO * (1 - 0.4 * rapido))
    mix(ch, ('root', 'wz'), T([(0, 0, 'io'), (18, 0.32, 'out'), (60, 0.30, 'io'), (75, 0.12, 'io'),
                               (88, 0.26, 'out'), (100, 0.12, 'io'), (140, 0.0, 'io')], f))
    mix(ch, ('hips', 'roll'), T([(0, 0, 'io'), (20, 0, 'io'), (52, 360, 'io')], f))      # tonel
    mix(ch, ('hips', 'up'), T([(0, 0, 'io'), (18, 12, 'out'), (55, 6, 'io'), (75, 0, 'io')], f))
    risa = T([(55, 0, 'io'), (62, 1, 'io'), (125, 1, 'io'), (140, 0, 'io')], f)
    mix(ch, ('jaw', 'up'), -3 - risa * (14 + 6 * sin(f * 1.3)))
    mix(ch, ('head', 'left'), risa * 7 * sin(f * 0.35))
    mix(ch, ('head', 'up'), risa * (6 + 3 * sin(f * 0.65)))
    return ch


def defeat(f, n):
    ch = {}
    vivo = T([(0, 1, 'io'), (30, 0.45, 'io'), (44, 0.0, 'in')], f)
    flotar(ch, f, amp=24 * vivo, alto=ALTO * vivo, sube=0.035 * vivo)
    cae = T([(0, 0, 'io'), (30, 0, 'io'), (46, 1, 'in'), (52, 0.93, 'out'), (58, 1, 'in')], f)
    mix(ch, ('root', 'wz'), -CAIDA * cae)
    mix(ch, ('root', 'wy'), 0.10 * cae)
    mareo = T([(0, 0, 'io'), (8, 1, 'io'), (40, 1, 'io'), (46, 0, 'io')], f)
    mix(ch, ('hips', 'roll'), mareo * 14 * sin(f * 0.45) + 6 * cae)
    mix(ch, ('hips', 'left'), mareo * 6 * sin(f * 0.3 + 1))
    mix(ch, ('hips', 'up'), 2 * cae)
    mix(ch, ('head', 'up'), -4 * mareo - 1 * cae)
    alas(ch, 0, 0, base=-48 * cae + 8 * mareo, pliegue=-14 * cae)
    mix(ch, ('aleta_pel.L', 'up'), 45 * cae)
    mix(ch, ('aleta_pel.R', 'up'), 45 * cae)
    mix(ch, ('cola_inf', 'up'), LOBULO * cae)
    mix(ch, ('jaw', 'up'), -3 - 10 * mareo - 8 * cae + 5 * T([(80, 0, 'io'), (110, 1, 'io')], f))
    # ultimos coletazos en el suelo
    sp = T([(58, 0, 'io'), (62, 1, 'io'), (95, 0, 'io')], f)
    for k in range(5):
        mix(ch, (f'tail{k + 1}', 'up'), sp * 8 * sin(f * 0.9 - k * 0.6) + 6 * cae)
    return ch


def idle_action(f, n):
    """se luce: gira en el aire y ruge (1.485 s = fotograma 37)"""
    ch = {}
    flotar(ch, f, amp=T([(0, 22, 'io'), (18, 36, 'io'), (52, 30, 'io'), (80, 22, 'io')], f))
    mix(ch, ('root', 'wz'), T([(0, 0, 'io'), (12, -0.05, 'io'), (30, 0.26, 'out'), (60, 0.22, 'io'), (90, 0, 'io')], f))
    mix(ch, ('root', 'left'), T([(0, 0, 'io'), (20, 0, 'io'), (52, 360, 'io')], f))
    mix(ch, ('hips', 'up'), T([(0, 0, 'io'), (12, -6, 'io'), (30, 10, 'out'), (37, 16, 'out'), (60, 0, 'io')], f))
    mix(ch, ('jaw', 'up'), T([(0, -3, 'io'), (30, -6, 'io'), (37, -26, 'snap'), (48, -22, 'io'), (60, -3, 'io')], f))
    mix(ch, ('head', 'up'), T([(30, 0, 'io'), (37, 12, 'out'), (55, 0, 'io')], f))
    return ch


def shield(f, n):
    ch = {}
    ph = PI2 * f / n
    alas(ch, 2 * ph, 3.0, base=14.0, barrido=62.0, pliegue=48.0)
    aletas(ch, 2 * ph, 5.0)
    mix(ch, ('root', 'wz'), ALTO + 0.01 * sin(2 * ph))
    mix(ch, ('hips', 'up'), 6.0)
    mix(ch, ('jaw', 'up'), 6.0)
    mix(ch, ('spine', 'left'), 1.2 * sin(4 * ph))
    for k in range(5):
        mix(ch, (f'tail{k + 1}', 'up'), 6.0)
    return ch


def dodge(f, n):
    ch = {}
    sale = T([(0, 0, 'io'), (7, 1, 'out'), (13, 1, 'io'), (24, 0, 'io')], f)
    flotar(ch, f, amp=22 + 10 * sale)
    mix(ch, ('root', 'wy'), 0.55 * sale)
    mix(ch, ('root', 'wz'), 0.12 * sale)
    mix(ch, ('hips', 'roll'), 32 * sale)
    mix(ch, ('hips', 'up'), 8 * sale)
    alas(ch, 0, 0, base=-12 * sale, barrido=-26 * sale)
    return ch


def ataque_cuchillas(f, n):
    """TAJO DE ALETAS: raja al pasar a los 0.88 s (fotograma 22)"""
    ch = {}
    rigidas = T([(0, 0, 'io'), (8, 1, 'out'), (40, 1, 'io'), (56, 0, 'io')], f)    # las alas dejan de aletear: cuchillas
    flotar(ch, f, amp=22 - 17 * rigidas)
    mix(ch, ('root', 'wy'), T([(0, 0, 'io'), (9, 0.24, 'out'), (22, -0.95, 'in'), (30, -1.2, 'out'), (58, 0, 'io')], f))
    mix(ch, ('root', 'wz'), T([(0, 0, 'io'), (9, 0.10, 'out'), (22, -0.02, 'in'), (32, 0.06, 'out'), (58, 0, 'io')], f))
    mix(ch, ('hips', 'up'), T([(0, 0, 'io'), (9, 10, 'out'), (20, -8, 'in'), (36, 0, 'io')], f))
    # se ladea cargando y entra girando en tonel: las cuchillas barren al rival y acaba la vuelta al pasar
    tonel = T([(0, 0, 'io'), (9, -35, 'out'), (22, 150, 'in'), (34, 360, 'out')], f)
    mix(ch, ('hips', 'roll'), tonel)
    mix(ch, ('root', 'wz'), TONEL_SUBE * abs(sin(math.radians(tonel))))     # con un ala hacia abajo, mas alto
    alas(ch, 0, 0, base=T([(0, 0, 'io'), (9, 20, 'out'), (20, 4, 'io'), (40, 4, 'io'), (56, 0, 'io')], f),
         barrido=T([(0, 0, 'io'), (9, 14, 'out'), (20, -8, 'in'), (40, -6, 'io'), (56, 0, 'io')], f),
         pliegue=-10 * rigidas)
    mix(ch, ('jaw', 'up'), T([(0, -3, 'io'), (9, -6, 'io'), (20, -18, 'out'), (30, -14, 'io'), (44, -3, 'io')], f))
    mix(ch, ('head', 'up'), T([(0, 0, 'io'), (9, 6, 'out'), (22, -4, 'in'), (40, 0, 'io')], f))
    ondula(ch, f * 0.5, 4.0 + 6.0 * rigidas)
    return ch


ANIMS = [  # nombre, funcion, segundos, bucle
    ('idle', idle, 5.4, True), ('walk', walk, 1.0, True), ('attack0', attack0, 4.0, False),
    ('ataque_pisoton', ataque_pisoton, 3.0, False), ('ataque_latido', ataque_latido, 3.0, False),
    ('ataque_sobrecarga', ataque_sobrecarga, 4.0, False), ('impact', impact, 2.0, False),
    ('victory', victory, 6.0, False), ('defeat', defeat, 4.6, False), ('idle_action', idle_action, 4.0, False),
    ('shield', shield, 1.0, True), ('dodge', dodge, 1.0, False),
    ('ataque_cuchillas', ataque_cuchillas, 2.4, False),
]


def hornear(nombre, fn, seg, bucle):
    n = int(round(seg * FPS))
    ad = arm.animation_data_create()
    old = bpy.data.actions.get(nombre)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(nombre)
    act.use_fake_user = True
    ad.action = act
    if bucle:
        frames = [fn(f, n) for f in range(n)]
        A._secondary(frames, True)
        frames.append(dict(frames[0]))
    else:
        frames = [fn(f, n) for f in range(n + 1)]
        A._secondary(frames, False)
    for f, chans in enumerate(frames):
        if ELEVA:
            mix(chans, ('root', 'wz'), ELEVA)
        for k, v in RECTO.items():
            mix(chans, k, v)
        rig.apply(f + 1, chans)
    return act


def suelo(act, cada=3):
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
    print('[pez] %-18s %3d fotogramas  z min %.3f (f%d)' % (nombre, int(seg * FPS), z, f))

if RENDERS:
    scn = bpy.context.scene
    scn.render.engine = 'BLENDER_EEVEE'
    scn.render.resolution_x, scn.render.resolution_y = 360, 240
    from mathutils import Vector, Euler
    w = bpy.data.worlds.new('w'); scn.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.12, 0.14, 0.2, 1)
    ld = bpy.data.lights.new('s', 'SUN'); ld.energy = 3.5
    lo_ = bpy.data.objects.new('s', ld); scn.collection.objects.link(lo_)
    lo_.rotation_euler = Euler((math.radians(50), 0, math.radians(35)))
    cd = bpy.data.cameras.new('c'); cam = bpy.data.objects.new('c', cd); scn.collection.objects.link(cam)
    scn.camera = cam; cd.lens = 32
    c = Vector((0, -0.2, 0.6))
    cam.location = c + Vector((-0.8, -0.6, 0.3)).normalized() * 3.6
    cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
    # suelo de referencia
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
print('[pez] glb ->', GLB)
