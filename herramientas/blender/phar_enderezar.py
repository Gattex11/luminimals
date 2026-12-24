"""(PHARADRAX COLT, MAX y OSCURO) Endereza el modelo posado ANTES de espejarlo: el original esta en guardia (un puno arriba y otro
abajo, la cabeza girada 13 grados, el cuerpo 4 al reves y la cola enroscada hacia un lado).
  1. gira el cuerpo entero y lo centra
  2. gira la cabeza (con el casco, que es otra pieza) sobre el cuello
  3. DESENROSCA la cola: saca su linea central por distancia sobre la superficie desde la punta, y la extiende hacia
     atras conservando su largo y su altura (con los pinchos rigidos pegados a su tramo)
Los brazos no se tocan: al espejar (phar_simetrica.py, lado +X) los dos quedan como el de abajo.
El Max ya viene de frente: solo se centra y se le desenrosca la cola. El Oscuro (dragon) solo tiene torcida la cola.
Uso: python3 phar_enderezar.py <colt.blend> <salida.blend> [colt|max|dark]
"""
import bpy, bmesh, sys, math
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.spatial import cKDTree

ent, sal = sys.argv[1:3]
MAX = sys.argv[3:4] == ['max']
DARK = sys.argv[3:4] == ['dark']
GIRO_CUERPO, GIRO_CABEZA, X0, SUBE = (0, 0, 0, .05) if DARK else (0, 0, -.005, .15) if MAX else (4.1, -17.2, -.0405, .11)
BASE = -.10 if DARK else .045                             # y donde la cola se une a la cadera
bpy.ops.wm.open_mainfile(filepath=ent)
ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
me = ob.data
me.transform(ob.matrix_world)
ob.matrix_world.identity()
P = np.array([v.co for v in me.vertices], float)


def giro(Q, grados, c):
    a = math.radians(grados)
    M = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    return (Q - c) @ M.T + c


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---- 1. cuerpo
P = giro(P, GIRO_CUERPO, np.array([X0, -.019, 0]))
P[:, 0] -= X0
if MAX:                                                     # esta algo vencido: el eje de la cabeza y el de la cadera no coinciden
    P[:, 0] += X0
    zz = P[:, 2]
    eje = np.interp(zz, [.0, .2, .53, .70], [-.004, -.0063, -.0109, -.0045])
    cabeza = -.0022 - (P[:, 1] + .137) * .0332 + (zz - .788) * .0227
    k = ss(.66, .74, zz) * (abs(P[:, 0]) < .24)
    P[:, 0] -= eje * (1 - k) + cabeza * k
    alta = P[:, 2].argmax()                                  # la punta del casco, exactamente en el centro
    P[:, 0] -= P[alta, 0] * ss(.90, 1., P[:, 2])

# ---- piezas
E = np.array([e.vertices[:] for e in me.edges])
L = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1)
n = len(P)
G = coo_matrix((L, (E[:, 0], E[:, 1])), shape=(n, n)).tocsr()
G = G + G.T
nc, pieza = connected_components(G)
tam = np.bincount(pieza)
cuerpo = pieza == tam.argmax()

# ---- 2. cabeza
x, y, z = P.T
CUELLO = np.array([0, -.03, 0])
w = np.zeros(n)
r = np.hypot(x, y - CUELLO[1])
en_cuello = cuerpo & (r < .10)
w[en_cuello] = ss(.585, .655, z[en_cuello])
cara = cuerpo & (abs(x) < .165) & (z > .555)
w[cara] = np.maximum(w[cara], ss(-.095, -.125, y[cara]) * ss(.555, .575, z[cara]))
w[cuerpo & (abs(x) < .165) & (z > .665)] = 1
for k in range(nc):
    m = pieza == k
    if not cuerpo[m][0]:
        c = P[m].mean(0)
        w[m] = 1. if c[2] > .60 and abs(c[0]) < .17 and P[m][:, 2].max() > .64 and not (c[1] > -.02 and c[2] < .66) else 0.
        if .56 < c[2] <= .66 and c[1] < -.09 and abs(c[0]) < .12:       # dientes de abajo
            w[m] = 1.
C = giro(P, GIRO_CABEZA, CUELLO)
P = P * (1 - w[:, None]) + C * w[:, None]
print('[enderezar] cabeza: %d vertices, piezas sueltas %d' % ((w > .5).sum(), len(set(pieza[(w == 1) & ~cuerpo]))))

