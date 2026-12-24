"""(PHARADRAX: Pup, Colt, Max y Oscuro) Las 12 animaciones del juego para un BIPEDO con cola, y el .glb.

  idle · walk · attack0 (Mordisco del Nilo) · ataque_pisoton (Cabezazo piramidal) · ataque_latido (Tormenta de arena)
  ataque_sobrecarga (Peonza faraonica) · impact · shield · dodge · victory · defeat · idle_action

Cada animacion es una funcion pose(t) -> Pose. Los giros van en grados y en ejes DEL MUNDO relativos al hueso padre
(asi se leen igual en todos los huesos):
  rx + inclina hacia delante / baja el morro / sube la cola    ry + ladea hacia su izquierda    rz + mira a su izquierda
Las PIERNAS no se animan: cada pie dice donde esta (sobre el suelo) y la rodilla se resuelve sola (IK de dos
huesos). La COLA lleva inercia (muelle) detras del cuerpo. Al hornear, el punto mas bajo de la malla se apoya en
z = 0 (mas "aire", la altura del salto), asi que ni flota ni se hunde.
Las poses estan escritas para el tamano del Pup. En el Colt los GIROS son los mismos, y las distancias crecen con el:
los saltos como su altura, y agacharse y las zancadas como sus piernas (que son mucho mas largas).
Uso: python3 phar_anim.py <rig.blend> <salida.blend> <salida.glb> [carpeta para la hoja de fotogramas]
"""
import bpy, sys, math, os
import numpy as np
from mathutils import Matrix, Quaternion

ent, sal, glb = sys.argv[1:4]
hoja = sys.argv[4] if len(sys.argv) > 4 else ''
FPS = 25
bpy.ops.wm.open_mainfile(filepath=ent)
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
scn = bpy.context.scene
_n = arm.data.bones['neck']
DRAGON = _n.head_local.y - _n.tail_local.y > .08             # el Oscuro (cuello largo)
if DRAGON:                                                   # con esa cola, el modelo venia centrado en la cadera: los pies, al origen
    M = Matrix.Translation((0, .17, 0))
    ob.data.transform(M)
    arm.data.transform(M)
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


class Pose(dict):
    """giros por hueso + pies + aire. 'los dos brazos a la vez' con ambos()"""
    def __init__(s):
        s.pies = {'L': [0, 0, 0, 0], 'R': [0, 0, 0, 0]}      # dx, dy, alto, giro rx de la planta
        s.aire = 0.
        s.sueltas = 0.                                       # 1: las piernas cuelgan del cuerpo (en el aire, tumbado)
        s.pos = [0, 0, 0]                                    # el cuerpo sobre las piernas (x, y; z baja = agacharse)

    def g(s, hueso, rx=0, ry=0, rz=0):
        a = s.get(hueso, (0, 0, 0))
        s[hueso] = (a[0] + rx, a[1] + ry, a[2] + rz)
        return s

    def ambos(s, hueso, rx=0, ry=0, rz=0):                   # valores del lado izquierdo; el derecho, en espejo
        return s.g(hueso + '.L', rx, ry, rz).g(hueso + '.R', rx, -ry, -rz)

    def cola(s, rx=0, rz=0, fase=0., onda=0.):
        for k in range(1, 6):
            s.g('tail%d' % k, rx, 0, rz + onda * (.5 + .22 * k) * sin(fase - .75 * k))
        return s


