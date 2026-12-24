"""(PHANTIRE: Pup, Colt y Max) Las 12 animaciones del juego para un lagarto de lava a CUATRO PATAS, y el .glb.

  idle · walk · attack0 (Mordisco ardiente) · ataque_pisoton (Zarpazo volcanico) · ataque_latido (Aliento de fuego)
  ataque_sobrecarga (Meteoro) · impact · shield · dodge · victory · defeat · idle_action

Mismo motor que phar_anim.py: cada animacion es una funcion pose(t); los giros van en ejes del mundo relativos al padre
  rx + baja el morro / sube la cola    ry + ladea a su izquierda    rz + mira a su izquierda
Las CUATRO patas se resuelven solas (IK): cada pie dice donde esta. DL/DR delanteras, TL/TR traseras.
Las distancias estan escritas para el Pup y crecen con el tamano (a_su_tamano).
Uso: python3 phan_anim.py <rig.blend> <salida.blend> <salida.glb> [carpeta para la hoja de fotogramas]
"""
import bpy, sys, math, os
import numpy as np
from mathutils import Matrix, Quaternion

ent, sal, glb = sys.argv[1:4]
hoja = sys.argv[4] if len(sys.argv) > 4 else ''
FPS = 25
bpy.ops.wm.open_mainfile(filepath=ent)
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
ob = [o for o in bpy.data.objects if o.type == 'MESH' and 'fuego' not in o.name][0]
scn = bpy.context.scene
scn.render.fps = FPS
sin, cos, pi = math.sin, math.cos, math.pi

HB = [b.name for b in arm.data.bones]                        # padres antes que hijos
PADRE = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
REST = {b.name: np.array(b.matrix_local) for b in arm.data.bones}
CAB = {n: REST[n][:3, 3] for n in HB}
PUNTA = {b.name: np.array(b.tail_local) for b in arm.data.bones}
# piel en numpy, para medir el suelo sin preguntarle a Blender
V = np.array([v.co for v in ob.data.vertices])
W = np.zeros((len(V), len(HB)))
gi = {g.index: HB.index(g.name) for g in ob.vertex_groups}
for v in ob.data.vertices:
    for g in v.groups:
        W[v.index, gi[g.group]] = g.weight


def R(rx=0., ry=0., rz=0.):
    a, b, c = (math.radians(q) for q in (rx, ry, rz))
    X = np.array([[1, 0, 0], [0, cos(a), -sin(a)], [0, sin(a), cos(a)]])
    Y = np.array([[cos(b), 0, sin(b)], [0, 1, 0], [-sin(b), 0, cos(b)]])
    Z = np.array([[cos(c), -sin(c), 0], [sin(c), cos(c), 0], [0, 0, 1]])
    return Z @ Y @ X


def entre(u, v):
    """giro minimo que lleva u a v"""
    u, v = u / np.linalg.norm(u), v / np.linalg.norm(v)
    c = np.cross(u, v)
    d = float(u @ v)
    if d > .999999:
        return np.eye(3)
    K = np.array([[0, -c[2], c[1]], [c[2], 0, -c[0]], [-c[1], c[0], 0]])
    return np.eye(3) + K + K @ K / (1 + d)


def T(t, *p):
    """valor en t de una pista [(tiempo, valor), ...] con frenado suave en cada clave"""
    if t <= p[0][0]:
        return p[0][1]
    for (a, x), (b, y) in zip(p, p[1:]):
        if t < b:
            k = (t - a) / (b - a)
            return x + (y - x) * k * k * (3 - 2 * k)
    return p[-1][1]


PATAS = {'DL': ('arm.L', 'forearm.L', 'hand.L', 'spine'), 'DR': ('arm.R', 'forearm.R', 'hand.R', 'spine'),
         'TL': ('thigh.L', 'shin.L', 'foot.L', 'hips'), 'TR': ('thigh.R', 'shin.R', 'foot.R', 'hips')}
DE_PATA = {h for p in PATAS.values() for h in p[:3]}


