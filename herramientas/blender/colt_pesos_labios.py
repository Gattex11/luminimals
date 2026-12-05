"""LABIOS del Colt: lo que esta POR ENCIMA de la linea de la boca (labio de arriba, mejillas, ojos) no
puede seguir a la mandibula. El calculo automatico de pesos le daba peso de 'jaw' hasta la altura de
los ojos y al reir (boca muy abierta) estiraba el labio de arriba. Se pasa a 'head' con transicion suave.
Uso: blender --background <colt_rig_antes_anim.blend> --python colt_pesos_labios.py
"""
import bpy
import numpy as np
ob = bpy.data.objects['LightdrogColt']; me = ob.data
J = ob.vertex_groups['jaw']; Hd = ob.vertex_groups['head']
# linea de la boca (comisura en y=-0.76), en el espacio del Colt preparado
LY = [-1.02, -0.96, -0.88, -0.80, -0.76, -0.70, -0.62]
LZ = [0.405, 0.415, 0.425, 0.415, 0.408, 0.405, 0.40]   # junto a la comisura, a la altura del labio de abajo
def ss(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0); return t * t * (3 - 2 * t)
n = 0
for v in me.vertices:
    if v.co.y > -0.60:
        continue
    try:
        wj = J.weight(v.index)
    except RuntimeError:
        continue
    zl = float(np.interp(v.co.y, LY, LZ))
    k = ss(zl + 0.002, zl + 0.022, v.co.z)           # 0 en la boca, 1 por encima
    if k <= 0.0:
        continue
    mover = wj * k
    try:
        wh = Hd.weight(v.index)
    except RuntimeError:
        wh = 0.0
    J.add([v.index], wj - mover, 'REPLACE')
    Hd.add([v.index], wh + mover, 'REPLACE')
    n += 1
bpy.ops.wm.save_mainfile()
print('[labios] vertices pasados de la mandibula a la cabeza:', n)


# --- 2a pasada: en la PUNTA del hocico el labio de arriba baja mas que la linea. Cada vertice de la
#     boca se decide por cercania: mas cerca de los dientes de ARRIBA que de los de abajo -> cabeza.
import bmesh
from mathutils.kdtree import KDTree
bm = bmesh.new(); bm.from_mesh(me)
visto = set(); islas = []
for v in bm.verts:
    if v.index in visto: continue
    pila = [v]; isla = []; visto.add(v.index)
    while pila:
        x = pila.pop(); isla.append(x.index)
        for e in x.link_edges:
            o = e.other_vert(x)
            if o.index not in visto: visto.add(o.index); pila.append(o)
    islas.append(isla)
bm.free()
islas.sort(key=len, reverse=True)
cuerpo = set(islas[0])
V = np.array([v.co[:] for v in me.vertices])
arriba, abajo = [], []
for isla in islas[1:]:
    c = V[isla].mean(0)
    if c[1] < -0.62 and 0.28 < c[2] < 0.58:              # dientes
        (arriba if c[2] >= 0.40 else abajo).extend(isla)
def arbol(idx):
    k = KDTree(len(idx))
    for i in idx: k.insert(V[i], i)
    k.balance(); return k
ka, kb = arbol(arriba), arbol(abajo)
n2 = 0
for i in cuerpo:
    p = V[i]
    if p[1] > -0.60 or not (0.28 < p[2] < 0.60):
        continue
    try:
        wj = J.weight(i)
    except RuntimeError:
        continue
    if wj <= 0.01:
        continue
    da = ka.find(p)[2]; db = kb.find(p)[2]
    k = ss(-0.004, 0.012, db - da)                     # 1 = claramente del lado de arriba
    if k <= 0:
        continue
    mover = wj * k
    try:
        wh = Hd.weight(i)
    except RuntimeError:
        wh = 0.0
    J.add([i], wj - mover, 'REPLACE'); Hd.add([i], wh + mover, 'REPLACE')
    n2 += 1
bpy.ops.wm.save_mainfile()
print('[labios] 2a pasada (por cercania a los dientes):', n2, ' dientes arriba/abajo:', len(arriba), len(abajo))