def resolver(p, wz=0.):
    """Pose -> {hueso: (giro del mundo relativo al padre)}, y las transformadas de cada hueso"""
    D, L = {}, {}

    def pon(n, w, t=np.zeros(3)):
        pr = PADRE[n]
        Ro, to = D[pr] if pr else (np.eye(3), np.zeros(3))
        Rn = Ro @ w
        D[n] = (Rn, Ro @ CAB[n] + to + t - Rn @ CAB[n])
        L[n] = (w, Ro.T @ t)

    pies = {}
    for n in HB:
        if n[:5] in ('thigh', 'shin.', 'foot.'):
            continue
        t = np.zeros(3)
        if n == 'root':
            t = np.array([0, 0, p.aire + wz])
        elif n == 'cog':
            t = np.array(p.pos, float)
        pon(n, R(*p.get(n, (0, 0, 0))), t)
    for l in 'LR':
        m, c, f = 'thigh.' + l, 'shin.' + l, 'foot.' + l
        Rh, th = D['hips']
        cad = Rh @ CAB[m] + th
        dx, dy, dz, giro = p.pies[l]
        plan = D['root'][0] @ (CAB[f] + [dx, dy, dz]) + D['root'][1]
        col = Rh @ CAB[f] + th
        tob = plan * (1 - p.sueltas) + col * p.sueltas
        a, b = np.linalg.norm(CAB[c] - CAB[m]), np.linalg.norm(CAB[f] - CAB[c])
        v = tob - cad
        d = np.clip(np.linalg.norm(v), abs(a - b) + .01, (a + b) * .998)
        v = v / np.linalg.norm(v)
        # la rodilla mira hacia donde miraba (delante y un poco afuera), girada con la cadera
        eje = CAB[f] - CAB[m]
        eje = eje / np.linalg.norm(eje)
        kn = CAB[c] - CAB[m]
        kn = Rh @ (kn - eje * (kn @ eje))
        kn = kn - v * (kn @ v)
        kn = kn / np.linalg.norm(kn)
        x = (a * a - b * b + d * d) / (2 * d)
        rod = cad + v * x + kn * math.sqrt(max(a * a - x * x, 1e-9))
        Rm = entre(Rh @ (CAB[c] - CAB[m]), rod - cad) @ Rh
        pon(m, Rh.T @ Rm)
        Rc = entre(Rm @ (CAB[f] - CAB[c]), cad + v * d - rod) @ Rm
        pon(c, Rm.T @ Rc)
        Rp = R(giro) if p.sueltas < .5 else Rh @ R(giro)
        pon(f, Rc.T @ Rp)
    for n in [k for k in p if k[:5] in ('thigh', 'shin.', 'foot.') and p.sueltas > 0]:      # piernas sueltas: giros a mano encima
        L[n] = (L[n][0] @ R(*p[n]), L[n][1])
    if p.sueltas > 0:                                        # recalcular con esos giros
        for n in HB:
            pr = PADRE[n]
            Ro, to = D[pr] if pr else (np.eye(3), np.zeros(3))
            w, t = L[n]
            D[n] = (Ro @ w, Ro @ CAB[n] + to + Ro @ t - Ro @ w @ CAB[n])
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
    p.pos[2] += -.004 * k + .004 * k * sin(f)
    p.g('spine', 1.6 * k * sin(f - .4)).g('head', -1.8 * k * sin(f - .9)).g('jaw', -3 + 2.5 * k * sin(f - .6))
    p.ambos('arm', 2 * k * sin(f - .7), -2.5 * k * (1 + sin(f - .3)))
    p.ambos('forearm', -3 * k * sin(f - 1.1))
    return f


# ================================================================ las animaciones
def idle(t, d=4.):
    p = Pose()
    f = respira(p, t, d)
    s = sin(2 * pi * t / d)
    p.pos[0] = .007 * s                                      # cambia el peso de una pierna a otra
    p.g('hips', 0, 1.5 * s).g('spine', 0, -2.5 * s, 2 * s).g('head', 0, -2 * s, 5 * sin(2 * pi * t / d + .6))
    p.cola(1.2 * sin(f), 0, 2 * pi * t / d, 9)
    return p


def walk(t, d=1.):
    p = Pose()
    f = 2 * pi * t / d
    for l, o in (('L', 0), ('R', pi)):
        a = (f + o) % (2 * pi)
        if a < pi:                                           # en el aire, hacia delante
            k = a / pi
            p.pies[l] = [0, .045 - .09 * k * k * (3 - 2 * k), .035 * sin(a), 22 * cos(a) * (1 if a < pi / 2 else .8)]
        else:
            k = (a - pi) / pi
            p.pies[l] = [0, -.045 + .09 * k, 0, 0]
    p.pos[2] = -.008 + .006 * cos(2 * f)
    p.pos[0] = -.012 * sin(f)
    p.g('hips', 3, 4 * sin(f), -9 * cos(f)).g('spine', 3, -5 * sin(f), 14 * cos(f)).g('head', -5 + 2 * cos(2 * f + .5), 2 * sin(f), -5 * cos(f))
    p.g('arm.L', 26 * cos(f), -6).g('arm.R', -26 * cos(f), 6).g('forearm.L', -14 + 12 * cos(f)).g('forearm.R', -14 - 12 * cos(f))
    p.g('jaw', -6 + 2 * cos(2 * f)).cola(1.5 * cos(2 * f), 0, f + .5, 10)
    return p