class Pose(dict):
    """giros por hueso + pies + aire"""
    def __init__(s):
        s.pies = {k: [0, 0, 0, 0] for k in PATAS}            # dx, dy, alto, giro rx de la planta
        s.suelta = {k: 0. for k in PATAS}                    # 1: la pata cuelga del cuerpo (en el aire, tumbado)
        s.aire = 0.
        s.pos = [0, 0, 0]

    def g(s, hueso, rx=0, ry=0, rz=0):
        a = s.get(hueso, (0, 0, 0))
        s[hueso] = (a[0] + rx, a[1] + ry, a[2] + rz)
        return s

    def ambos(s, hueso, rx=0, ry=0, rz=0):
        return s.g(hueso + '.L', rx, ry, rz).g(hueso + '.R', rx, -ry, -rz)

    def cola(s, rx=0, rz=0, fase=0., onda=0.):
        for k in range(1, 6):
            s.g('tail%d' % k, rx, 0, rz + onda * (.5 + .22 * k) * sin(fase - .75 * k))
        return s

    def soltar(s, v, *patas):
        for k in patas or PATAS:
            s.suelta[k] = max(s.suelta[k], v)
        return s


def resolver(p, wz=0.):
    """Pose -> {hueso: (giro del mundo relativo al padre, desplazamiento)}, y las transformadas de cada hueso"""
    D, L = {}, {}

    def pon(n, w, t=np.zeros(3)):
        pr = PADRE[n]
        Ro, to = D[pr] if pr else (np.eye(3), np.zeros(3))
        Rn = Ro @ w
        D[n] = (Rn, Ro @ CAB[n] + to + t - Rn @ CAB[n])
        L[n] = (w, Ro.T @ t)

    for n in HB:
        if n in DE_PATA:
            continue
        t = np.zeros(3)
        if n == 'root':
            t = np.array([0, 0, p.aire + wz])
        elif n == 'cog':
            t = np.array(p.pos, float)
        pon(n, R(*p.get(n, (0, 0, 0))), t)
    for k, (m, c, f, pr) in PATAS.items():
        Rh, th = D[pr]
        cad = Rh @ CAB[m] + th
        su = p.suelta[k]
        # suelta: la pata girada a mano desde el cuerpo
        Rm0 = Rh @ R(*p.get(m, (0, 0, 0)))
        rod0 = cad + Rm0 @ (CAB[c] - CAB[m])
        Rc0 = Rm0 @ R(*p.get(c, (0, 0, 0)))
        tob0 = rod0 + Rc0 @ (CAB[f] - CAB[c])
        Rf0 = Rc0 @ R(*p.get(f, (0, 0, 0)))
        dx, dy, dz, giro = p.pies[k]
        plan = D['root'][0] @ (CAB[f] + [dx, dy, dz]) + D['root'][1]
        tob = plan * (1 - su) + tob0 * su
        a, b = np.linalg.norm(CAB[c] - CAB[m]), np.linalg.norm(CAB[f] - CAB[c])
        v = tob - cad
        d = np.clip(np.linalg.norm(v), abs(a - b) + .01, (a + b) * .998)
        v = v / np.linalg.norm(v)
        # el codo y la rodilla miran hacia donde miraban, girados con el cuerpo
        eje = CAB[f] - CAB[m]
        eje = eje / np.linalg.norm(eje)
        kn = CAB[c] - CAB[m]
        kn = kn - eje * (kn @ eje)
        kn = (Rh @ kn) * (1 - su) + (Rm0 @ kn) * su
        kn = kn - v * (kn @ v)
        kn = kn / np.linalg.norm(kn)
        x = (a * a - b * b + d * d) / (2 * d)
        rod = cad + v * x + kn * math.sqrt(max(a * a - x * x, 1e-9))
        Rm = entre(Rh @ (CAB[c] - CAB[m]), rod - cad) @ Rh
        pon(m, Rh.T @ Rm)
        Rc = entre(Rm @ (CAB[f] - CAB[c]), cad + v * d - rod) @ Rm
        pon(c, Rm.T @ Rc)
        Rp = D['root'][0] @ R(giro) if su < .5 else Rf0
        pon(f, Rc.T @ Rp)
    return L, D


