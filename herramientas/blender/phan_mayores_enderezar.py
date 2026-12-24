"""(PHANTIRE COLT, MAX y OSCURO) Lleva la cola al plano central antes de espejar: el modelo la trae enroscada hacia su izquierda.
La linea central sale por distancia sobre la superficie desde la punta. Se reconstruye en x = 0 con el mismo largo y la
misma subida: hacia atras, arriba y con la punta de vuelta hacia delante (de escorpion). Las secciones giran con ella.
El Max y el Oscuro ademas vienen de lado (mirando a -X), con la cabeza girada 15 y 22 grados y el cuerpo algo curvado: primero se endereza.
Uso: python3 phan_mayores_enderezar.py <original.blend> <salida.blend> [colt|max|dark]
"""
import bpy, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

ent, sal = sys.argv[1:3]
DARK = sys.argv[3:4] == ['dark']
MAX = sys.argv[3:4] == ['max'] or DARK
X0, BASE = 0 if MAX else .0017, .235                                       # eje del cuerpo; y donde la cola sale de la cadera
bpy.ops.wm.open_mainfile(filepath=ent)
ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
me = ob.data
me.transform(ob.matrix_world)
ob.matrix_world.identity()
P = np.array([v.co for v in me.vertices], float)
P[:, 0] -= X0
if MAX:
    P = np.stack([-P[:, 1], P[:, 0], P[:, 2]], 1)           # que mire a -Y
E = np.array([e.vertices[:] for e in me.edges])
n = len(P)
G = coo_matrix((np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1) + 1e-6, (E[:, 0], E[:, 1])), shape=(n, n)).tocsr()
G = G + G.T


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


if MAX:                                                     # ejes medidos por reflexion, tramo a tramo (cabeza, pecho, torso, cadera)
    x, y, z = P.T
    C0 = np.array([-.0177, -.29, 0] if DARK else [-.0533, -.30, 0])      # la nuca, en el eje de la cabeza
    a = np.radians(22.2 if DARK else 15.1)
    YS = [-.29, -.243, -.046, .148, .24] if DARK else [-.30, -.249, -.051, .142, .24]
    M = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    Q = P.copy()
    Q[:, 0] -= -(z - .254) * np.tan(np.radians(0 if DARK else 2.9))         # y la ladea 3 grados
    Q = (Q - C0) @ M.T + [0, C0[1], 0]
    eje = np.interp(y, YS, [-.0177, -.0129, .0011, -.015, -.012] if DARK else [-.056, -.0555, -.0366, -.036, -.034])
    lad = np.interp(y, YS, [0.] * 5 if DARK else [5., 5., 3., -2., 0])
    B = P.copy()
    B[:, 0] -= eje - (z - .34) * np.tan(np.radians(lad))
    cab = ss(-.25, -.33, y) * (z > .12) * (abs(x + .0177 - (y + .29) * .40) < .13) if DARK else ss(-.265, -.335, y) * (z > .125) * (abs(x + .07) < .115)
    P = B * (1 - cab[:, None]) + Q * cab[:, None]
pel = np.argmin(np.linalg.norm(P - ([0, .13, .40] if MAX else [0, .15, .30]), axis=1))
d0 = dijkstra(G, indices=pel)
zona = np.isfinite(d0) & (P[:, 1] > .15) & (P[:, 2] > (.55 if MAX else .33))
punta = np.where(zona)[0][np.argmax(d0[zona])]
if DARK:                                                    # (lo mas lejano es un pincho: la punta es la que mira hacia delante)
    m = np.where((P[:, 2] > .6) & (P[:, 1] > .02) & (P[:, 1] < .3))[0]
    punta = m[P[m, 1].argmin()]
dt = dijkstra(G, indices=punta)
C = [P[punta]]
for a in np.arange(.02, 1.2, .02):
    m = np.abs(dt - a) < .011
    if m.sum() < 4:
        continue
    q = P[m]
    c = (q.min(0) + q.max(0)) / 2
    if a > .35 and (c[1] < BASE or np.ptp(q[:, 0]) > .26):
        break
    C.append(c)
lc = np.array(C)[::-1]
for _ in range(6):
    lc[1:-1] = (lc[:-2] + 2 * lc[1:-1] + lc[2:]) / 4
seg = np.linalg.norm(np.diff(lc, axis=0), axis=1)
s = np.r_[0, np.cumsum(seg)]
print('[phan_mayores] punta', P[punta].round(3), 'largo %.3f' % s[-1])
print(lc[::4].round(3).tolist())
K = 300
f = np.linspace(0, s[-1], K)
lf = np.stack([np.interp(f, s, lc[:, i]) for i in range(3)], 1)
for _ in range(60):
    lf[1:-1] = (lf[:-2] + 2 * lf[1:-1] + lf[2:]) / 4
tg = np.gradient(lf, f, axis=0)
tg /= np.linalg.norm(tg, axis=1, keepdims=True)
# destino: la pendiente en z, y el avance en y (positivo hasta que sube en vertical, y luego de vuelta)
v = tg[:, 2]
cima = int(v.argmax())
v = np.where(v > 0, v / v[cima], v)
hy = np.sqrt(np.clip(1 - v ** 2, 0, 1)) * np.where(np.arange(K) < cima, 1, -1)
for _ in range(120):
    hy[1:-1] = (hy[:-2] + 2 * hy[1:-1] + hy[2:]) / 4
t1 = np.stack([np.zeros(K), hy, v], 1)
t1 /= np.linalg.norm(t1, axis=1, keepdims=True)
l1 = np.zeros((K, 3))
l1[0] = [0, lf[0, 1], lf[0, 2]]
l1[1:] = l1[0] + np.cumsum((t1[1:] + t1[:-1]) / 2 * np.diff(f)[:, None], 0)
# marcos: el lado va transportado sin torcerse en el original, y en el destino siempre es x
lado = np.zeros((K, 3))
u = np.array([1., 0, 0])
for i in range(K):
    u = u - tg[i] * (u @ tg[i])
    u /= np.linalg.norm(u)
    lado[i] = u
F0 = np.stack([lado, tg, np.cross(lado, tg)], 2)
x1 = np.tile([1., 0, 0], (K, 1))
F1 = np.stack([x1, t1, np.cross(x1, t1)], 2)
cola = np.where(dt < s[-1] + .10)[0]
est = s[-1] - dt[cola]
k = np.argmin(np.linalg.norm(P[cola][:, None] - lf[None], axis=2) + .5 * np.abs(est[:, None] - f[None]), axis=1)
loc = np.einsum('nji,nj->ni', F0[k], P[cola] - lf[k])
peso = ss(s[-1] + .05, s[-1] - .09, dt[cola])[:, None]
nueva = l1[k] + np.einsum('nij,nj->ni', F1[k], loc)
P[cola] = P[cola] * (1 - peso) + nueva * peso
P[:, 0] -= P[punta, 0] * ss(.12, 0, dt)
print('[phan_mayores] linea nueva', l1[::40].round(3).tolist())
me.vertices.foreach_set('co', P.astype(np.float32).ravel())
me.update()
bpy.ops.wm.save_as_mainfile(filepath=sal)
