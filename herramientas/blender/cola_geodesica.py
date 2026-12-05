"""Endereza una COLA ENROSCADA (p. ej. la del Max, que sube y acaba en una bola) antes de la simetria:
recorre la cola por la superficie desde su raiz (distancia geodesica), la divide en tramos y lleva el
centro de cada tramo a x = 0. Las piezas sueltas (pinchos, bola) se mueven con el tramo mas cercano.
Uso: blender --background <archivo.blend> --python cola_geodesica.py -- <y_raiz> <salida.blend>
"""
import bpy, sys, heapq
import numpy as np
from mathutils.kdtree import KDTree

a = sys.argv[sys.argv.index('--') + 1:]
Y_RAIZ = float(a[0]); OUT = a[1]
ob = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
me = ob.data
V = np.array([v.co[:] for v in me.vertices])
E = np.array([e.vertices[:] for e in me.edges])
vec = [[] for _ in range(len(V))]
for x, y in E:
    d = float(np.linalg.norm(V[x] - V[y])); vec[x].append((y, d)); vec[y].append((x, d))
# piezas
par = list(range(len(V)))
def raiz(i):
    while par[i] != i:
        par[i] = par[par[i]]; i = par[i]
    return i
for x, y in E:
    rx, ry = raiz(x), raiz(y)
    if rx != ry: par[ry] = rx
pieza = np.array([raiz(i) for i in range(len(V))])
cuerpo = np.bincount(pieza).argmax()
cola = (pieza == cuerpo) & (V[:, 1] > Y_RAIZ - 0.03)
# geodesica desde la raiz de la cola
dist = np.full(len(V), np.inf)
h = []
for i in np.nonzero(cola & (np.abs(V[:, 1] - Y_RAIZ) < 0.012))[0]:
    dist[i] = 0.0; heapq.heappush(h, (0.0, int(i)))
while h:
    d, i = heapq.heappop(h)
    if d > dist[i]: continue
    for j, w in vec[i]:
        if cola[j] and d + w < dist[j]:
            dist[j] = d + w; heapq.heappush(h, (d + w, j))
ok = cola & np.isfinite(dist)
print('[cola] vertices de cola:', int(ok.sum()), ' largo geodesico: %.3f' % dist[ok].max())
# centro de cada tramo
PASO = 0.02
nb = int(dist[ok].max() / PASO) + 1
cent = np.zeros(nb); tiene = np.zeros(nb, bool)
idx = np.nonzero(ok)[0]
b_ = (dist[idx] / PASO).astype(int)
for k in range(nb):
    s = idx[b_ == k]
    if len(s) >= 6:
        cent[k] = (V[s, 0].min() + V[s, 0].max()) / 2; tiene[k] = True
ks = np.arange(nb)
cent = np.interp(ks, ks[tiene], cent[tiene])
cent = np.convolve(np.pad(cent, 2, mode='edge'), np.ones(5) / 5, 'valid')
print('[cola] desvio por tramos:', np.round(cent[::4], 3).tolist())
off = np.zeros(len(V))
ramp = np.clip(dist[idx] / 0.06, 0, 1)                       # 0 en la raiz, 1 a partir de 6 cm
off[idx] = np.interp(dist[idx] / PASO, ks, cent) * ramp
# piezas sueltas: el desplazamiento del punto de cola mas cercano a su centro
kd = KDTree(len(idx))
for n_, i in enumerate(idx): kd.insert(V[i], int(i))
kd.balance()
for p in np.unique(pieza):
    if p == cuerpo: continue
    m = pieza == p
    c = V[m].mean(0)
    if c[1] < Y_RAIZ: continue
    _, j, dd = kd.find(c)
    if dd < 0.12:
        off[m] = off[j]
for v in me.vertices:
    v.co.x -= float(off[v.index])
me.update()
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('[cola] guardado', OUT)