def piel(D):
    out = np.zeros_like(V)
    for j, n in enumerate(HB):
        w = W[:, j]
        m = w > 0
        if m.any():
            out[m] += w[m, None] * (V[m] @ D[n][0].T + D[n][1])
    return out


def respira(p, t, dur, k=1., vueltas=2):
    f = 2 * pi * vueltas * t / dur
    p.pos[2] += -.003 * k + .003 * k * sin(f)
    p.g('spine', 1.2 * k * sin(f - .4)).g('neck', -1.2 * k * sin(f - .7)).g('head', -1.6 * k * sin(f - 1.)).g('jaw', -4 * k + 3 * k * sin(f - .6))
    return f


# ================================================================ las animaciones
def idle(t, d=4.):
    p = Pose()
    f = respira(p, t, d)
    s = sin(2 * pi * t / d)
    p.pos[0] = .008 * s                                      # cambia el peso de un lado a otro
    p.g('hips', 0, 1.2 * s, 1.5 * s).g('spine', 0, -1.6 * s, 2.5 * s).g('head', 0, -4 * sin(2 * pi * t / d + .9), 7 * sin(2 * pi * t / d + .5))
    p.cola(1.5 * sin(f - .5), 0, 2 * pi * t / d, 10)
    return p


def paso(p, k, a, largo, alto):
    """un paso: a en [0, 2pi). La primera mitad en el aire hacia delante, la segunda apoyado"""
    a %= 2 * pi
    if a < pi:
        q = a / pi
        p.pies[k] = [0, largo * (.5 - q * q * (3 - 2 * q)), alto * sin(a), 20 * cos(a)]
    else:
        p.pies[k] = [0, largo * (-.5 + (a - pi) / pi), 0, 0]


def walk(t, d=.96):
    """trote de lagarto: las patas en diagonal y el cuerpo serpenteando"""
    p = Pose()
    f = 2 * pi * t / d
    for k, o in (('DL', 0), ('TR', .35), ('DR', pi), ('TL', pi + .35)):
        paso(p, k, f + o, .088, .034)
    p.pos[2] = -.010 + .005 * cos(2 * f)
    p.pos[0] = .007 * sin(f)
    p.g('hips', 0, 3 * sin(f), 8 * cos(f)).g('spine', 1.5 * cos(2 * f), -4 * sin(f), -15 * cos(f)).g('neck', 0, 0, 5 * cos(f)).g('head', 2 * cos(2 * f + .6), 2 * sin(f), 4 * cos(f))
    p.g('jaw', -5 + 2 * cos(2 * f)).cola(1.5 * cos(2 * f), 0, f + .9, 13)
    return p


def attack0(t, d=2.4):
    """MORDISCO ARDIENTE: se agazapa moviendo la cola, salta con las fauces abiertas y cierra (0,84 s)"""
    p = Pose()
    respira(p, t, d, .4)
    ag = T(t, (0, 0), (.36, 1), (.54, 1), (.70, 0))
    la = T(t, (.54, 0), (.80, 1), (1.02, 1), (1.55, 0))
    p.pos[2] += -.040 * ag - .012 * la
    p.pos[1] += .050 * ag - .105 * la
    p.g('hips', 5 * ag - 5 * la).g('spine', 5 * ag + 2 * la).g('neck', 8 * ag - 9 * la).g('head', -8 * ag - 10 * la)
    p.g('jaw', T(t, (0, 0), (.4, -8), (.74, 34), (.80, 36), (.86, -16), (1.15, -16), (1.55, 0)))
    menea = T(t, (.2, 0), (.34, 1), (.52, 1), (.62, 0))      # culito de gato antes de saltar
    p.g('hips', 0, 5 * menea * sin(t * 26), 3 * menea * sin(t * 26))
    sac = T(t, (.86, 0), (.92, 1), (1.24, 0))
    p.g('neck', 0, 0, 13 * sac * sin(t * 32)).g('head', 0, 17 * sac * sin(t * 32 + .5), 12 * sac * sin(t * 32 + .7))
    sa = 4 * la * (1 - la) if t < 1. else 0
    for k, dy in (('DL', -.085), ('DR', -.060)):
        p.pies[k] = [0, dy * la, .055 * sa, 18 * sa]
    for k, dy in (('TL', -.015), ('TR', .02)):
        p.pies[k] = [0, dy * la, 0, 14 * la]
    p.cola(-2 * ag + 5 * la, 0, t * 11, 6 + 9 * ag)
    return p


