"""(PHANTIRE) Centra la cola antes de espejar: el modelo la trae ladeada (el rizo hacia arriba se conserva).
La linea central sale por distancia sobre la superficie desde la punta; a cada tramo se le resta su desvio en x.
Uso: python3 phan_enderezar.py <original.blend> <salida.blend>
"""
import bpy, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.spatial import cKDTree

ent, sal = sys.argv[1:3]
bpy.ops.wm.open_mainfile(filepath=ent)
ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
me = ob.data
me.transform(ob.matrix_world)
ob.matrix_world.identity()
P = np.array([v.co for v in me.vertices], float)
E = np.array([e.vertices[:] for e in me.edges])
L = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1)
n = len(P)
G = coo_matrix((L, (E[:, 0], E[:, 1])), shape=(n, n)).tocsr()
G = G + G.T
_, pz = connected_components(G)
cuerpo = pz == np.bincount(pz).argmax()
zona = np.where(cuerpo & (P[:, 1] > .3))[0]
punta = zona[P[zona, 2].argmax()]
dt = dijkstra(G, indices=punta)
S, C = [], []
for a in np.arange(0, .9, .02):
    m = cuerpo & (dt >= a - .012) & (dt < a + .012)
    if m.sum() < 3:
        continue
    q = P[m]
    c = (q.min(0) + q.max(0)) / 2
    if c[1] < .13 or np.ptp(q[:, 0]) > .24:
        break
    S.append(a)
    C.append(c)
C = np.array(C)
C[0] = P[punta]
print('[phan_enderezar] punta', P[punta].round(3), 'tramos', len(S))
print(C[::3].round(3).tolist())
x = C[:, 0].copy()
for _ in range(3):
    x[1:-1] = (x[:-2] + 2 * x[1:-1] + x[2:]) / 4
S = np.r_[S, S[-1] + .10]
x = np.r_[x, 0]
d = np.interp(dt, S, x, right=0)
d[P[:, 1] < .05] = 0
arb = cKDTree(P[cuerpo])
dc = d[cuerpo]
for j in set(pz[~cuerpo]):                                   # los pinchos, enteros con su tramo
    v = np.where(pz == j)[0]
    dd, k = arb.query(P[v])
    d[v] = dc[k[np.argsort(dd)[:max(3, len(v) // 3)]]].mean()
P[:, 0] -= d
# la punta: el gancho del modelo iba de lado y al espejar quedaria roma. Se afila y se riza hacia delante
alto = np.where(cuerpo & (P[:, 1] > .36) & (P[:, 2] > .34))[0]
k = np.clip((P[alto, 2] - .36) / (.482 - .36), 0, 1)
eje = np.interp(P[alto, 2], [.34, .41, .482], [.455, .445, .425])
P[alto, 0] *= 1 - .93 * k ** 1.3
P[alto, 1] = eje + (P[alto, 1] - eje) * (1 - .85 * k ** 1.3) - .055 * k ** 2
P[alto, 2] += .035 * k ** 2
me.vertices.foreach_set('co', P.astype(np.float32).ravel())
me.update()
bpy.ops.wm.save_as_mainfile(filepath=sal)