def attack0(t, d=2.4):
    """MORDISCO DEL NILO: se agazapa como un cocodrilo en la orilla, se lanza con la boca abierta y cierra (0,84 s)"""
    p = Pose()
    respira(p, t, d, .4)
    ag = T(t, (0, 0), (.38, 1), (.52, 1), (.72, 0))          # agazaparse
    la = T(t, (.5, 0), (.78, 1), (1.0, 1), (1.5, 0))         # lanzarse
    p.pos[2] -= .035 * ag + .018 * la
    p.pos[1] += .035 * ag - .075 * la
    p.g('hips', 14 * ag + 22 * la).g('spine', 12 * ag + 16 * la).g('neck', -12 * ag - 12 * la).g('head', -10 * ag - 16 * la)
    p.g('jaw', T(t, (0, 0), (.45, -8), (.74, 34), (.80, 34), (.86, -20), (1.15, -20), (1.5, 0)))
    sac = T(t, (.86, 0), (.92, 1), (1.2, 0))                 # sacude la presa
    p.g('head', 0, 13 * sac * sin(t * 34), 16 * sac * sin(t * 34 + .6))
    p.ambos('arm', 30 * ag - 62 * la, -14 * la).ambos('forearm', -26 * ag - 18 * la).ambos('hand', -18 * la)
    p.pies['L'] = [0, -.06 * la, .05 * la * (1 - la) * 4, 0]
    p.pies['R'] = [0, .028 * la, 0, 18 * la]
    p.cola(-3 * ag + 7 * la, 0, t * 6, 5 + 6 * ag)
    return p


def ataque_pisoton(t, d=2.8):
    """CABEZAZO PIRAMIDAL: rasca el suelo, coge aire echando la cabeza atras y la estrella con la punta del casco (1,40 s)"""
    p = Pose()
    respira(p, t, d, .4)
    rasca = T(t, (.1, 0), (.25, 1), (.65, 1), (.8, 0))
    k = (t * 4.2) % 1.
    p.pies['R'] = [0, rasca * (-.03 + .07 * k), rasca * .028 * sin(pi * k) * (k > .55), 16 * rasca]
    at = T(t, (.6, 0), (1.12, 1), (1.24, 1), (1.38, 0))      # atras, cogiendo impulso
    go = T(t, (1.22, 0), (1.40, 1), (1.62, 1), (2.2, 0))     # el cabezazo
    reb = T(t, (1.40, 0), (1.47, 1), (1.62, 0))
    p.g('hips', 9 * rasca - 9 * at + 24 * go).g('spine', 8 * rasca - 17 * at + 30 * go - 6 * reb)
    p.g('neck', 6 * rasca - 10 * at + 20 * go).g('head', 8 * rasca - 20 * at + 34 * go - 5 * reb)
    p.g('jaw', -14 * rasca - 18 * go + 10 * at)
    p.pos[2] += .008 * at - .024 * go
    p.pos[1] += .03 * at - .05 * go
    p.ambos('arm', 12 * rasca - 20 * at + 58 * go, -26 * at - 18 * go).ambos('forearm', -34 * at - 6 * go)
    p.pies['L'] = [0, -.045 * go, 0, 0]
    p.g('head', 0, 0, 0 if go < .1 else 3 * reb * sin(t * 60))
    aturde = T(t, (1.7, 0), (1.95, 1), (2.5, 0))             # se le queda la cabeza dando vueltas
    p.g('head', 0, 9 * aturde * sin(t * 11), 7 * aturde * cos(t * 11))
    p.cola(6 * at - 5 * go, 0, t * 9, 8 * rasca + 3)
    return p


