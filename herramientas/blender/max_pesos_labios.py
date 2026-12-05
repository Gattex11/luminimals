"""LABIOS del Max (como la 7a pasada del Colt): al abrir la boca la mandibula tiraba del labio de arriba y
de la mejilla, porque el peso automatico 'jaw' subia por encima de la linea de la boca. Se separa
ARRIBA / ABAJO por la propia malla: los labios solo se unen por dentro de la boca, asi que con la distancia
geodesica cada punto queda mas cerca de la BARBILLA (mandibula) o de lo alto del HOCICO (cabeza).
Detras de la bisagra se desvanece (la piel del cuello no sigue a la mandibula).
Uso: blender --background max_rig.blend --python max_pesos_labios.py
"""
import bpy, bmesh, heapq
import numpy as np

ob = bpy.data.objects['LightdrogMax']; me = ob.data
J = ob.vertex_groups['jaw']; Hd = ob.vertex_groups['head']
V = np.array([v.co[:] for v in me.vertices])


def ss(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0); return t * t * (3 - 2 * t)


def peso(g, i):
    try:
        return g.weight(i)
    except RuntimeError:
        return 0.0


bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
vis, islas = set(), []
for v in bm.verts:
    if v.index in vis: continue
    p, s = [v], []; vis.add(v.index)
    while p:
        x = p.pop(); s.append(x.index)
        for e in x.link_edges:
            o = e.other_vert(x)
            if o.index not in vis: vis.add(o.index); p.append(o)
    islas.append(s)
islas.sort(key=len, reverse=True)
cuerpo = set(islas[0])
zona = [i for i in cuerpo if V[i, 1] < -0.60]
zs = set(zona)
vec = {i: [] for i in zona}
for e in bm.edges:
    a_, b_ = e.verts[0].index, e.verts[1].index
    if a_ in zs and b_ in zs:
        d = float(np.linalg.norm(V[a_] - V[b_])); vec[a_].append((b_, d)); vec[b_].append((a_, d))
bm.free()


def semilla(p):
    return min(zona, key=lambda i: float(np.sum((V[i] - np.array(p)) ** 2)))


def dijkstra(s):
    dist = {s: 0.0}; h = [(0.0, s)]
    while h:
        d, i = heapq.heappop(h)
        if d > dist.get(i, 9.0): continue
        for j, w in vec[i]:
            if d + w < dist.get(j, 9.0):
                dist[j] = d + w; heapq.heappush(h, (d + w, j))
    return dist


s_barb = semilla((0.0, -0.93, 0.44))        # debajo de la barbilla
s_hoc = semilla((0.0, -0.95, 0.68))         # lo alto del hocico
print('[labios] semillas barbilla', np.round(V[s_barb], 3), ' hocico', np.round(V[s_hoc], 3))
db, dh = dijkstra(s_barb), dijkstra(s_hoc)
n = 0
for i in zona:
    obj = ss(-0.012, 0.012, dh.get(i, 9.0) - db.get(i, 9.0)) * ss(-0.68, -0.78, V[i, 1])
    wj, wh = peso(J, i), peso(Hd, i); t = wj + wh
    if t < 0.3:
        continue
    J.add([i], t * obj, 'REPLACE'); Hd.add([i], t * (1 - obj), 'REPLACE')
    n += 1
bpy.ops.wm.save_mainfile()
print('[labios] arriba/abajo por la malla:', n)