def ataque_pisoton(t, d=2.8):
    """ZARPAZO VOLCANICO: se alza sobre las patas de atras y estampa las dos zarpas: el suelo se raja (1,40 s)"""
    p = Pose()
    respira(p, t, d, .4)
    ag = T(t, (0, 0), (.40, 1), (.55, 1), (.75, 0))
    al = T(t, (.52, 0), (1.05, 1), (1.24, 1.06), (1.40, 0))
    go = T(t, (1.26, 0), (1.40, 1), (1.75, 1), (2.35, 0))
    reb = T(t, (1.40, 0), (1.47, 1), (1.66, 0))
    p.pos[2] += -.034 * ag + .020 * al - .030 * go
    p.pos[1] += .030 * ag + .045 * al - .035 * go
    p.g('hips', 6 * ag - 36 * al + 5 * go).g('spine', 5 * ag - 16 * al + 5 * go - 3 * reb).g('neck', 6 * al + 5 * go).g('head', -6 * ag + 16 * al + 8 * go - 5 * reb)
    p.g('jaw', 28 * al + 6 * go)
    p.soltar(min(1., al * 1.8), 'DL', 'DR')
    zar = 6 * al * sin(t * 40)
    p.ambos('arm', -58 * al, -16 * al).ambos('forearm', -22 * al + zar).ambos('hand', -24 * al)
    for k in ('DL', 'DR'):
        p.pies[k] = [.008 * go * (1 if k == 'DL' else -1), -.035 * go, 0, 0]
    p.cola(26 * al * .5 - 4 * go, 0, t * 8, 5)
    return p


def ataque_latido(t, d=3.):
    """ALIENTO DE FUEGO: coge aire hinchando el pecho y escupe la llamarada barriendo de lado a lado (1,60 s)"""
    p = Pose()
    respira(p, t, d, .3)
    asp = T(t, (.1, 0), (.95, 1), (1.38, 1.1), (1.58, 0))
    sop = T(t, (1.44, 0), (1.60, 1), (2.25, .9), (2.65, 0))
    tem = asp * sin(t * 48)
    p.pos[2] += .012 * asp - .026 * sop
    p.pos[1] += .035 * asp - .030 * sop
    p.g('hips', -9 * asp + 3 * sop).g('spine', -11 * asp + 5 * sop + .6 * tem).g('neck', -13 * asp + 2 * sop).g('head', -17 * asp - 7 * sop + .7 * tem)
    p.g('jaw', 5 * asp + 30 * sop + 2 * sop * sin(t * 50))
    p.g('neck', 0, 0, 7 * sop * sin((t - 1.6) * 7)).g('head', 0, 0, 7 * sop * sin((t - 1.6) * 7 - .3))
    p.pies['DL'] = [.010 * sop, -.030 * sop, 0, 0]
    p.pies['DR'] = [-.010 * sop, -.030 * sop, 0, 0]
    p.cola(6 * asp - 4 * sop, 0, t * 6, 5 + 6 * asp)
    return p


