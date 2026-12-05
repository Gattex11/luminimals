"""CUERNOS del Colt 100 % cabeza: desde la PUNTA de cada cuerno se recorre la superficie (distancia
geodesica); todo lo que queda a menos de un largo de cuerno (y por encima del craneo) va entero a 'head',
con una transicion corta en la base. Quita pesos de cuello/columna/hombros que hacian que se estiraran
al echar la cabeza atras.
Uso: blender --background <colt_rig_antes_anim.blend> --python colt_cuernos_geo.py
"""
import bpy, heapq
import numpy as np
ob = bpy.data.objects['LightdrogColt']; me = ob.data
V = np.array([v.co[:] for v in me.vertices])
E = np.array([e.vertices[:] for e in me.edges])
vec = [[] for _ in range(len(V))]
for a, b in E:
    d = float(np.linalg.norm(V[a] - V[b])); vec[a].append((b, d)); vec[b].append((a, d))
def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
LARGO, BASE = 0.34, 0.08                 # largo del cuerno por la superficie y su transicion
H = ob.vertex_groups['head']
n = 0
for lado in (1, -1):
    cand = np.nonzero((V[:, 0] * lado > 0.03) & (V[:, 1] > -0.85) & (V[:, 1] < -0.3))[0]
    punta = int(cand[np.argmax(V[cand, 2])])
    dist = {punta: 0.0}; h = [(0.0, punta)]
    while h:
        d, i = heapq.heappop(h)
        if d > dist.get(i, 9) or d > LARGO + BASE:
            continue
        for j, w in vec[i]:
            nd = d + w
            if nd < dist.get(j, 9):
                dist[j] = nd; heapq.heappush(h, (nd, j))
    print('[cuernos] punta', np.round(V[punta], 3), 'vertices alcanzados', len(dist))
    for i, d in dist.items():
        i = int(i)
        if V[i, 2] < 0.56:
            continue                       # nada por debajo del craneo
        k = float(1 - ss(LARGO, LARGO + BASE, d))
        if k <= 0:
            continue
        v = me.vertices[i]
        tot = 0.0
        for g in v.groups:
            if ob.vertex_groups[g.group].name != 'head':
                tot += g.weight * k
                g.weight *= (1 - k)
        try:
            hw = H.weight(i)
        except RuntimeError:
            hw = 0.0
        H.add([i], hw + tot, 'REPLACE')
        n += 1
bpy.ops.wm.save_mainfile()
print('[cuernos] vertices de cuerno pasados a la cabeza:', n)
