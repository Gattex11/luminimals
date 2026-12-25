"""ATAQUES CON MAS FUERZA (familias Isopod, Lightdrog y Skylance, todas sus formas).
Trabaja sobre el .glb, encima de las animaciones que ya habia (glb_lib.py), y SIN mover el instante en que conecta cada golpe:
  - anticipacion: antes de pegar se encoge, abre las pinzas, mira al rival;   - golpe seco: acelera hasta el instante exacto;
  - segunda parte: desgarra, cornea, remata con la cola;   - inercia: la cola y las antenas llegan tarde y rebotan;
  - las patas que estaban apoyadas SIGUEN clavadas en el suelo (se recolocan con IK).
Cuanto mayor es la forma, mas exagerado (Pup 0,8 · Colt 1 · Max 1,15 · Oscuro 1,3), y cada una suma lo suyo: la guadana
y el hacha del Isopod Oscuro, la maza del Lightdrog Max y del Oscuro.
El Skylance, ademas, nada mejor en reposo y al avanzar: la cola hace una onda que la recorre y las puntas de las alas llegan tarde.
Uso: python3 ataques_pro.py <entrada.glb> <salida.glb> isopod|lightdrog|skylance pup|colt|max|dark [suelo = solo repasar que nada se hunda]
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb_lib import Glb

ent, sal, familia, forma = sys.argv[1:5]
ISO = familia == 'isopod'
AMP = {'pup': .8, 'colt': 1., 'max': 1.15, 'dark': 1.3}[forma]
GRANDE = forma in ('max', 'dark')
FPS = 25
g = Glb(ent)
ND = g.j['nodes']
NOM = {n.get('name'): i for i, n in enumerate(ND)}
PA = {c: i for i, n in enumerate(ND) for c in n.get('children', [])}
HU = [i for i in range(len(ND)) if i in set(g.j['skins'][0]['joints'])]
ORD = []


def _baja(i):
    ORD.append(i)
    for c in ND[i].get('children', []):
        _baja(c)


for i in range(len(ND)):
    if i not in PA:
        _baja(i)


# ---- giros
def q2m(q):
    x, y, z, w = np.moveaxis(q / np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                     2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(q.shape[:-1] + (3, 3))


def m2q(m):
    from scipy.spatial.transform import Rotation
    q = Rotation.from_matrix(m.reshape(-1, 3, 3)).as_quat()
    for i in range(1, len(q)):                                 # que no salte de signo
        if q[i] @ q[i - 1] < 0:
            q[i] *= -1
    return q


def eje(a, grados):
    """matrices de giro alrededor de un eje fijo (x, y, z) para cada fotograma"""
    t = np.radians(grados)
    c, s, o, u = np.cos(t), np.sin(t), np.zeros_like(t), np.ones_like(t)
    f = {'x': [u, o, o, o, c, -s, o, s, c], 'y': [c, o, s, o, u, o, -s, o, c], 'z': [c, -s, o, s, c, o, o, o, u]}[a]
    return np.stack(f, -1).reshape(-1, 3, 3)


def entre(a, b):
    """el giro mas corto que lleva la direccion a a la b"""
    a, b = a / np.linalg.norm(a, axis=1, keepdims=True), b / np.linalg.norm(b, axis=1, keepdims=True)
    v, c = np.cross(a, b), (a * b).sum(1)
    k = np.zeros((len(a), 3, 3))
    k[:, 0, 1], k[:, 0, 2], k[:, 1, 0], k[:, 1, 2], k[:, 2, 0], k[:, 2, 1] = -v[:, 2], v[:, 1], v[:, 2], -v[:, 0], -v[:, 1], v[:, 0]
    return np.eye(3) + k + k @ k / np.maximum(1 + c, 1e-6)[:, None, None]


# ---- curvas
def K(t, *cl):
    """claves (instante, valor[, llegada]): 'io' suave, 'in' acelera y choca, 'out' sale disparado y frena, 'reb' se pasa y vuelve"""
    r = np.full(len(t), float(cl[0][1]))
    for a, b in zip(cl[:-1], cl[1:]):
        k = np.clip((t - a[0]) / (b[0] - a[0]), 0, 1)
        m = b[2] if len(b) > 2 else 'io'
        e = {'io': k * k * (3 - 2 * k), 'in': k ** 3, 'out': 1 - (1 - k) ** 3, 'reb': 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2}[m]
        r = np.where(t >= a[0], a[1] + (b[1] - a[1]) * e, r)
    return r


def onda(t, a, b, hz, amp, apaga=True):
    """sacudida entre a y b que se va apagando"""
    k = np.clip((t - a) / (b - a), 0, 1)
    env = np.where((t > a) & (t < b), (1 - k) if apaga else np.sin(np.pi * k), 0)
    return amp * env * np.sin(2 * np.pi * hz * (t - a))


def temblor(t, a, b, amp):
    k = np.clip((t - a) / (b - a), 0, 1)
    return np.where((t > a) & (t < b), amp * k * np.sin(t * 95) * np.cos(t * 41), 0)


def lento(x, seg):
    """lo mismo, pero llegando tarde"""
    f = np.arange(len(x)) - seg * FPS
    return np.interp(f, np.arange(len(x)), x)


def muelle(x, k=130., d=9.):
    """lo que se retrasa algo colgado de un muelle (devuelve la diferencia: inercia)"""
    y, v, r = x[0], 0., np.zeros(len(x))
    for i in range(len(x)):
        for _ in range(8):
            v += (k * (x[i] - y) - d * v) / FPS / 8
            y += v / FPS / 8
        r[i] = y - x[i]
    return r


def hijos(i):
    return [i] + [q for c in ND[i].get('children', []) for q in hijos(c)]


def _piel():
    """los vertices de cada hueso (los que son suyos de verdad), vistos desde el hueso"""
    sk = g.j['skins'][0]
    ibm = g.acc(sk['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
    r = {i: [] for i in range(len(ND))}
    for q in [q for m in g.j['meshes'] for q in m['primitives']]:
        P_, J_, W_ = (g.acc(q['attributes'][k]) for k in ('POSITION', 'JOINTS_0', 'WEIGHTS_0'))
        W_ = W_ / np.maximum(W_.sum(1, keepdims=True), 1e-9)
        for k, i in enumerate(sk['joints']):
            m = (W_ * (J_ == k)).sum(1) > .55
            if m.any():
                r[i].append((np.c_[P_[m], np.ones(m.sum())] @ ibm[k].T)[::4, :3])
    return {i: np.concatenate(v) if v else np.zeros((0, 3)) for i, v in r.items()}


PIEL = _piel()


class Pose:
    """la animacion entera: posicion y giro de cada hueso en cada fotograma, en el espacio del modelo"""

    def __init__(s, an):
        s.can = {(ND[c['target']['node']]['name'], c['target']['path']): an['samplers'][c['sampler']] for c in an['channels']}
        s.n = max(len(g.acc(x['output'])) for x in s.can.values())
        t1 = max(g.acc(x['input'])[-1, 0] for x in s.can.values())
        s.t = np.linspace(t1 - (s.n - 1) / FPS, t1, s.n)
        s.LT, s.LR = {}, {}
        for i in ORD:
            nd = ND[i]
            T, Q = np.tile(np.array(nd.get('translation', [0, 0, 0.]), float), (s.n, 1)), np.tile(np.array(nd.get('rotation', [0, 0, 0, 1.]), float), (s.n, 1))
            for ca, X in (('translation', T), ('rotation', Q)):
                q = s.can.get((nd.get('name'), ca))
                if q:
                    v = g.acc(q['output']).astype(float)
                    ti = g.acc(q['input'])[:, 0]
                    X[:] = v if len(v) == s.n else np.stack([np.interp(s.t, ti, v[:, k]) for k in range(v.shape[1])], 1)
            s.LT[i], s.LR[i] = T, q2m(Q)
        s.GP, s.GR = s.directa({}, {})
        s.GP0, s.GR0 = dict(s.GP), dict(s.GR)
        s.giros, s.mueve = {}, {}

    def directa(s, giros, mueve):
        P, R = {}, {}
        for i in ORD:
            if i in PA:
                p = P[PA[i]] + np.einsum('fij,fj->fi', R[PA[i]], s.LT[i])
                r = R[PA[i]] @ s.LR[i]
            else:
                p, r = s.LT[i].copy(), s.LR[i].copy()
            if i in mueve:
                p = p + mueve[i]
            if i in giros:
                r = giros[i] @ r
            P[i], R[i] = p, r
        return P, R

    # sube: morro arriba · lado: hacia su izquierda (+x) · ladea: alabeo
    def gira(s, hueso, sube=0, lado=0, ladea=0):
        i = NOM.get(hueso)
        if i is None:
            return
        u = np.ones(s.n)
        m = eje('y', lado * u) @ eje('x', -sube * u) @ eje('z', ladea * u)
        s.giros[i] = m @ s.giros[i] if i in s.giros else m

    def pinza(s, hueso, abre=0, sube=0):
        """las dos a la vez, en espejo"""
        for l, sg in (('.L', 1), ('.R', -1)):
            s.gira(hueso + l, sube=sube, lado=sg * abre)

    def lleva(s, hueso, x=0, y=0, z=0):
        i = NOM[hueso]
        u = np.ones(s.n)
        s.mueve[i] = s.mueve.get(i, 0) + np.stack([x * u, y * u, z * u], 1)

    def cierra(s):
        s.GP, s.GR = s.directa(s.giros, s.mueve)

    def voltereta(s, grados):
        """gira el cuerpo entero alrededor de su centro"""
        c = np.mean([s.GP[NOM[h]] for h in ('hips', 'spine', 'head', 'tail1', 'tail2')], axis=0)
        m = eje('x', grados)
        for i in HU:
            s.GP[i] = c + np.einsum('fij,fj->fi', m, s.GP[i] - c)
            s.GR[i] = m @ s.GR[i]

    def pata(s, a, b, punta, destino, peso):
        """IK de dos huesos: la punta va a 'destino'. a = cadera, b = rodilla, punta(P, R) = donde esta la punta"""
        A, B = NOM[a], NOM[b]
        h, k, e = s.GP[A], s.GP[B], punta(s.GP, s.GR)
        obj = e + (destino - e) * peso[:, None]
        l1, l2 = np.linalg.norm(k - h, axis=1), np.linalg.norm(e - k, axis=1)
        d = obj - h
        L = np.linalg.norm(d, axis=1)
        L2 = np.clip(L, abs(l1 - l2) * 1.02 + 1e-5, (l1 + l2) * .999)
        d = d / np.maximum(L, 1e-6)[:, None]
        obj = h + d * L2[:, None]
        # la rodilla sigue doblando hacia donde doblaba
        k0 = s.GP0[B] - s.GP0[A]
        lado = k0 - d * (k0 * d).sum(1)[:, None]
        lado /= np.maximum(np.linalg.norm(lado, axis=1), 1e-6)[:, None]
        x = (l1 ** 2 - l2 ** 2 + L2 ** 2) / (2 * L2)
        nk = h + d * x[:, None] + lado * np.sqrt(np.maximum(l1 ** 2 - x ** 2, 0))[:, None]
        s.GR[A] = entre(k - h, nk - h) @ s.GR[A]
        s.GR[B] = entre(e - k, obj - nk) @ s.GR[B]
        s.GP[B] = nk
        return obj

    def no_hunde(s, cadena):
        """cola o pinza: si algun tramo quedaria bajo el suelo, se dobla hacia arriba lo justo (y arrastra lo que cuelga de el)"""
        for k, h in enumerate(cadena):
            i = NOM[h]
            baja, d = s.debajo(i)
            falta = np.maximum(0, .004 - baja)
            if falta.max() <= 0:
                continue
            falta = np.maximum.reduce([np.roll(np.pad(falta, 4), q)[4:-4] for q in range(-2, 3)])
            falta = np.convolve(np.pad(falta, 2, 'edge'), np.ones(5) / 5, 'valid')
            v = d - s.GP[i]                                    # del nacimiento del tramo al punto mas bajo
            w = v + np.stack([0 * falta, falta * 1.15, 0 * falta], 1)
            m = entre(v + 1e-9, w + 1e-9)
            for q in hijos(i):
                s.GP[q] = s.GP[i] + np.einsum('fij,fj->fi', m, s.GP[q] - s.GP[i])
                s.GR[q] = m @ s.GR[q]

    def debajo(s, i):
        """el punto mas bajo de la piel de ese hueso en cada fotograma"""
        V = PIEL[i]
        if not len(V):
            return np.full(s.n, 9.), s.GP[i]
        y = s.GP[i][:, None, 1] + np.einsum('fj,vj->fv', s.GR[i][:, 1], V)
        k = y.argmin(1)
        return y.min(1), s.GP[i] + np.einsum('fij,fj->fi', s.GR[i], V[k])

    def debajo0(s, i):
        """lo mismo, en la animacion de antes"""
        return (s.GP0[i][:, None, 1] + np.einsum('fj,vj->fv', s.GR0[i][:, 1], PIEL[i])).min(1)

    def suelo(s, menos=()):
        return np.min([s.debajo(i)[0] for i in HU if len(PIEL[i]) and ND[i]['name'] not in menos], axis=0)

    def escribe(s):
        for i in HU:
            nm = ND[i]['name']
            R, P = (s.GR[PA[i]], s.GP[PA[i]]) if i in PA else (np.tile(np.eye(3), (s.n, 1, 1)), np.zeros((s.n, 3)))
            lr = np.einsum('fji,fjk->fik', R, s.GR[i])
            lt = np.einsum('fji,fj->fi', R, s.GP[i] - P)
            for ca, v, v0, tipo in (('rotation', lr, s.LR[i], 'VEC4'), ('translation', lt, s.LT[i], 'VEC3')):
                q = s.can.get((nm, ca))
                if q is None or abs(v - v0).max() < 1e-5:
                    continue
                q['output'] = g.nuevo(m2q(v) if ca == 'rotation' else v, tipo)
                q['input'] = s.reloj()
                q['interpolation'] = 'LINEAR'

    def reloj(s):
        if not hasattr(s, '_r'):
            s._r = g.nuevo(s.t, 'SCALAR')
        return s._r


COLA = [f'tail{k}' for k in range(1, 6) if f'tail{k}' in NOM]
TRONCO = 'spine2' if 'spine2' in NOM else 'spine'
largo = lambda p: np.linalg.norm(p.GP0[NOM['head']][0] - p.GP0[NOM['hips']][0])


def cola(p, curva, retraso=.05, lado=None):
    """la curva recorre la cola como un latigo: cada tramo llega un poco mas tarde"""
    for k, h in enumerate(COLA):
        p.gira(h, sube=-lento(curva, retraso * k) * (.7 + .15 * k), lado=0 if lado is None else lento(lado, retraso * k) * (.6 + .2 * k))


def inercia(p, f=1.):
    """lo que cuelga se queda atras cuando el cuerpo arranca, frena o cae"""
    h = p.GP0[NOM['hips']] + p.mueve.get(NOM['hips'], 0) + p.mueve.get(NOM.get('cog', -1), 0)
    L = largo(p)
    y, z = muelle(h[:, 1] / L), muelle(h[:, 2] / L)
    for k, hu in enumerate(COLA):
        p.gira(hu, sube=-np.clip(lento(y * 38 - z * 10, .03 * k), -13, 5) * f)
    for l in '.L', '.R':
        for a, q in (('ant1', 1.), ('ant2', 1.5)):
            p.gira(a + l, sube=np.clip(y * 70 - z * 60, -30, 30) * f * q)


# ===================================================================== ISOPOD
def punta_pie(l):
    """donde acaba la una de la pata: su vertice mas lejano de la rodilla"""
    V = PIEL[NOM[l]]
    return V[np.argmax(np.linalg.norm(V, axis=1))]


def iso(p, an):
    t, a, L = p.t, AMP, largo(p)
    osc = forma == 'dark'
    if an == 'attack0':                                        # VENTOSA: se arma como un muelle, se lanza y desgarra
        H = .96
        p.lleva('hips', y=K(t, (0, 0), (.5, -.07), (.72, -.08), (H, .06, 'in'), (1.3, -.03, 'reb'), (2.1, 0)) * L * a,
                z=K(t, (0, 0), (.5, -.16), (.74, -.20), (H, .22, 'in'), (1.5, .16), (2.1, 0)) * L * a)
        p.gira('hips', sube=K(t, (0, 0), (.55, 7), (.74, 8), (H, -9, 'in'), (1.4, -3, 'reb'), (2.1, 0)) * a)
        p.gira(TRONCO, sube=K(t, (0, 0), (.55, 13), (.74, 15), (H, -17, 'in'), (1.4, -4, 'reb'), (2.1, 0)) * a)
        p.gira('head', sube=K(t, (0, 0), (.55, 12), (.76, 16), (H, -20, 'in'), (1.25, 4, 'reb'), (2.1, 0)) * a,
               lado=onda(t, H + .04, 1.95, 3.4, 15 * a), ladea=onda(t, H + .10, 1.95, 3.4, 11 * a))
        ab = K(t, (0, 0), (.5, 34), (.76, 42), (H, -26, 'in'), (1.16, 24), (1.34, -20, 'in'), (1.6, 8, 'reb'), (2.2, 0))      # dos tijeretazos
        su = K(t, (0, 0), (.5, 24), (.76, 30), (H, -16, 'in'), (1.16, 16), (1.34, -14, 'in'), (2.0, 0))
        p.pinza('garra', ab * a, su * a)
        p.pinza('garra2', .55 * ab * a)
        p.pinza('pinza', .5 * ab * a)
        cola(p, K(t, (0, 0), (.6, 9), (.80, 11), (H + .05, 24 if osc else 13, 'in'), (1.35, -5, 'reb'), (2.2, 0)) * a)
    elif an == 'ataque_latido':                                # CHORRO: se alza, traga agua, tiembla... y escupe con todo el cuerpo
        H = 1.44
        p.gira('hips', sube=K(t, (0, 0), (.6, 6), (1.28, 9), (H + .04, -5, 'in'), (1.9, 0, 'reb')) * a)
        p.gira(TRONCO, sube=K(t, (0, 0), (.6, 12), (1.28, 18), (H + .04, -13, 'in'), (1.75, -6, 'reb'), (2.5, 0)) * a + temblor(t, .8, H, 2.4))
        p.gira('head', sube=K(t, (0, 0), (.6, 12), (1.28, 24), (H + .02, -22, 'in'), (1.8, -9, 'reb'), (2.5, 0)) * a + temblor(t, .8, H, 4) + onda(t, H, 2.1, 9, 4),
               lado=onda(t, H, 2.1, 7, 3.5))
        p.lleva('hips', z=K(t, (0, 0), (1.25, -.06), (H, .05, 'in'), (H + .16, -.20, 'out'), (2.5, 0)) * L * a, y=onda(t, .15, 1.2, 2.6, .025 * L, False))
        p.pinza('garra', K(t, (0, 0), (1.2, 30), (H + .04, 44, 'in'), (1.9, 20), (2.5, 0)) * a, K(t, (0, 0), (1.2, 20), (H + .04, -14, 'in'), (2.4, 0)) * a)
        p.pinza('pinza', K(t, (0, 0), (1.2, 18), (H, 26, 'in'), (2.4, 0)) * a)
        cola(p, K(t, (0, 0), (1.2, -5), (H + .10, 17, 'in'), (1.9, -4, 'reb'), (2.6, 0)) * a)
    elif an == 'ataque_pisoton':                               # RODILLO: se planta, se cierra de golpe y al abrirse remata
        p.gira(TRONCO, sube=K(t, (0, 0), (.20, 12, 'out'), (.42, 0, 'in'), (2.35, 0), (2.62, 20, 'out'), (2.80, -7, 'in'), (3.15, 0)) * a)
        p.gira('head', sube=K(t, (0, 0), (.20, 14, 'out'), (.42, 0, 'in'), (2.35, 0), (2.62, 22, 'out'), (2.80, -10, 'in'), (3.15, 0)) * a,
               lado=onda(t, 2.62, 3.15, 4.5, 9 * a))
        p.pinza('garra', K(t, (0, 0), (.20, 26, 'out'), (.42, 0, 'in'), (2.35, 0), (2.62, 38, 'out'), (2.80, -10, 'in'), (3.15, 0)) * a,
                K(t, (2.35, 0), (2.62, 26, 'out'), (2.80, -8, 'in'), (3.15, 0)) * a)
        cola(p, K(t, (0, 0), (.20, 8, 'out'), (.42, 0, 'in'), (2.35, 0), (2.60, 16, 'out'), (2.85, -7, 'in'), (3.15, 0)) * a)
    elif an == 'ataque_sobrecarga':                            # BOLA SISMICA: mas alta, con voltereta extra, y al abrirse clava la cola
        H = 1.76
        aire = K(t, (.80, 0), (1.25, 1, 'out'), (H, 0, 'in'))
        p.lleva('hips', y=aire * .10 * L * a - K(t, (H, 0), (H + .05, .05, 'out'), (2.1, 0)) * L)
        f = 2.95 if GRANDE else 2.8
        p.gira(TRONCO, sube=K(t, (0, 0), (.20, 12, 'out'), (.42, 0, 'in'), (2.45, 0), (f - .22, 18, 'out'), (f, -9, 'in'), (3.5, 0)) * a)
        p.gira('head', sube=K(t, (0, 0), (.20, 14, 'out'), (.42, 0, 'in'), (2.45, 0), (f - .22, 22, 'out'), (f, -14, 'in'), (3.5, 0)) * a, lado=onda(t, f, 3.55, 4.2, 9 * a))
        p.pinza('garra', K(t, (0, 0), (.20, 26, 'out'), (.42, 0, 'in'), (2.45, 0), (f - .2, 40, 'out'), (f, -14, 'in'), (3.5, 0)) * a,
                K(t, (2.45, 0), (f - .2, 30, 'out'), (f, -12, 'in'), (3.5, 0)) * a)
        cola(p, K(t, (2.4, 0), (f - .18, 26 if GRANDE else 14, 'out'), (f + .04, -9, 'in'), (3.55, 0, 'reb')) * a)
    inercia(p, .8)
    p.cierra()
    if an == 'ataque_sobrecarga':
        p.voltereta(K(t, (.80, 0), (1.72, 360)))
    PATAS = [f'{q}{i}{l}' for q in ('pata', 'pie') for i in range(1, 8) for l in ('.L', '.R')]
    p.no_hunde(COLA)
    p.no_hunde([TRONCO, 'head'])
    for l in '.L', '.R':
        p.no_hunde([h + l for h in ('garra', 'garra2', 'garra3', 'pinza') if h + l in NOM])
    falta = np.maximum(0, -p.suelo(PATAS) - .004)              # y si aun asi el cuerpo se hunde, se levanta entero
    falta = np.convolve(np.pad(np.maximum.reduce([np.roll(np.pad(falta, 4), q)[4:-4] for q in range(-2, 3)]), 2, 'edge'), np.ones(5) / 5, 'valid')
    for i in HU:
        p.GP[i] = p.GP[i] + np.stack([0 * falta, falta, 0 * falta], 1)
    # patas: las que pisaban, siguen pisando donde pisaban
    for i in range(1, 8):
        for l in '.L', '.R':
            if f'pie{i}{l}' in NOM and len(PIEL[NOM[f'pie{i}{l}']]):
                c = punta_pie(f'pie{i}{l}')
                j = NOM[f'pie{i}{l}']
                pun = lambda P, R, j=j, c=c: P[j] + R[j] @ c
                des = pun(p.GP0, p.GR0)
                suelo = np.percentile(des[:, 1], 8)
                w = 1 - np.clip((des[:, 1] - suelo) / (.16 * L), 0, 1)
                w = np.convolve(np.pad(w, 2, 'edge'), np.ones(5) / 5, 'valid')
                if an == 'ataque_sobrecarga':
                    w = w * (1 - np.clip(aire * 4, 0, 1))
                if an in ('attack0',):                       # al lanzarse, las patas dan el paso con el cuerpo (si no, se estiran)
                    des = des + np.stack([0 * t, 0 * t, .55 * p.mueve[NOM['hips']][:, 2]], 1)
                p.pata(f'pata{i}{l}', f'pie{i}{l}', pun, des, w)


# ================================================================== LIGHTDROG
def dog(p, an):
    t, a, L = p.t, AMP, largo(p)
    osc = forma == 'dark'
    mano = dict(L=np.zeros((p.n, 3)), R=np.zeros((p.n, 3)))
    pie = dict(L=np.zeros((p.n, 3)), R=np.zeros((p.n, 3)))

    def pone(m, x=0, y=0, z=0):
        for l, sg in (('L', 1), ('R', -1)):
            m[l] += np.stack([sg * x * np.ones(p.n), y * np.ones(p.n), z * np.ones(p.n)], 1) * L
    if an == 'attack0':                                        # SALTO RELAMPAGO: menea la grupa, vuela estirado y cornea al caer
        H = p.H
        p.gira('hips', lado=onda(t, .06, .44, 5.2, 8 * a, False), ladea=onda(t, .06, .44, 5.2, 4, False),
               sube=K(t, (0, 0), (.40, -7), (.62, 11, 'out'), (H, -9, 'in'), (1.5, 0, 'reb')) * a)
        p.gira('spine', sube=K(t, (0, 0), (.40, -5), (.62, 13, 'out'), (H, -13, 'in'), (1.5, 0, 'reb')) * a)
        p.gira('neck', sube=K(t, (0, 0), (.42, -8), (.66, 12, 'out'), (H - .03, -20, 'in'), (H + .22, 20, 'out'), (1.75, 0)) * a)
        p.gira('head', sube=K(t, (0, 0), (.42, 10), (.70, 14, 'out'), (H - .03, -20, 'in'), (H + .24, 26, 'out'), (1.8, 0)) * a,
               lado=onda(t, H + .20, 2.0, 3.6, 14 * a), ladea=onda(t, H + .25, 2.0, 3.6, 10 * a))
        aire = K(t, (.46, 0), (.72, 1, 'out'), (H - .02, 0, 'in'))
        pone(mano, x=.08 * aire, y=.18 * aire * a, z=.30 * aire * a)
        pone(pie, x=.03 * aire, y=.05 * aire, z=-.24 * aire * a)
        cola(p, K(t, (0, 0), (.42, 9), (.70, -7, 'out'), (H, 12, 'in'), (1.6, -3, 'reb'), (2.2, 0)) * a, .045, onda(t, .06, .46, 5.2, 10, False))
    elif an == 'ataque_pisoton':                               # PISOTON: se alza mas, bracea en el aire y se deja caer entero
        H = p.H
        p.gira('hips', sube=K(t, (0, 0), (.28, -4), (.62, 9, 'out'), (H - .12, 11), (H, -7, 'in'), (H + .5, 0, 'reb')) * a)
        p.gira('spine', sube=K(t, (0, 0), (.28, -5), (.62, 11, 'out'), (H - .12, 14), (H, -10, 'in'), (H + .5, 0, 'reb')) * a)
        p.gira('head', sube=K(t, (0, 0), (.62, -14, 'out'), (H - .12, 10), (H, -16, 'in'), (H + .45, 5, 'reb'), (H + .9, 0)) * a,
               lado=onda(t, .55, H, 3.2, 8, False) + onda(t, H + .15, H + 1.2, 3.8, 9 * a))
        alza = K(t, (.30, 0), (.62, 1, 'out'), (H - .10, 1), (H, 0, 'in'))
        for l, f0 in (('L', 0), ('R', np.pi)):                 # manotea: primero una, luego otra
            mano[l] += np.stack([0 * t, alza * (.14 + .12 * np.sin(2 * np.pi * 3 * t + f0)) * a, alza * (.10 + .10 * np.cos(2 * np.pi * 3 * t + f0)) * a], 1) * L
        p.lleva('cog', y=K(t, (0, 0), (H - .10, .04), (H + .03, -.10, 'in'), (H + .22, .05, 'out'), (H + .42, -.03), (H + .7, 0)) * L * a)
        cola(p, K(t, (0, 0), (.62, -5, 'out'), (H - .1, 10), (H + .03, -9, 'in'), (H + .3, 7, 'reb'), (H + .9, 0)) * a)
    elif an == 'ataque_mazazo':                                # MAZAZO: mira por encima del hombro, arma la cola y la descarga dos veces
        H = p.H
        mira = K(t, (.15, 0), (.65, 1), (H + .35, 1), (H + .85, 0))
        p.gira('neck', lado=22 * mira, sube=6 * mira)
        p.gira('head', lado=26 * mira, ladea=-8 * mira, sube=K(t, (H - .1, 0), (H, -12, 'in'), (H + .5, 0, 'reb')))
        p.gira('spine', lado=9 * mira)
        p.lleva('cog', y=K(t, (0, 0), (.6, -.05), (H - .15, .06), (H + .02, -.12, 'in'), (H + .24, .04, 'out'), (H + .42, -.07, 'in'), (H + .9, 0)) * L * a,
                z=K(t, (.3, 0), (H - .2, .06), (H, -.12, 'in'), (H + .8, 0)) * L * a)
        p.gira('hips', sube=K(t, (.2, 0), (H - .15, -7), (H, 8, 'in'), (H + .24, -3, 'out'), (H + .42, 5, 'in'), (H + .9, 0)) * a)
        golpe = K(t, (.15, 0), (.7, 10), (H - .20, 15), (H - .02, -12, 'in'), (H + .26, 12, 'out'), (H + .42, -8, 'in'), (H + .95, 0, 'reb'))
        cola(p, golpe * a, .02, K(t, (.1, 0), (.5, 12), (H - .25, -10), (H, 0, 'in')) * a)
    elif an == 'ataque_latido':                                # LATIDO: se encoge cargando, tiembla y el disparo le sacude entero
        H = p.H
        p.gira('spine', sube=K(t, (0, 0), (H * .7, -6), (H - .06, -9), (H + .04, 12, 'in'), (H + .5, 3, 'reb'), (H + 1.1, 0)) * a + temblor(t, .4, H, 2))
        p.gira('neck', sube=K(t, (0, 0), (H - .10, -10), (H + .04, 14, 'in'), (H + .6, 0, 'reb')) * a)
        p.gira('head', sube=K(t, (0, 0), (H - .10, -10), (H + .03, 16, 'in'), (H + .7, 0, 'reb')) * a + temblor(t, .4, H, 3.4),
               lado=onda(t, H + .05, H + 1.1, 5.5, 8 * a), ladea=onda(t, H + .05, H + 1.1, 5.5, 6))
        p.lleva('cog', y=K(t, (0, 0), (H - .08, -.10), (H + .05, .07, 'in'), (H + .3, -.05, 'out'), (H + .8, 0)) * L * a,
                z=K(t, (0, 0), (H - .08, -.10), (H + .02, .08, 'in'), (H + .18, -.16, 'out'), (H + 1., 0)) * L * a)
        cola(p, K(t, (0, 0), (H - .1, 13), (H + .06, -12, 'in'), (H + .5, 6, 'reb'), (H + 1.1, 0)) * a + temblor(t, .4, H, 3))
    elif an == 'ataque_sobrecarga':                            # SOBRECARGA: ruge a dos patas con los brazos abiertos y se estrella
        H, S = p.H, 2.02                                       # H: el estallido, al alzarse; S: cuando vuelve a caer
        ru = K(t, (H - .20, 0), (H + .02, 1, 'in'), (S - .16, 1), (S, 0, 'in'))
        p.gira('hips', sube=K(t, (0, 0), (H - .2, -6), (H + .03, 9, 'in'), (S - .16, 6), (S, -8, 'in'), (S + .6, 0, 'reb')) * a)
        p.gira('spine', sube=K(t, (0, 0), (H - .2, -7), (H + .03, 13, 'in'), (S - .16, 8), (S, -12, 'in'), (S + .6, 0, 'reb')) * a + temblor(t, .3, H, 2.4))
        p.gira('head', sube=K(t, (0, 0), (H - .2, -12), (H + .02, 18, 'in'), (S - .16, 8), (S, -22, 'in'), (S + .5, 6, 'reb'), (S + 1.1, 0)) * a + temblor(t, .3, H, 3),
               lado=ru * 12 * a * np.sin(2 * np.pi * 2.8 * (t - H)) + onda(t, S + .1, S + 1.3, 3.6, 9 * a), ladea=ru * 7 * np.sin(2 * np.pi * 2.8 * (t - H) + 1.3))
        pone(mano, x=.16 * ru * a, y=.10 * ru * a, z=.04 * ru)
        p.lleva('cog', y=K(t, (0, 0), (H - .2, -.09), (H + .03, .05, 'in'), (S - .16, .04), (S + .03, -.12, 'in'), (S + .22, .06, 'out'), (S + .45, -.03), (S + .8, 0)) * L * a)
        cola(p, K(t, (0, 0), (H - .2, 10), (H + .06, -12, 'in'), (S - .16, 12), (S + .04, -10, 'in'), (S + .4, 6, 'reb'), (S + 1.1, 0)) * a + temblor(t, .3, H, 3) + ru * 2.5 * np.sin(t * 60))
    inercia(p, .7)
    for vuelta in range(4):                                    # si el pecho o los codos se meten en el suelo, se agacha un poco menos
        p.cierra()
        p.no_hunde(COLA)
        for _ in range(2):
            p.no_hunde(['neck', 'head', 'jaw'])                    # al agacharse, la barbilla se queda a ras de suelo
        # manos y pies: clavados donde estaban (o donde los lleva el ataque) y el resto de la pata, con IK
        for fem, tib, ex, ik, ex_ in (('thigh', 'shin', 'foot', 'ik_leg', pie), ('arm', 'forearm', 'hand', 'ik_arm', mano)):
            for l in 'L', 'R':
                j = NOM[f'{ex}.{l}']
                des = p.GP0[j] + ex_[l]
                # el tobillo no es exactamente la punta de la tibia: se conserva la distancia de siempre
                tb = NOM[f'{tib}.{l}']
                loc = np.einsum('fji,fj->fi', p.GR0[tb], p.GP0[j] - p.GP0[tb])
                pun = lambda P, R, tb=tb, loc=loc: P[tb] + np.einsum('fij,fj->fi', R[tb], loc)
                fin = p.pata(f'{fem}.{l}', f'{tib}.{l}', pun, des, np.ones(p.n))
                for q in (j, NOM[f'{ik}.{l}']):
                    p.GP[q] = p.GP0[q] + (fin - p.GP0[j])
        no = COLA + ['foot.L', 'foot.R', 'hand.L', 'hand.R', 'ik_arm.L', 'ik_arm.R', 'ik_leg.L', 'ik_leg.R']
        falta = np.maximum(0, -p.suelo(no) - .012)
        if falta.max() < .004 or vuelta == 3:
            break
        falta = np.maximum.reduce([np.roll(np.pad(falta, 4), q)[4:-4] for q in range(-3, 4)])
        p.lleva('cog', y=np.convolve(np.pad(falta, 3, 'edge'), np.ones(7) / 7, 'valid') * .9)


# =================================================================== SKYLANCE
def sky(p, an):
    """vuela: no pisa nada. Todo se mide desde su propio cuerpo (gira sobre si mismo y hace toneles)"""
    t, a, L = p.t, AMP, largo(p)
    sk = g.j['skins'][0]
    k = sk['joints'].index(NOM['hips'])
    rep = np.linalg.inv(g.acc(sk['inverseBindMatrices']).reshape(-1, 4, 4)[k].T)[:3, :3]
    rep = rep / np.linalg.norm(rep, axis=0)
    B = p.GR0[NOM['hips']] @ rep.T                             # hacia donde mira el cuerpo en cada fotograma

    def gira(h, sube=0, lado=0, ladea=0):
        i = NOM.get(h)
        if i is None:
            return
        u = np.ones(p.n)
        m = B @ (eje('y', lado * u) @ eje('x', -sube * u) @ eje('z', ladea * u)) @ B.transpose(0, 2, 1)
        p.giros[i] = m @ p.giros[i] if i in p.giros else m

    def alas(sube=0, atras=0, tarde=.05):
        """las dos a la vez; cada tramo llega un poco mas tarde (la punta latiguea)"""
        u = np.ones(p.n)
        for q in 1, 2, 3:
            f = {1: .55, 2: .35, 3: .45}[q]
            su, at = lento(sube * u, tarde * (q - 1)) * f, lento(atras * u, tarde * (q - 1)) * f
            for l, sg in ('.L', 1), ('.R', -1):
                gira(f'ala{q}{l}', ladea=sg * su, lado=sg * at)

    def rabo(sube=0, lado=0, tarde=.05):
        u = np.ones(p.n)
        for q, h in enumerate(COLA):
            gira(h, sube=-lento(sube * u, tarde * q) * (.7 + .12 * q), lado=lento(lado * u, tarde * q) * (.6 + .16 * q))
        gira('cola_inf', sube=-lento(sube * u, tarde * 3) * .8, lado=lento(lado * u, tarde * 3) * .9)

    def pelvicas(sube=0, atras=0):
        for l, sg in ('.L', 1), ('.R', -1):
            gira('aleta_pel' + l, ladea=sg * sube, lado=sg * atras)

    def lleva(x=0, y=0, z=0):
        u = np.ones(p.n)
        p.lleva('hips', x * u, y * u, z * u)

    if an in ('idle', 'walk'):                                 # nadar: una onda que recorre el cuerpo (ciclos enteros: el bucle cierra)
        fa = 2 * np.pi * (t - t[0]) / (t[-1] - t[0])
        cic, am = (2, 1.) if an == 'idle' else (1, 1.7)
        for q, h in enumerate(COLA):
            gira(h, lado=am * (2.2 + 1.1 * q) * np.sin(cic * fa - .75 * q))
        gira('cola_inf', lado=am * 4.5 * np.sin(cic * fa - 2.6))
        gira('spine', lado=am * 1.3 * np.sin(cic * fa + 1.2))
        gira('head', lado=-am * 1.6 * np.sin(cic * fa + .8))
        al = 4 if an == 'idle' else 2
        for l, sg in ('.L', 1), ('.R', -1):
            gira('ala3' + l, ladea=sg * 7 * am * np.sin(al * fa - 1.4), lado=sg * 3 * np.sin(al * fa - .6))
            gira('aleta_pel' + l, ladea=sg * 5 * am * np.sin(cic * fa - 1.1), lado=3 * am * np.sin(cic * fa - 2.))
    elif an == 'attack0':                                      # embestida: recoge las alas, pica y muerde sacudiendo la presa
        H = 1.05
        lleva(y=K(t, (0, 0), (.6, .07), (.85, .09), (H, -.05, 'in'), (1.5, .03, 'reb'), (2.3, 0)) * L * a,
              z=K(t, (0, 0), (.6, -.16), (.85, -.22), (H, .22, 'in'), (1.5, .10), (2.3, 0)) * L * a)
        gira('hips', sube=K(t, (0, 0), (.7, 9), (.85, 10), (H, -9, 'in'), (1.5, 3, 'reb'), (2.3, 0)) * a)
        gira('neck', sube=K(t, (0, 0), (.7, 9), (.85, 11), (H, -9, 'in'), (1.4, 0, 'reb')) * a)
        gira('head', sube=K(t, (0, 0), (.7, 9), (.85, 12), (H, -10, 'in'), (1.4, 0, 'reb')) * a, lado=onda(t, H + .04, 1.9, 3.6, 13 * a), ladea=onda(t, H + .08, 1.9, 3.6, 10 * a))
        alas(K(t, (0, 0), (.7, 16), (.85, 18), (H, -20, 'in'), (1.5, 6, 'reb'), (2.2, 0)) * a, K(t, (0, 0), (.85, 6), (H, -26, 'in'), (1.7, 0)) * a)
        rabo(K(t, (0, 0), (.8, -10), (H + .05, 16, 'in'), (1.5, -5, 'reb'), (2.3, 0)) * a, onda(t, H, 2.2, 2.4, 9 * a))
        pelvicas(K(t, (0, 0), (.8, -14), (H, 16, 'in'), (1.7, 0, 'reb')) * a)
    elif an == 'ataque_pisoton':                               # COLETAZO: se arquea con la cola recogida, la descarga como un latigo y remata del reves
        H = 1.30
        lleva(y=K(t, (0, 0), (.95, .08), (H, -.06, 'in'), (1.7, .04, 'reb'), (2.6, 0)) * L * a)
        gira('hips', sube=K(t, (0, 0), (.95, -8), (H, 9, 'in'), (1.55, -4, 'reb'), (2.5, 0)) * a)
        gira('spine', sube=K(t, (0, 0), (.95, 9), (H, -7, 'in'), (1.7, 0, 'reb')) * a)
        gira('head', sube=K(t, (0, 0), (.95, 12), (H, -8, 'in'), (1.7, 0, 'reb')) * a)
        rabo(K(t, (0, 0), (.95, 8), (H - .12, 9), (H + .03, -15, 'in'), (1.62, 11), (1.80, -11, 'in'), (2.2, 4, 'reb'), (2.8, 0)) * a,
             K(t, (0, 0), (.95, 9), (H + .03, -8, 'in'), (1.62, -10), (1.80, 9, 'in'), (2.5, 0)) * a, .045)
        alas(K(t, (0, 0), (.95, 18), (H, -22, 'in'), (1.7, 9, 'reb'), (2.5, 0)) * a, K(t, (0, 0), (.95, -9), (H, 16, 'in'), (2.0, 0)) * a)
        pelvicas(K(t, (0, 0), (.95, 14), (H, -16, 'in'), (1.8, 0, 'reb')) * a)
    elif an == 'ataque_latido':                                # CHORRO: traga agua hinchandose, tiembla, y el disparo lo echa hacia atras
        H = 1.65
        soplo = K(t, (H - .06, 0), (H, 1, 'in'), (2.12, .8), (2.4, 0))
        lleva(y=K(t, (0, 0), (1.5, .06), (H + .05, -.02, 'in'), (2.6, 0)) * L * a,
              z=K(t, (0, 0), (1.45, -.10), (H, .09, 'in'), (H + .20, -.24, 'out'), (2.8, 0)) * L * a)
        gira('hips', sube=K(t, (0, 0), (1.45, 8), (H, -6, 'in'), (H + .22, 5, 'out'), (2.7, 0)) * a)
        gira('spine', sube=K(t, (0, 0), (1.45, 8), (H, -6, 'in'), (2.4, 0)) * a + temblor(t, .8, H, 1.6))
        gira('neck', sube=K(t, (0, 0), (1.45, 13), (H, -9, 'in'), (2.2, -3), (2.6, 0)) * a)
        gira('head', sube=K(t, (0, 0), (1.45, 14), (H, -10, 'in'), (2.2, -4), (2.6, 0)) * a + temblor(t, .8, H, 2.6) + soplo * 1.6 * np.sin(t * 57))
        gira('jaw', sube=-soplo * 9 + K(t, (0, 0), (1.2, 5), (H - .12, 6), (H - .03, 0, 'in')))
        alas(K(t, (0, 0), (1.45, 14), (H + .03, -14, 'in'), (2.1, 6, 'reb'), (2.7, 0)) * a + temblor(t, .8, H, 2.5), K(t, (0, 0), (1.45, -12), (H + .03, 26, 'in'), (2.2, 4), (2.7, 0)) * a)
        rabo(K(t, (0, 0), (1.45, 12), (H + .08, -15, 'in'), (2.1, 5, 'reb'), (2.8, 0)) * a, soplo * 3 * np.sin(t * 24))
        pelvicas(K(t, (0, 0), (1.4, -10), (H + .04, 18, 'in'), (2.4, 0, 'reb')) * a)
    elif an == 'ataque_sobrecarga':                            # MAREMOTO: hecho un ovillo temblando, revienta abriendose del todo y ondea con la ola
        H = 1.05
        lleva(y=K(t, (0, 0), (.85, -.05), (H, .16, 'in'), (1.7, .05), (3.0, 0)) * L * a)
        gira('spine', sube=K(t, (0, 0), (.85, -7), (H, 11, 'in'), (1.8, 0, 'reb')) * a + temblor(t, .3, H, 2))
        gira('neck', sube=K(t, (0, 0), (.85, -9), (H, 13, 'in'), (2.0, 0, 'reb')) * a)
        gira('head', sube=K(t, (0, 0), (.85, -10), (H, 16, 'in'), (2.0, 0, 'reb')) * a + temblor(t, .3, H, 3) + onda(t, H, 2.2, 7, 4 * a))
        gira('jaw', sube=-K(t, (H - .1, 0), (H, 9, 'in'), (1.9, 6), (2.3, 0)))
        alas(K(t, (0, 0), (.85, -8), (H, 22, 'in'), (1.35, -20, 'io'), (1.75, 14), (2.2, -7), (2.8, 0)) * a, K(t, (0, 0), (.85, 10), (H, -14, 'in'), (1.8, 0, 'reb')) * a)
        rabo(K(t, (0, 0), (.85, -15), (H + .04, 16, 'in'), (1.7, -5, 'reb'), (2.8, 0)) * a, onda(t, H, 3.2, 1.7, 14 * a))
        pelvicas(K(t, (0, 0), (.85, 14), (H, -18, 'in'), (1.9, 0, 'reb')) * a)
    elif an == 'ataque_cuchillas':                             # TAJO: el cuerpo entero hace de latigo al pasar (las alas siguen siendo hojas rigidas)
        H = .88
        gira('head', sube=K(t, (0, 0), (.5, 8), (H, -8, 'in'), (1.4, 0, 'reb')) * a)
        rabo(K(t, (0, 0), (.55, -8), (H + .04, 10, 'in'), (1.5, 0, 'reb')) * a, K(t, (0, 0), (.55, 12), (H, -14, 'in'), (1.3, 8, 'reb'), (2.0, 0)) * a)
        pelvicas(K(t, (0, 0), (.5, 10), (H, -14, 'in'), (1.6, 0, 'reb')) * a)
    p.cierra()
    p0 = np.minimum(np.min([p.debajo0(i) for i in HU if len(PIEL[i])], axis=0), 0)
    falta = np.maximum(0, p0 - p.suelo())                      # si toca suelo donde antes no, un poco mas alto
    if falta.max() > 0:
        falta = np.maximum.reduce([np.roll(np.pad(falta, 5), q)[5:-5] for q in range(-4, 5)])
        falta = np.convolve(np.pad(falta, 4, 'edge'), np.ones(9) / 9, 'valid')
        for i in HU:
            p.GP[i] = p.GP[i] + np.stack([0 * falta, falta, 0 * falta], 1)


if len(sys.argv) > 5 and sys.argv[5] == 'suelo':               # solo repasar: que ni la cola ni la barbilla se metan en el suelo (se puede repetir)
    for an in g.j['animations']:
        p = Pose(an)
        antes = min(p.debajo(NOM[h])[0].min() for h in COLA + ['jaw'] if h in NOM)
        if antes < -.03:
            for _ in range(3):
                p.no_hunde(COLA)
                p.no_hunde([h for h in ('neck', 'head', 'jaw') if h in NOM])
            p.escribe()
            print('[ataques_pro] %-18s %.3f -> %.3f' % (an['name'], antes, min(p.debajo(NOM[h])[0].min() for h in COLA + ['jaw'] if h in NOM)))
    g.guardar(sal)
    sys.exit()

GOLPES = {'attack0': 1.05, 'ataque_pisoton': 1.31, 'ataque_mazazo': 1.20, 'ataque_latido': 1.65, 'ataque_sobrecarga': 1.05}      # Lightdrog: cuando conecta cada uno (Luchador.tiempo_golpe)
for an in g.j['animations']:
    if an['name'] in ('attack0', 'ataque_pisoton', 'ataque_mazazo', 'ataque_latido', 'ataque_sobrecarga') + (('idle', 'walk', 'ataque_cuchillas') if familia == 'skylance' else ()):
        p = Pose(an)
        p.H = GOLPES.get(an['name'])
        {'isopod': iso, 'lightdrog': dog, 'skylance': sky}[familia](p, an['name'])
        antes = Pose(an)
        p.escribe()
        print('[ataques_pro] %-18s suelo %.3f (antes %.3f)' % (an['name'], p.suelo().min(), antes.suelo().min()), min((p.debajo(i)[0].min(), ND[i]['name'], round(float(p.t[p.debajo(i)[0].argmin()]), 2)) for i in HU if len(PIEL[i])))
g.guardar(sal)
print('[ataques_pro]', os.path.basename(sal), os.path.getsize(sal) // 1024, 'KB')