def ataque_sobrecarga(t, d=3.8):
    """METEORO: salta, se hace una bola de fuego dando volteretas y cae como un meteorito (1,90 s)"""
    p = Pose()
    respira(p, t, d, .3)
    ag = T(t, (0, 0), (.48, 1), (.60, 1), (.74, 0))
    bo = T(t, (.70, 0), (1.0, 1), (1.70, 1), (1.90, 0))      # hecho una bola
    cae = T(t, (1.84, 0), (1.90, 1), (2.45, 1), (3.2, 0))    # espatarrado en el crater
    p.pos[2] += -.044 * ag - .050 * cae
    p.pos[1] += .030 * ag
    p.g('hips', 7 * ag).g('spine', 5 * ag).g('head', -10 * ag)
    p.aire = T(t, (.62, 0), (1.18, .46), (1.45, .44), (1.88, 0)) if t < 1.88 else .05 * max(0, sin(pi * (t - 1.9) / .26)) * (1.9 < t < 2.16)
    p.g('cog', 360 * 3 * T(t, (.72, 0), (1.30, .52), (1.88, 1)))
    p.g('spine', 34 * bo).g('neck', 30 * bo).g('head', 30 * bo).g('jaw', -8 * bo)
    aire = 1. if .66 < t < 1.86 else 0.
    p.soltar(T(t, (.62, 0), (.74, 1), (1.76, 1), (1.87, 0)) if aire else 0.)
    p.ambos('arm', 46 * bo, 6 * bo).ambos('forearm', -50 * bo).ambos('hand', 26 * bo)
    p.ambos('thigh', -46 * bo).ambos('shin', 34 * bo).ambos('foot', 10 * bo)
    p.cola(-34 * bo + 3 * ag, 0, t * 6, 3)                   # la cola lo envuelve por debajo
    ab = T(t, (1.84, 0), (1.92, 1), (2.6, 1), (3.1, 0))      # las patas abiertas al caer
    for k in PATAS:
        sx = 1 if k[1] == 'L' else -1
        p.pies[k] = [.030 * sx * ab, (-.028 if k[0] == 'D' else .012) * ab, 0, 0]
    p.g('head', 12 * cae, 0, 0).g('neck', 6 * cae).g('jaw', 10 * cae)
    sac = T(t, (2.65, 0), (2.8, 1), (3.15, 1), (3.35, 0))    # se sacude las brasas
    p.g('spine', 0, 8 * sac * sin(t * 30)).g('head', 0, 18 * sac * sin(t * 30 - .8)).cola(0, 0, t * 24, 10 * sac)
    return p


def impact(t, d=1.44):
    p = Pose()
    g = T(t, (0, 0), (.09, 1), (.3, .75), (.95, 0))
    s = g * sin(t * 26)
    p.g('hips', -7 * g, 3 * s).g('spine', -9 * g, 4 * s, 6 * g).g('neck', -12 * g, 0, 9 * g).g('head', -16 * g, 11 * s, 12 * g).g('jaw', 20 * g - 3)
    p.pos[1] += .050 * g
    p.pos[2] -= .016 * g
    q = sin(pi * min(1, t / .28))
    p.pies['TL'] = [0, .045 * g, .016 * q, 0]
    p.pies['DR'] = [0, .040 * g, .022 * q, 0]
    p.cola(8 * g, 0, t * 10, 12 * g)
    return p


def shield(t, d=1.04):
    """se pega al suelo, esconde la cabeza y levanta la cresta y la cola; el ultimo fotograma se mantiene"""
    p = Pose()
    k = T(t, (0, 0), (.26, 1.1), (.42, 1))
    s = .6 * sin(t * 4 * pi / d) * min(1, t / .4)
    p.pos[2] -= .052 * k
    p.pos[1] += .028 * k
    p.g('hips', 4 * k).g('spine', 6 * k + s).g('neck', 16 * k).g('head', 20 * k - s).g('jaw', -10 * k)
    for n in PATAS:
        sx = 1 if n[1] == 'L' else -1
        p.pies[n] = [.014 * sx * k, (-.012 if n[0] == 'D' else 0) * k, 0, 0]
    p.cola(9 * k, 0, 0, 0)
    return p