# --- 3a pasada: en la parte de delante de la boca nada se queda A MEDIAS (se estiraria al abrir).
#     Solo los vertices con peso repartido: por ENCIMA de la encia de abajo -> cabeza; por debajo -> mandibula.
enc = {}                                               # altura de la encia de abajo por tramos de y
for isla in islas[1:]:
    if not set(isla) & set(abajo):
        continue
    c = V[isla].mean(0)
    k_ = round(float(c[1]) / 0.03)
    enc[k_] = max(enc.get(k_, -1.0), float(np.percentile(V[isla, 2], 25)))
ks_ = sorted(enc)
EY = [k_ * 0.03 for k_ in ks_]; EZ = [enc[k_] for k_ in ks_]
n3 = 0
for i in cuerpo:
    p = V[i]
    if p[1] > -0.80 or not (0.28 < p[2] < 0.50):
        continue
    try:
        wj = J.weight(i)
    except RuntimeError:
        continue
    try:
        wh = Hd.weight(i)
    except RuntimeError:
        wh = 0.0
    tot = wj + wh
    if tot < 0.5 or not (0.03 < wj / tot < 0.97):
        continue
    ez = float(np.interp(p[1], EY, EZ))
    k = 1.0 - ss(ez + 0.004, ez + 0.012, p[2])         # 1 = mandibula (por debajo de la encia de abajo)
    J.add([i], tot * k, 'REPLACE'); Hd.add([i], tot * (1 - k), 'REPLACE')
    n3 += 1
bpy.ops.wm.save_mainfile()
print('[labios] 3a pasada (boca sin pesos a medias):', n3, ' encia abajo z:', [round(z, 3) for z in EZ])


# --- 4a pasada: COMISURA / MEJILLA. La boca debe abrirse desde la mejilla (bajo y detras del ojo):
#     ahi el paso cabeza -> mandibula se SUAVIZA (difusion por las aristas), asi al abrir la mejilla
#     se estira poco a poco en vez de formar un lateral plano.
E = np.array([e.vertices[:] for e in me.edges])
zona = np.array([(i in cuerpo) and (-0.84 < V[i, 1] < -0.56) and (0.30 < V[i, 2] < float(np.interp(V[i, 1], LY, LZ)) - 0.01) for i in range(len(V))])
def peso(g, i):
    try:
        return g.weight(i)
    except RuntimeError:
        return 0.0
wj = np.array([peso(J, i) for i in range(len(V))]); wh = np.array([peso(Hd, i) for i in range(len(V))])
tot = wj + wh
r = np.where(tot > 0, wj / np.maximum(tot, 1e-6), 0.0)
# cuanto se suaviza: maximo en la comisura, nada hacia delante (labios ya arreglados) ni hacia el cuello
fuerza = np.array([ss(-0.84, -0.78, V[i, 1]) * (1 - ss(-0.62, -0.56, V[i, 1])) for i in range(len(V))]) * zona
grado = np.bincount(E.ravel(), minlength=len(V)).astype(np.float32)
for _ in range(25):
    acc = np.zeros(len(V)); np.add.at(acc, E[:, 0], r[E[:, 1]]); np.add.at(acc, E[:, 1], r[E[:, 0]])
    med = np.where(grado > 0, acc / np.maximum(grado, 1), r)
    r = r + (med - r) * 0.5 * fuerza
n4 = 0
for i in np.nonzero(zona & (tot > 0.5))[0]:
    i = int(i)
    J.add([i], float(tot[i] * r[i]), 'REPLACE'); Hd.add([i], float(tot[i] * (1 - r[i])), 'REPLACE')
    n4 += 1
bpy.ops.wm.save_mainfile()
print('[labios] 4a pasada (comisura suave):', n4)