def ataque_latido(t, d=3.):
    """TORMENTA DE ARENA: abre los brazos, aspira hinchando el pecho y sopla (1,60 s)"""
    p = Pose()
    respira(p, t, d, .3)
    asp = T(t, (.1, 0), (.9, 1), (1.36, 1.1), (1.56, 0))
    sop = T(t, (1.42, 0), (1.60, 1), (2.2, .85), (2.6, 0))
    tem = asp * sin(t * 48)
    p.g('hips', -5 * asp + 9 * sop).g('spine', -15 * asp + 14 * sop + .8 * tem).g('neck', -9 * asp + 3 * sop).g('head', -13 * asp - 11 * sop + .7 * tem)
    p.g('jaw', 6 * asp + 26 * sop + 2 * sop * sin(t * 50))
    p.pos[2] += .004 * asp - .017 * sop
    p.pos[1] += .022 * asp - .012 * sop
    p.ambos('arm', 14 * asp + 26 * sop, -52 * asp - 24 * sop, -10 * asp).ambos('forearm', -30 * asp - 8 * sop, -16 * asp).ambos('hand', 0, -14 * asp)
    p.pies['L'] = [.012 * asp, -.03 * max(asp, sop), 0, 0]
    p.pies['R'] = [-.012 * asp, .02 * max(asp, sop), 0, 0]
    p.g('head', 0, 0, 7 * sop * sin((t - 1.6) * 7))          # barre de lado a lado
    p.cola(4 * asp - 3 * sop, 0, t * 5, 6 + 5 * asp)
    return p


def ataque_sobrecarga(t, d=3.8):
    """PEONZA FARAONICA: salta, se da la vuelta y cae girando con la punta de la piramide por delante (1,90 s)"""
    p = Pose()
    respira(p, t, d, .3)
    ag = T(t, (0, 0), (.5, 1), (.62, 1), (.78, 0)) + T(t, (2.62, 0), (2.78, .9), (3.2, 0))
    vol = T(t, (.66, 0), (1.12, 1), (2.42, 1), (2.7, 0))     # boca abajo
    p.pos[2] -= .036 * min(ag, 1.)
    p.g('hips', 16 * ag).g('spine', 14 * ag).g('head', -16 * ag)
    p.aire = T(t, (.64, 0), (1.06, .28), (1.45, .3), (1.88, .0), (2.3, .0), (2.5, .16), (2.72, 0))
    p.sueltas = 1. if .7 < t < 2.66 else 0.
    p.g('cog', 180 * vol)                                    # de pie -> boca abajo -> de pie
    giro = 360 * 6 * T(t, (.85, 0), (1.9, .62), (2.5, 1))
    p.g('root', 0, 0, giro)
    enc = min(1., vol * 1.2)
    p.g('neck', -10 * enc).g('head', -14 * enc)              # la punta del casco, vertical
    p.g('jaw', -18 * enc)
    p.ambos('arm', -38 * enc, 26 * enc).ambos('forearm', -70 * enc, 14 * enc)
    if p.sueltas:
        q = T(t, (.7, 0), (1.05, 1), (2.35, 1), (2.6, 0))
        p.ambos('thigh', -34 * q, 0).ambos('shin', 46 * q)
    p.cola(8 * ag + 22 * enc, 9 * enc, t * 6, 3)             # la cola se enrosca hacia arriba
    mar = T(t, (2.75, 0), (3.0, 1), (3.6, 0))                # mareado
    p.g('spine', 0, 8 * mar * sin(t * 9)).g('head', 0, 10 * mar * sin(t * 9 - .8), 8 * mar * cos(t * 9))
    return p


def impact(t, d=1.44):
    p = Pose()
    g = T(t, (0, 0), (.09, 1), (.3, .75), (.95, 0))
    s = g * sin(t * 26)
    p.g('hips', -11 * g).g('spine', -16 * g, 5 * s).g('neck', -10 * g).g('head', -18 * g, 9 * s, 12 * g)
    p.g('jaw', 20 * g - 4)
    p.ambos('arm', -42 * g, -34 * g).ambos('forearm', -30 * g)
    p.pos[1] += .05 * g
    p.pos[2] -= .012 * g
    p.pies['R'] = [0, .06 * g, .02 * sin(pi * min(1, t / .25)), 0]
    p.cola(9 * g, 0, t * 9, 12 * g)
    return p