def dodge(t, d=.92):
    p = Pose()
    y = T(t, (0, 0), (.06, 0), (.34, 1), (.52, 1), (.86, 0))
    a = abs(sin(pi * np.clip((t - .06) / .28, 0, 1))) + .7 * abs(sin(pi * np.clip((t - .54) / .3, 0, 1)))
    p.aire = .085 * a
    p.pos[1] = .30 * y
    for k in PATAS:
        p.pies[k] = [0, .30 * y + (.03 if k[0] == 'T' else -.03) * a, 0, 24 * a]
    p.pos[2] = -.026 * T(t, (0, 0), (.05, 1), (.14, 0), (.32, 0), (.42, 1), (.54, .3), (.84, .3), (.88, .9), (.92, 0))
    p.g('hips', -5 * a, 0, 6 * a).g('spine', -6 * a, 0, -12 * a).g('head', 6 * a, 0, 8 * a).g('jaw', 9 * a - 3)
    p.cola(8 * a, 0, t * 12, 9 * a)
    return p


def victory(t, d=4.):
    """dos brincos, se alza sobre las patas traseras y ruge fuego al cielo"""
    p = Pose()
    respira(p, t, d, .5)
    for i, (a, b) in enumerate(((.25, .66), (.80, 1.22))):
        if a < t < b:
            h = sin(pi * (t - a) / (b - a))
            p.aire = .11 * h
            p.g('hips', -8 * h).g('head', -8 * h).g('jaw', 14 * h).g('spine', 0, 0, (12 if i else -12) * h)
            for k in PATAS:
                p.pies[k] = [0, (-.02 if k[0] == 'D' else .02) * h, 0, 24 * h]
        p.pos[2] -= .026 * (T(t, (a - .16, 0), (a - .03, 1), (a + .06, 0)) + T(t, (b - .04, 0), (b + .05, 1), (b + .2, 0)))
    al = T(t, (1.45, 0), (1.95, 1), (3.30, 1), (3.80, 0))
    ru = T(t, (1.85, 0), (2.10, 1), (3.10, 1), (3.35, 0))
    v = ru * sin(t * 46)
    p.pos[1] += .045 * al
    p.pos[2] += .014 * al
    p.g('hips', -34 * al).g('spine', -15 * al + .5 * v).g('neck', -4 * al - 8 * ru).g('head', 10 * al - 22 * ru + 1.2 * v).g('jaw', 32 * ru + 2 * v)
    p.soltar(min(1., al * 1.8), 'DL', 'DR')
    pat = al * sin(t * 9)
    p.g('arm.L', -44 * al - 13 * pat, -18 * al).g('arm.R', -44 * al + 13 * pat, 18 * al).ambos('forearm', -30 * al).ambos('hand', -10 * al)
    p.cola(12 * al, 0, t * 2 * pi * 1.5, 13)
    return p


def defeat(t, d=3.64):
    """se tambalea, se le doblan las patas y se deja caer de costado"""
    p = Pose()
    m = T(t, (0, 0), (.3, 1), (1.4, 1), (1.8, 0))
    p.g('hips', 0, 6 * m * sin(t * 5.2)).g('spine', 3 * m, 6 * m * sin(t * 5.2 - .5)).g('neck', 12 * m).g('head', 8 * m, 14 * m * sin(t * 5.2 - .9), 10 * m * cos(t * 5.2))
    p.pos[0] = .018 * m * sin(t * 5.2)
    ro = T(t, (1.15, 0), (1.75, 1))
    p.pos[2] = -.075 * ro
    p.g('neck', 10 * ro).g('head', 6 * ro)
    ca = T(t, (1.85, 0), (2.35, 1))
    ca = ca * ca * (.4 + .6 * ca)
    bo = 3.5 * math.exp(-max(0, t - 2.35) * 6) * sin(max(0, t - 2.35) * 24)
    p.soltar(min(1., ca * 1.5))
    p.g('cog', 0, 80 * ca - bo).g('spine', 0, 4 * ca, -5 * ca).g('neck', 0, 0, 8 * ca).g('head', 0, 6 * ca, 10 * ca)
    p.ambos('arm', -14 * ca).ambos('forearm', 16 * ca).ambos('thigh', 12 * ca).ambos('shin', -12 * ca)
    p.g('jaw', 8 * m + T(t, (2.2, 0), (2.45, 14), (3.4, 5)))
    p.cola(-6 * ca - 4 * ro, 5 * ca, t * 5, 9 * m)
    return p