# --- 5a pasada: la boca GIRA DESDE LA MEJILLA (bajo y detras del ojo). La parte baja de la mejilla,
#     entre la comisura y ese punto, acompana a la mandibula en degradado: 0 en el punto, 1 en la comisura.
n5 = 0
for i in cuerpo:
    y_, z_ = V[i, 1], V[i, 2]
    if not (-0.84 < y_ < -0.60 and 0.30 < z_ < 0.49):
        continue
    if abs(V[i, 0]) < 0.06 and z_ > 0.44:
        continue                                        # paladar / centro de arriba: no
    zl_ = float(np.interp(y_, LY, LZ))                 # linea de la boca
    if z_ > zl_ + 0.004:
        continue                                        # por encima de la boca: se queda con la cabeza
    objetivo = ss(-0.68, -0.76, y_)                     # por debajo: entero con la mandibula (sin membranas)
    wj_ = peso(J, i); wh_ = peso(Hd, i); t_ = wj_ + wh_
    if t_ < 0.5:
        continue
    r_ = wj_ / t_
    if objetivo > r_:
        J.add([i], t_ * objetivo, 'REPLACE'); Hd.add([i], t_ * (1 - objetivo), 'REPLACE')
        n5 += 1
bpy.ops.wm.save_mainfile()
print('[labios] 5a pasada (mejilla acompana a la mandibula):', n5)


# --- 6a pasada: DETRAS DE LA BISAGRA (y > -0.665) la piel no sigue a la mandibula: al girar hacia abajo,
#     lo que queda detras del eje SUBE y forma un pico. Se apaga en degradado y pasa a la cabeza/cuello.
n6 = 0
for i in cuerpo:
    y_ = V[i, 1]
    if y_ < -0.74 or y_ > -0.45:
        continue
    wj_ = peso(J, i)
    if wj_ <= 0.001:
        continue
    k_ = ss(-0.64, -0.72, y_)                           # 1 delante de la bisagra, 0 detras
    quitar = wj_ * (1 - k_)
    if quitar <= 0.001:
        continue
    J.add([i], wj_ - quitar, 'REPLACE'); Hd.add([i], peso(Hd, i) + quitar, 'REPLACE')
    n6 += 1
bpy.ops.wm.save_mainfile()
print('[labios] 6a pasada (nada de mandibula detras de la bisagra):', n6)


# --- 7a pasada (la que manda): separar ARRIBA / ABAJO por la propia malla. Los labios solo se unen por
#     dentro de la boca, asi que recorriendo la superficie (distancia geodesica) cada punto queda mas cerca
#     de la BARBILLA (mandibula) o de lo alto del HOCICO (cabeza). Detras de la bisagra se desvanece.
import heapq
zona7 = [i for i in cuerpo if V[i, 1] < -0.55]
zs7 = set(zona7)
vec7 = {i: [] for i in zona7}
for a_, b_ in E:
    a_, b_ = int(a_), int(b_)
    if a_ in zs7 and b_ in zs7:
        d_ = float(np.linalg.norm(V[a_] - V[b_]))
        vec7[a_].append((b_, d_)); vec7[b_].append((a_, d_))
def semilla(p):
    return min(zona7, key=lambda i: float(np.sum((V[i] - np.array(p)) ** 2)))
def dijkstra(sem):
    dist = {sem: 0.0}; h_ = [(0.0, sem)]
    while h_:
        d_, i_ = heapq.heappop(h_)
        if d_ > dist.get(i_, 1e9):
            continue
        for j_, w_ in vec7[i_]:
            nd = d_ + w_
            if nd < dist.get(j_, 1e9):
                dist[j_] = nd; heapq.heappush(h_, (nd, j_))
    return dist
s_barb = semilla((0.0, -0.93, 0.31))
s_hoc = semilla((0.0, -0.93, 0.56))
d_barb = dijkstra(s_barb); d_hoc = dijkstra(s_hoc)
print('[labios] semillas barbilla', np.round(V[s_barb], 3), ' hocico', np.round(V[s_hoc], 3))
n7 = 0
for i in zona7:
    db_ = d_barb.get(i, 9.0); dh_ = d_hoc.get(i, 9.0)
    obj = ss(-0.012, 0.012, dh_ - db_) * ss(-0.62, -0.72, V[i, 1])
    wj_ = peso(J, i); wh_ = peso(Hd, i); t_ = wj_ + wh_
    if t_ < 0.3:
        continue
    J.add([i], t_ * obj, 'REPLACE'); Hd.add([i], t_ * (1 - obj), 'REPLACE')
    n7 += 1
bpy.ops.wm.save_mainfile()
print('[labios] 7a pasada (arriba/abajo por la malla):', n7)