def shield(t, d=1.04):
    """se agacha detras del casco con los brazaletes cruzados delante; el ultimo fotograma se mantiene"""
    p = Pose()
    k = T(t, (0, 0), (.26, 1.12), (.42, 1))
    s = .6 * sin(t * 2 * pi / d * 2) * min(1, t / .4)
    p.pos[2] -= .034 * k
    p.pos[1] += .02 * k
    p.g('hips', 10 * k).g('spine', 15 * k + s).g('neck', 9 * k).g('head', 17 * k - s).g('jaw', -18 * k)
    p.ambos('arm', -66 * k + s, 22 * k).ambos('forearm', -46 * k, 24 * k, -14 * k).ambos('hand', -10 * k)
    p.pies['L'] = [.016 * k, -.012 * k, 0, 0]
    p.pies['R'] = [-.016 * k, .012 * k, 0, 0]
    p.cola(-3 * k, 0, 0, 0)
    return p


def dodge(t, d=.92):
    """brinco atras y vuelta al sitio"""
    p = Pose()
    y = T(t, (0, 0), (.06, 0), (.34, 1), (.52, 1), (.86, 0))
    a = abs(sin(pi * np.clip((t - .06) / .28, 0, 1))) + .7 * abs(sin(pi * np.clip((t - .54) / .3, 0, 1)))
    p.g('root')
    p.aire = .085 * a
    p.pos[1] = .30 * y
    for l in 'LR':
        p.pies[l] = [0, .30 * y + (.02 if l == 'L' else -.02) * a, .0, 26 * a]
    p.pos[2] = -.03 * T(t, (0, 0), (.05, 1), (.14, 0), (.32, 0), (.42, 1), (.54, .3), (.84, .3), (.88, .9), (.92, 0))
    p.g('hips', 7 * a).g('spine', -13 * a, 0, 14 * a).g('head', 9 * a, 0, -10 * a).g('jaw', 9 * a - 4)
    p.ambos('arm', -24 * a, -52 * a).ambos('forearm', -20 * a)
    p.cola(10 * a, 0, t * 12, 8 * a)
    return p


def victory(t, d=4.):
    """dos saltos con los punos arriba, se golpea el pecho y ruge al cielo"""
    p = Pose()
    respira(p, t, d, .5)
    br = T(t, (.05, 0), (.35, 1), (1.45, 1), (1.7, 0))       # brazos arriba
    salto = 0.
    for a, b in ((.28, .72), (.86, 1.3)):
        if a < t < b:
            salto = sin(pi * (t - a) / (b - a))
        p.pos[2] -= .026 * (T(t, (a - .16, 0), (a - .03, 1), (a + .06, 0)) + T(t, (b - .04, 0), (b + .05, 1), (b + .2, 0)))
    p.aire = .15 * salto
    for l in 'LR':
        p.pies[l] = [.012 * salto * (1 if l == 'L' else -1), .02 * salto, 0, 24 * salto]
    p.ambos('arm', -18 * br, (-84 - 9 * sin(t * 13)) * br).ambos('forearm', 0, -40 * br)
    p.g('head', -12 * br).g('jaw', 18 * br)
    pe = T(t, (1.65, 0), (1.85, 1), (2.65, 1), (2.8, 0))     # tambor en el pecho
    gol = sin((t - 1.85) * 2 * pi * 2.6)
    p.g('arm.L', pe * (-46 + 13 * gol), pe * 14).g('arm.R', pe * (-46 - 13 * gol), -pe * 14)
    p.g('forearm.L', pe * -52, pe * 34).g('forearm.R', pe * -52, -pe * 34)
    p.g('spine', 5 * pe, 4 * pe * gol)
    ru = T(t, (2.75, 0), (3.0, 1), (3.55, 1), (3.95, 0))     # rugido
    p.g('hips', -5 * ru).g('spine', -16 * ru).g('neck', -10 * ru).g('head', -20 * ru + 1.5 * ru * sin(t * 46)).g('jaw', 30 * ru)
    p.ambos('arm', 24 * ru, -44 * ru).ambos('forearm', -20 * ru)
    p.pos[2] -= .016 * ru
    p.cola(6 * ru + 5 * br, 0, t * 2 * pi * 1.5, 12)
    return p