def idle_action(t, d=3.64):
    """olisquea el suelo, le pica el morro y estornuda una brasa tan fuerte que se asusta"""
    p = Pose()
    respira(p, t, d, .7)
    ol = T(t, (.05, 0), (.4, 1), (1.1, 1), (1.35, 0))
    p.g('neck', 20 * ol).g('head', 10 * ol + 2.5 * ol * sin(t * 24), 0, 14 * ol * sin(t * 3.6))
    p.pos[2] -= .014 * ol
    pi_ = T(t, (1.25, 0), (1.55, 1), (1.72, .8), (1.92, 1.5), (2.0, 0))   # a... a...
    p.g('neck', -14 * pi_).g('head', -15 * pi_ + 1.2 * pi_ * sin(t * 40)).g('jaw', 16 * pi_).g('spine', -4 * pi_)
    ac = T(t, (1.95, 0), (2.04, 1), (2.2, .8), (2.5, 0))     # ...CHIS
    p.g('spine', 7 * ac).g('neck', 18 * ac).g('head', 20 * ac).g('jaw', 12 * ac)
    p.pos[1] += .035 * T(t, (2.02, 0), (2.14, 1), (2.7, 1), (3.1, 0))
    sal = sin(pi * np.clip((t - 2.06) / .24, 0, 1))
    p.aire = .038 * sal
    su = T(t, (2.35, 0), (2.5, 1), (2.95, 1), (3.3, 0))      # mira a los lados: ¿que ha sido eso?
    p.g('neck', -9 * su, 0, 22 * su * sin((t - 2.5) * 9)).g('head', -5 * su, 0, 18 * su * sin((t - 2.5) * 9 - .3))
    p.cola(3 * ol + 9 * ac, 0, 2 * pi * 2 * t / d, 10 + 8 * su)
    return p


ANIMS = [('idle', idle, 4., True), ('walk', walk, .96, True), ('attack0', attack0, 2.4, False),
         ('ataque_pisoton', ataque_pisoton, 2.8, False), ('ataque_latido', ataque_latido, 3., False),
         ('ataque_sobrecarga', ataque_sobrecarga, 3.8, False), ('impact', impact, 1.44, False), ('shield', shield, 1.04, False),
         ('dodge', dodge, .92, False), ('victory', victory, 4., False), ('defeat', defeat, 3.64, False),
         ('idle_action', idle_action, 3.64, False)]


# ================================================================ hornear
def inercia(ps, bucle):
    """la cola se queda atras cuando el cuerpo gira o salta"""
    for eje, serie in ((0, [-220 * p.aire for p in ps]), (2, [p.get('hips', (0, 0, 0))[2] for p in ps])):
        x, v = serie[0], 0.
        for _ in range(3 if bucle else 1):
            atras = []
            for s in serie:
                v = (v + .22 * (s - x)) * .70
                x += v
                atras.append(float(np.clip(x - s, -34, 34)))
        for p, a in zip(ps, atras):
            for k in range(1, 6):
                p.g('tail%d' % k, *[(.10 + .05 * k) * a if e == eje else 0 for e in range(3)])


ALTO = float(CAB['cog'][2]) / .21                            # 1 en el Pup
MAX = arm.get('forma') == 'max'
COLT = arm.get('forma') == 'colt' or MAX


def a_su_tamano(p, nombre):
    if COLT:                                                 # la cabeza ya la lleva baja y la boca abierta; la cola, ya enroscada
        a = p.get('jaw', (0, 0, 0))
        p['jaw'] = (max(-30., a[0] * .6 - 18) if MAX else max(-22., a[0] * .72 - 9), a[1], a[2])
        for k in range(1, 6):
            a = p.get('tail%d' % k, (0, 0, 0))
            p['tail%d' % k] = (a[0] * .6, a[1], a[2] * .8)
    p.aire *= ALTO
    p.pos = [c * ALTO for c in p.pos]
    for k in PATAS:
        a = p.pies[k]
        p.pies[k] = [a[0] * ALTO, a[1] * ALTO, a[2] * ALTO, a[3]]


