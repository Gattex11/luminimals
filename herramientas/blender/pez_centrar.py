"""Centra la LINEA MEDIA del pez (cabeza, cuerpo y cola) en x = 0 antes de espejarlo.
Por rodajas a lo largo de Y se mide el centro de las rodajas SIN alas (pico, cabeza, cola) y se
suaviza (mediana); cada vertice se desplaza en x lo que marca la curva.
(El cuerpo puede no estar en x=0 tras preparar: si las alas son desiguales descentran la caja.)
Uso: blender --background pez_preparado.blend --python pez_centrar.py -- <salida.blend>
"""
import bpy, sys
import numpy as np

OUT = sys.argv[sys.argv.index('--') + 1]
ob = bpy.data.objects['Pez']; me = ob.data
V = np.array([v.co[:] for v in me.vertices])
ys, cs, ws = [], [], []
for y in np.arange(V[:, 1].min() + 0.03, V[:, 1].max() - 0.03, 0.04):
    s = V[np.abs(V[:, 1] - y) < 0.02]
    # solo rodajas SIN alas (estrechas): ahi el centro de la rodaja es el del cuerpo. Con alas no se
    # mide (pueden ser desiguales y descentrar), y la curva ya cubre ese tramo.
    if len(s) < 8 or np.ptp(s[:, 0]) > 0.5:
        continue
    ys.append(y); cs.append((s[:, 0].min() + s[:, 0].max()) / 2); ws.append(len(s))
ys, cs = np.array(ys), np.array(cs)
cs = np.array([np.median(cs[max(0, i - 2):i + 3]) for i in range(len(cs))])   # sin picos
curva = np.interp(V[:, 1], ys, cs)          # sigue las medidas; recta por el tramo de las alas
for v, d in zip(me.vertices, curva):
    v.co.x -= float(d)
# --- 2. ALETAS VERTICALES FINAS (caudal, dorsal, anal) al eje: son laminas algo curvadas y, donde se
#     pasan al lado que se borra, el espejo las cortaria. Por celdas en el plano (y, z): una celda ESTRECHA
#     en x y cerca del eje es lamina de aleta -> se centra. Alas y aletas pares dan celdas anchas: no se tocan.
V = np.array([v.co[:] for v in me.vertices])
C = 0.03
iy = np.floor(V[:, 1] / C).astype(int); iz = np.floor(V[:, 2] / C).astype(int)
celdas = {}
for i, k in enumerate(zip(iy, iz)):
    celdas.setdefault(k, []).append(i)
desv = {}
for k, ids in celdas.items():
    x = V[ids, 0]
    c = (x.min() + x.max()) / 2
    if np.ptp(x) < 0.06 and abs(c) < 0.1:
        desv[k] = c
n_f = 0
for i, k in enumerate(zip(iy, iz)):
    if k not in desv:
        continue
    vec = [desv[(k[0] + a_, k[1] + b_)] for a_ in (-1, 0, 1) for b_ in (-1, 0, 1) if (k[0] + a_, k[1] + b_) in desv]
    me.vertices[i].co.x -= float(np.mean(vec))
    n_f += 1
print('[pez] aletas finas llevadas al eje: %d vertices' % n_f)
# --- 3. LAMINAS pegadas al cuerpo (cresta dorsal baja): las celdas tambien cogen el lomo y no salen
#     estrechas. Vertice de lamina = normal lateral y la OTRA cara de la lamina muy cerca (misma y, z y
#     normal opuesta a menos de 4 cm en x). Se lleva al eje el punto medio entre las dos caras.
from mathutils.kdtree import KDTree
me.update()
V = np.array([v.co[:] for v in me.vertices])
N = np.array([v.normal[:] for v in me.vertices])
kd = KDTree(len(V))
for i, p_ in enumerate(V):
    kd.insert((0.0, p_[1], p_[2]), i)