def defeat(t, d=3.64):
    """se tambalea, hinca la rodilla, el casco le pesa demasiado y cae de costado"""
    p = Pose()
    m = T(t, (0, 0), (.3, 1), (1.5, 1), (1.9, 0))
    p.g('spine', 4 * m, 11 * m * sin(t * 5.2), 5 * m * sin(t * 4)).g('head', 12 * m, 14 * m * sin(t * 5.2 - .7), 10 * m * cos(t * 5.2))
    p.pos[0] = .018 * m * sin(t * 5.2)
    p.pies['L'] = [.0, -.03 * T(t, (.5, 0), (.75, 1)), .025 * sin(pi * np.clip((t - .5) / .25, 0, 1)), 0]
    p.pies['R'] = [-.02 * T(t, (.95, 0), (1.2, 1)), 0, .025 * sin(pi * np.clip((t - .95) / .25, 0, 1)), 0]
    ro = T(t, (1.3, 0), (1.85, 1))                           # se le doblan las piernas
    p.pos[2] = -.045 * ro
    p.g('hips', 10 * ro).g('spine', 16 * ro).g('head', 14 * ro)
    ca = T(t, (1.95, 0), (2.42, 1))                          # se vuelca hacia su izquierda
    ca = ca * ca * (.4 + .6 * ca)
    bo = 3.5 * math.exp(-max(0, t - 2.42) * 6) * sin(max(0, t - 2.42) * 24)
    p.sueltas = min(1., ca * 1.4)
    p.g('cog', -8 * ca, 82 * ca - bo).g('spine', -14 * ca, -6 * ca).g('head', -12 * ca, -10 * ca)
    if p.sueltas > 0:
        p.ambos('thigh', -10 * ca).ambos('shin', 14 * ca)
    p.ambos('arm', -26 * m * (1 - ca), -20 * m * (1 - ca)).g('arm.L', -58 * ca, 20 * ca).g('arm.R', -34 * ca, 24 * ca).ambos('forearm', -16 * ca - 12 * ro)
    p.g('jaw', 8 * m + T(t, (2.3, 0), (2.5, 13), (3.4, 3)))
    p.cola(-3 * ca, 4 * ca, t * 5, 9 * m)
    return p


def idle_action(t, d=3.64):
    """se le ladea el casco: se lo coloca con las dos manos, le da un golpecito y se queda tan ancho"""
    p = Pose()
    respira(p, t, d, .7)
    lad = T(t, (.1, 0), (.35, 1), (1.3, 1), (1.55, 0))       # la cabeza se le vence
    p.g('head', 10 * lad, 17 * lad, 0).g('neck', 0, 6 * lad)
    man = T(t, (.55, 0), (.95, 1), (1.7, 1), (2.05, 0))      # manos al casco
    col = sin((t - 1.25) * 30) * T(t, (1.2, 0), (1.3, 1), (1.7, 0))
    p.ambos('arm', -22 * man, -74 * man).ambos('forearm', -12 * man, -46 * man).ambos('hand', 0, -16 * man)
    p.g('head', 0, 5 * col).g('spine', -5 * man)
    gol = T(t, (2.05, 0), (2.3, 1), (2.42, .55), (2.5, 1), (2.62, .55), (2.7, 1), (2.95, 0))   # toc, toc
    p.g('arm.R', -24 * gol, 76 * gol).g('forearm.R', -12 * gol, 50 * gol)
    p.g('head', 3 * gol, -5 * gol, 9 * gol)
    ufa = T(t, (2.85, 0), (3.1, 1), (3.35, 1), (3.62, 0))    # pecho fuera
    p.g('spine', -9 * ufa).g('head', -9 * ufa).g('jaw', -10 * ufa + 7 * man).ambos('arm', 14 * ufa, -14 * ufa)
    p.cola(3 * ufa, 0, 2 * pi * 2 * t / d, 11)
    return p