def hornear(nombre, fn, seg, bucle):
    n = int(round(seg * FPS))
    ps = [fn(f / FPS) for f in range(n if bucle else n + 1)]
    inercia(ps, bucle)
    for p in ps:
        a_su_tamano(p, nombre)
    if bucle:
        ps.append(ps[0])
    act = bpy.data.actions.new(nombre)
    act.use_fake_user = True
    arm.animation_data_create().action = act
    # apoyo en el suelo, suavizado para que el cuerpo no tiemble
    alt = np.array([-(piel(resolver(p)[1])[:, 2].min() - p.aire) for p in ps])
    if bucle:
        sua = (np.roll(alt[:-1], 1) + 2 * alt[:-1] + np.roll(alt[:-1], -1)) / 4
        sua = np.append(sua, sua[0])
    else:
        e = np.pad(alt, 1, 'edge')
        sua = (e[:-2] + 2 * e[1:-1] + e[2:]) / 4
    sua = np.maximum(sua, alt - .002)
    prev = {}
    for f, p in enumerate(ps):
        L, D = resolver(p, sua[f])
        for b in HB:
            w, t = L[b]
            r = REST[b][:3, :3]
            q = Matrix((r.T @ w @ r).tolist()).to_quaternion()
            if b in prev and prev[b].dot(q) < 0:
                q.negate()
            prev[b] = q
            pb = arm.pose.bones[b]
            pb.rotation_mode = 'QUATERNION'
            pb.rotation_quaternion = q
            pb.keyframe_insert('rotation_quaternion', frame=f + 1)
            if b in ('root', 'cog'):
                pb.location = r.T @ t
                pb.keyframe_insert('location', frame=f + 1)
    z = min(piel(resolver(p, s)[1])[:, 2].min() for p, s in zip(ps, sua))
    print('[phan_anim] %-18s %3d fotogramas  z min %+.4f  apoyo %.3f..%.3f' % (nombre, n, z, sua.min(), sua.max()))
    return act


acts = {n: hornear(n, fn, s, b) for n, fn, s, b in ANIMS}

if hoja:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import phar_render as ren
    c = ren.setup(230, 3)
    solo = os.environ.get('SOLO', '').split(',') if os.environ.get('SOLO') else None
    for n, fn, s, b in ANIMS:
        if solo and n not in solo:
            continue
        arm.animation_data.action = acts[n]
        for i in range(8):
            scn.frame_set(1 + int(round(i * s * FPS / 7)))
            ren.shot(c, (.8, -1, .25), '%s/%s_%d.png' % (hoja, n, i), (0, 0, .30 * ALTO), 1.25 * (1.12 if COLT else 1))

# ================================================================ exportar
arm.animation_data.action = acts['idle']
scn.frame_set(1)
for i in bpy.data.images:                                   # texturas a 2048 (el modelo trae 4096: 40 MB de memoria cada una)
    if i.size[0] == 4096:
        t = 1024 if 'metallic' in i.name or 'roughness' in i.name else 2048
        i.scale(t, t)
        if i.name.startswith('tripo_image') and i.name.endswith('_0'):   # el color: mas hondo y saturado (con las luces del juego la piel clara se quemaba)
            px = np.empty(t * t * 4, np.float32)
            i.pixels.foreach_get(px)
            c = px.reshape(-1, 4)[:, :3]
            g = c.mean(1, keepdims=True)
            c[:] = np.clip((g + (c - g) * 1.06) * .98, 0, 1) ** 1.18
            i.pixels.foreach_set(px)
            i.update()
        i.pack()
bpy.ops.wm.save_as_mainfile(filepath=sal)
bpy.ops.object.select_all(action='DESELECT')
ob.select_set(True)
for o in arm.children:                                      # y su crin de fuego
    if 'fuego' in o.name:
        o.select_set(True)
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_animations=True,
                          export_animation_mode='ACTIONS', export_yup=True, export_image_format='JPEG', export_jpeg_quality=90,
                          export_tangents=True, export_optimize_animation_size=True)
print('[phan_anim] glb', os.path.getsize(glb) // 1024, 'KB')