# ---- 3. cola: la punta es el vertice mas lejano (sobre la superficie) de la cadera
x, y, z = P.T
pel = np.where(cuerpo)[0][np.argmin(np.linalg.norm(P[cuerpo] - ([0, -.22, .21] if DARK else [0, -.10, .30]), axis=1))]
d0 = dijkstra(G, indices=pel)
zona = cuerpo & (y > (.10 if MAX or DARK else .02)) & (z < .42)
punta = np.where(zona)[0][np.argmax(np.where(np.isfinite(d0[zona]), d0[zona], -1))]
dt = dijkstra(G, indices=punta)
print('[enderezar] punta de la cola', P[punta].round(3), 'a', d0[punta].round(3))
paso = .02
lineas, ds = [P[punta]], [0.]
for a in np.arange(paso, 1.2, paso):
    m = cuerpo & (dt >= a - paso / 2) & (dt < a + paso / 2)
    if m.sum() < 4:
        continue
    q = P[m]
    c = (q.min(0) + q.max(0)) / 2
    if c[1] < BASE or np.ptp(q[:, 0]) > .30:                # llego a la cadera
        break
    lineas.append(c)
    ds.append(a)
lc = np.array(lineas)[::-1]                                # de la base a la punta
for _ in range(4):
    lc[1:-1] = (lc[:-2] + 2 * lc[1:-1] + lc[2:]) / 4
seg = np.linalg.norm(np.diff(lc, axis=0), axis=1)
s = np.r_[0, np.cumsum(seg)]
print('[enderezar] linea de la cola: %d puntos, largo %.3f' % (len(lc), s[-1]))
print(lc[::4].round(3).tolist())
fino = np.linspace(0, s[-1], 200)
lf = np.stack([np.interp(fino, s, lc[:, i]) for i in range(3)], 1)
tan = np.gradient(lf, fino, axis=0)
tan /= np.linalg.norm(tan, axis=1, keepdims=True)
# destino: misma altura (con la punta algo levantada) y recta hacia atras
zt = lf[:, 2] + SUBE * ss(.45, 1, fino / s[-1]) ** 1.3
dz = np.clip(np.gradient(zt, fino), -.93, .93)
dy = np.sqrt(1 - dz ** 2)
yt = lf[0, 1] + np.r_[0, np.cumsum((dy[1:] + dy[:-1]) / 2 * np.diff(fino))]
zt = zt[0] + np.r_[0, np.cumsum((dz[1:] + dz[:-1]) / 2 * np.diff(fino))]
lt = np.stack([np.zeros(200), yt, zt], 1)
tt = np.stack([np.zeros(200), dy, dz], 1)


def marcos(t):
    lado = np.cross(t, [0, 0, 1.])
    lado /= np.linalg.norm(lado, axis=1, keepdims=True)
    return np.stack([lado, t, np.cross(lado, t)], 2)         # columnas: lado, tangente, arriba


F0, F1 = marcos(tan), marcos(tt)
arbol = cKDTree(lf)


def param(q, geo):
    """tramo de la cola que le toca: el mas cercano, sin saltar a la otra rama del gancho (lo dice la distancia geodesica)"""
    est = s[-1] - geo
    k = np.argmin(np.linalg.norm(q[:, None] - lf[None], axis=2) + .6 * np.abs(est[:, None] - fino[None]), axis=1)
    return k


def llevar(q, k):
    loc = np.einsum('nji,nj->ni', F0[k], q - lf[k])
    return lt[k] + np.einsum('nij,nj->ni', F1[k], loc)


Q = P.copy()
m = cuerpo & (dt < s[-1] + .10) & (y > min(.0, BASE - .03))
i = np.where(m)[0]
k = param(P[i], dt[i])
peso = ss(s[-1] + .04, s[-1] - .10, dt[i])
Q[i] = P[i] * (1 - peso[:, None]) + llevar(P[i], k) * peso[:, None]
arb = cKDTree(P[i])
for j in range(nc):                                         # pinchos: rigidos con su tramo
    v = np.where(pieza == j)[0]
    if cuerpo[v[0]]:
        continue
    c = P[v].mean(0)
    if c[1] > min(.0, BASE - .03) and c[2] < (.26 if DARK else .43) and (not DARK or abs(c[0]) < .16):
        d, cerca = arb.query(P[v])
        o = cerca[np.argsort(d)[:max(4, len(v) // 3)]]
        kk = int(round(k[o].mean()))
        pp = peso[o].mean()
        nueva = llevar(P[v], np.full(len(v), kk))
        Q[v] = P[v] * (1 - pp) + nueva * pp
P = Q
fin = P[:, 1].argmax()                                      # y la punta de la cola tambien
P[:, 0] -= P[fin, 0] * ss(P[fin, 1] - .12, P[fin, 1], P[:, 1])
print('[enderezar] caja', P.min(0).round(3), P.max(0).round(3))
me.vertices.foreach_set('co', P.astype(np.float32).ravel())
me.update()
bpy.ops.wm.save_as_mainfile(filepath=sal)