ANIMS = [('idle', idle, 4., True), ('walk', walk, 1., True), ('attack0', attack0, 2.4, False),
         ('ataque_pisoton', ataque_pisoton, 2.8, False), ('ataque_latido', ataque_latido, 3., False),
         ('ataque_sobrecarga', ataque_sobrecarga, 3.8, False), ('impact', impact, 1.44, False), ('shield', shield, 1.04, False),
         ('dodge', dodge, .92, False), ('victory', victory, 4., False), ('defeat', defeat, 3.64, False),
         ('idle_action', idle_action, 3.64, False)]


# ================================================================ hornear
def inercia(ps, bucle):
    """la cola se queda atras cuando el cuerpo cabecea, gira o salta"""
    def total(p, e):
        return sum(p.get(h, (0, 0, 0))[e] for h in ('hips', 'spine'))
    for eje, serie in ((0, [total(p, 0) - 300 * p.aire for p in ps]), (2, [total(p, 2) for p in ps])):
        x, v = serie[0], 0.
        vueltas = 3 if bucle else 1
        for _ in range(vueltas):
            atras = []
            for s in serie:
                v = (v + .22 * (s - x)) * .70
                x += v
                atras.append(float(np.clip(x - s, -34, 34)))
        for p, a in zip(ps, atras):
            for k in range(1, 6):
                p.g('tail%d' % k, *[(.10 + .05 * k) * a if e == eje else 0 for e in range(3)])


ALTO = float(np.ptp(V[:, 2])) / .722
PIERNA = float(CAB['thigh.L'][2] - CAB['foot.L'][2]) / .105
PIERNA = 1. if abs(PIERNA - 1) < .02 else PIERNA * .88


# (el Oscuro ya trae la boca muy abierta: en el las aperturas se cuentan desde mas cerrada)


def a_su_tamano(p, nombre):
    if DRAGON:
        a = p.get('jaw', (0, 0, 0))
        p['jaw'] = (max(-23., a[0] * .7 - 11), a[1], a[2])
        if nombre == 'ataque_sobrecarga':                    # sin casco que clavar: gira como un taladro, morro abajo y cola arriba
            v = min(1., p.get('cog', (0, 0, 0))[0] / 180)
            p.g('neck', -34 * v).g('head', -32 * v).g('jaw', -8 * v)
            for k in range(1, 6):
                p.g('tail%d' % k, -34 * v, 0, -9 * v)
    k = ALTO if nombre == 'dodge' else PIERNA                # el brinco atras es un desplazamiento, no una zancada
    p.aire *= ALTO
    p.pos = [p.pos[0] * k, p.pos[1] * k, p.pos[2] * PIERNA]
    for l in 'LR':
        a = p.pies[l]
        p.pies[l] = [a[0] * k, a[1] * k, a[2] * k, a[3]]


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
    print('[phar_anim] %-18s %3d fotogramas  z min %+.4f  apoyo %.3f..%.3f' % (nombre, n, z, sua.min(), sua.max()))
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
            ren.shot(c, (.8, -1, .25), '%s/%s_%d.png' % (hoja, n, i), (0, -.05 * ALTO, .42 * ALTO), 1.35 * ALTO)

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
            ojo = c.copy()
            c[:] = np.clip((g + (c - g) * 1.06) * .97, 0, 1) ** 1.38
            if DRAGON:                                       # piel y placas casi blancas: mas hondas, para que no se quemen; el ojo pintado, igual
                c[:] = c ** 1.45 * .92
                q = c.reshape(t, t, 3)
                q[171:329, 488:647] = ojo.reshape(t, t, 3)[171:329, 488:647] ** 1.15
            i.pixels.foreach_set(px)
            i.update()
        i.pack()
bpy.ops.wm.save_as_mainfile(filepath=sal)
bpy.ops.object.select_all(action='DESELECT')
ob.select_set(True)
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_animations=True,
                          export_animation_mode='ACTIONS', export_yup=True, export_image_format='JPEG', export_jpeg_quality=90,
                          export_tangents=True, export_optimize_animation_size=True)
print('[phar_anim] glb', os.path.getsize(glb) // 1024, 'KB')