kd.balance()
# los dientes tambien son finos pero no se tocan (malla_simetrica los trata enteros)
import bmesh
_bm = bmesh.new(); _bm.from_mesh(me); _bm.verts.ensure_lookup_table()
_vis = np.zeros(len(V), bool); _islas = []
for _v in _bm.verts:
    if _vis[_v.index]:
        continue
    _pila, _isla = [_v], []
    _vis[_v.index] = True
    while _pila:
        _x = _pila.pop(); _isla.append(_x.index)
        for _e in _x.link_edges:
            _o = _e.other_vert(_x)
            if not _vis[_o.index]:
                _vis[_o.index] = True; _pila.append(_o)
    _islas.append(_isla)
_bm.free()
# fuera solo las piezas de la BOCA (dientes: centro en el primer 18% del largo, como en malla_simetrica)
_y0, _y1 = V[:, 1].min(), V[:, 1].max()
cuerpo = np.zeros(len(V), bool)
_mayor = max(_islas, key=len)
for _isla in _islas:
    if _isla is _mayor or V[_isla, 1].mean() > _y0 + 0.18 * (_y1 - _y0):
        cuerpo[_isla] = True
mov = np.zeros(len(V)); tiene = np.zeros(len(V), bool)
for i in np.nonzero((np.abs(V[:, 0]) < 0.1) & (np.abs(N[:, 0]) > 0.6) & cuerpo)[0]:
    mejor = None
    for _, j, _d in kd.find_range((0.0, V[i, 1], V[i, 2]), 0.015):
        if cuerpo[j] and N[j, 0] * N[i, 0] < -0.3 and abs(V[j, 0] - V[i, 0]) < 0.04:
            if mejor is None or abs(V[j, 0] - V[i, 0]) < abs(V[mejor, 0] - V[i, 0]):
                mejor = j
    if mejor is not None:
        mov[i] = (V[i, 0] + V[mejor, 0]) / 2
        tiene[i] = True
# suavizar por vecinos de la malla (sin escalones) y aplicar
vec = [[] for _ in range(len(V))]
for e in me.edges:
    a_, b_ = e.vertices
    vec[a_].append(b_); vec[b_].append(a_)
for _ in range(3):
    m2 = mov.copy()
    for i in np.nonzero(tiene)[0]:
        vs = [j for j in vec[i] if tiene[j]] + [i]
        m2[i] = float(np.mean(mov[vs]))
    mov = m2
for i in np.nonzero(tiene)[0]:
    me.vertices[i].co.x -= float(mov[i])
print('[pez] laminas llevadas al eje: %d vertices' % int(tiene.sum()))
# --- 4. ALETAS SUELTAS en la linea media (pieza aparte, fina en x: la dorsal pequena junto a la cola). Si
#     esta algo inclinada, el corte por x=0 la parte en trozos al espejar. Se ajusta su plano x = a + b*y + c*z
#     y se resta (queda plana, con su grosor), y se pasa ENTERA al lado x<0 que conserva malla_simetrica: si
#     cruzara x=0 (esta algo retorcida) el corte la mordisquearia; asi sale entera y el espejo pone su gemela.
V = np.array([v.co[:] for v in me.vertices])
n_a = 0
for _isla in _islas:
    if _isla is _mayor or not cuerpo[_isla[0]] or len(_isla) < 20:
        continue
    P = V[_isla]
    if np.ptp(P[:, 0]) > 0.06 or abs(P[:, 0].mean()) > 0.05:
        continue
    A = np.c_[np.ones(len(P)), P[:, 1], P[:, 2]]
    k = np.linalg.lstsq(A, P[:, 0], rcond=None)[0]
    r = P[:, 0] - A @ k
    r = r - r.min()                      # 0..ancho; si esta curvada el ancho es mucho mas que su grosor real:
    r = r * (min(r.max(), 0.004) / max(r.max(), 1e-6))   # se aplana a 4 mm como mucho (si no, salen dos aletas)
    for i, x in zip(_isla, -0.0005 - r):
        me.vertices[i].co.x = float(x)
    n_a += 1
print('[pez] aletas sueltas puestas en x=0: %d' % n_a)
me.update()
print('[pez] linea media: desvio max %.3f (cabeza %.3f, cola %.3f)' % (float(np.abs(cs).max()), cs[0], cs[-1]))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
