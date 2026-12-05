"""VENAS DE RAYO pintadas sobre la criatura (como en el arte del Lightdrog Colt):
ramas tipo relampago que recorren la SUPERFICIE 3D (camino de vertice en vertice con ramificaciones),
simetricas, grabadas en una textura de EMISION nueva (<nombre>_emision) + un toque cian en el albedo.
El material queda con la emision conectada (el visor la hace fluir con _flujo).

Uso: blender --background <archivo.blend> --python venas_rayo.py -- [semilla]
"""
import bpy, sys, math, random
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
random.seed(int(args[0]) if args else 7)

NOMBRE = args[1] if len(args) > 1 else 'LightdrogColt'
ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name == NOMBRE)
me = ob.data
mat = ob.active_material
nt = mat.node_tree
nodo_alb = next(n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image and n.image.name.endswith('_albedo'))
alb = nodo_alb.image
W, H = alb.size
V = np.array([v.co[:] for v in me.vertices], dtype=np.float32)

# ---------------- grafo de la piel (pieza mas grande), solo lado x >= 0
edges = np.array([e.vertices[:] for e in me.edges])
vec = [[] for _ in range(len(V))]
for a, b in edges:
    vec[a].append(b); vec[b].append(a)
par = list(range(len(V)))
def raiz(i):
    while par[i] != i:
        par[i] = par[par[i]]; i = par[i]
    return i
for a, b in edges:
    ra, rb = raiz(a), raiz(b)
    if ra != rb:
        par[rb] = ra
rs = np.array([raiz(i) for i in range(len(V))])
cuerpo = np.bincount(rs).argmax()
en_cuerpo = rs == cuerpo
kd = KDTree(len(V))
for i in np.nonzero(en_cuerpo & (V[:, 0] >= 0))[0]:
    kd.insert(V[i], int(i))
kd.balance()

from mathutils.bvhtree import BVHTree
me.calc_loop_triangles()
_tri_c = [t.vertices[:] for t in me.loop_triangles if en_cuerpo[t.vertices[0]]]
bvh = BVHTree.FromPolygons([Vector(p) for p in V], _tri_c)

def camino(inicio, objetivo, largo, ramas, ruido=0.9, nivel=0):
    """vena tipo relampago: pasos cortos en 3D con quiebros, pegados a la superficie (independiente
    de la cuadricula de la malla). Devuelve la lista de puntos."""
    p = bvh.find_nearest(Vector(inicio))[0]
    obj = Vector(objetivo).normalized()
    dir_ = obj.copy()
    pts = [p.copy()]
    hecho = 0.0
    PASO = 0.012
    while hecho < largo:
        if random.random() < 0.35:                    # quiebro de relampago
            giro = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))
            dir_ = (obj * 0.75 + giro.normalized() * 0.55 * ruido).normalized()
        q = bvh.find_nearest(p + dir_ * PASO)[0]
        if q is None or (q - p).length < 1e-5:
            break
        if q.x < -0.002:                              # no cruzar al otro lado (se pone por espejo)
            q.x = -0.002
            obj = Vector((abs(obj.x), obj.y, obj.z))
        hecho += (q - p).length
        p = q
        pts.append(p.copy())
        if ramas > 0 and nivel < 2 and random.random() < 0.03:
            giro = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))
            yield_pts.extend(camino(p, (obj + giro * 1.2), largo * random.uniform(0.2, 0.4), ramas - 1, ruido, nivel + 1))
            yield_pts.append(None)                    # corte entre caminos
    return pts

yield_pts = []
# semillas (espacio del Colt preparado: x2, mira a -Y): [punto, direccion, largo, ramas]
SEMILLAS = [
    ((0.15, -0.52, 0.47), (0.0, -0.3, -1.0), 0.95, 3),    # hombro -> pata delantera -> garras
    ((0.16, -0.50, 0.48), (0.0, -0.9, 0.4), 0.60, 2),     # hombro -> cuello -> mandibula
    ((0.20, -0.36, 0.52), (0.0, 0.5, -0.8), 0.75, 3),     # costado delantero
    ((0.21, -0.16, 0.55), (0.0, 0.9, -0.4), 0.80, 3),     # costado
    ((0.18, 0.06, 0.50), (0.0, -0.2, -1.0), 0.95, 3),     # cadera -> pata trasera -> garras
    ((0.12, 0.22, 0.46), (0.0, 1.0, -0.2), 1.25, 2),      # cola hasta la punta
    ((0.10, -0.62, 0.58), (0.0, -0.9, 0.2), 0.40, 2),     # cuello -> cabeza
    ((0.14, -0.05, 0.38), (0.0, -0.6, -0.5), 0.45, 2),    # barriga -> codo
]
lineas = []
for p, d, l, r in SEMILLAS:
    lineas += camino(p, d, l, r) + [None]
lineas += yield_pts
# muestreo denso de los caminos y espejo
pts = []
for k in range(len(lineas) - 1):
    a, b = lineas[k], lineas[k + 1]
    if a is None or b is None or (a - b).length > 0.06:
        continue                                      # salto entre caminos distintos
    n = max(1, int((a - b).length / 0.004))
    for t in range(n):
        q = a.lerp(b, t / n)
        pts.append(q)
        pts.append(Vector((-q.x, q.y, q.z)))
print('[venas] puntos de vena:', len(pts))
kv = KDTree(len(pts))
for i, q in enumerate(pts):
    kv.insert(q, i)
kv.balance()

# ---------------- texel -> punto 3D (piel)
me.calc_loop_triangles()
uvl = me.uv_layers.active.data
tris = np.array([t.vertices[:] for t in me.loop_triangles], dtype=np.int64)
tuv = np.array([[uvl[l].uv[:] for l in t.loops] for t in me.loop_triangles], dtype=np.float32)
emi = np.zeros((H, W), np.float32)
nucleo = np.zeros((H, W), np.float32)
ANCHO, HALO = 0.0042, 0.020
for k in np.nonzero(en_cuerpo[tris[:, 0]])[0]:
    uv = tuv[k] * np.array([W, H], np.float32)
    x0, y0 = np.floor(uv.min(0)).astype(int) - 1
    x1, y1 = np.ceil(uv.max(0)).astype(int) + 1
    x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W - 1), min(y1, H - 1)
    if x1 < x0 or y1 < y0:
        continue
    P = V[tris[k]]
    # descarte rapido: triangulo lejos de cualquier vena
    c = P.mean(0)
    if kv.find(Vector(c))[2] > HALO + np.linalg.norm(P - c, axis=1).max():
        continue
    gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
    a, b, cc = uv
    d = (b[0] - a[0]) * (cc[1] - a[1]) - (cc[0] - a[0]) * (b[1] - a[1])
    if abs(d) < 1e-9:
        continue
    l1 = ((b[0] - gx) * (cc[1] - gy) - (cc[0] - gx) * (b[1] - gy)) / d
    l2 = ((cc[0] - gx) * (a[1] - gy) - (a[0] - gx) * (cc[1] - gy)) / d
    l3 = 1 - l1 - l2
    m = (l1 >= -0.02) & (l2 >= -0.02) & (l3 >= -0.02)
    for yy, xx, w1, w2, w3 in zip(gy[m].astype(int), gx[m].astype(int), l1[m], l2[m], l3[m]):
        q = P[0] * w1 + P[1] * w2 + P[2] * w3
        dist = kv.find(Vector(q))[2]
        if dist < HALO:
            nucleo[yy, xx] = max(nucleo[yy, xx], 1.0 - min(1.0, max(0.0, (dist - ANCHO * 0.4) / ANCHO)))
            emi[yy, xx] = max(emi[yy, xx], (1.0 - dist / HALO) ** 2)

# ---------------- textura de emision + toque en el albedo
COL = np.array([0.30, 0.92, 1.0], np.float32)
e = np.clip(nucleo * 1.0 + emi * 0.35, 0, 1)
emi_img = bpy.data.images.get(ob.name + '_emision') or bpy.data.images.new(ob.name + '_emision', W, H, alpha=False)
ep = np.ones((H, W, 4), np.float32)
ep[..., :3] = e[..., None] * COL[None, None, :]
emi_img.pixels = ep.ravel()
emi_img.pack()
px = np.array(alb.pixels[:], np.float32).reshape(H, W, 4)
tinte = np.clip(nucleo * 0.85 + emi * 0.2, 0, 1)[..., None]
px[..., :3] = px[..., :3] * (1 - tinte) + np.array([0.55, 0.95, 1.0]) * tinte
alb.pixels = px.ravel()
alb.pack()
# ---------------- material: emision conectada
bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
ne = next((n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image == emi_img), None) or nt.nodes.new('ShaderNodeTexImage')
ne.image = emi_img
ne.location = (nodo_alb.location.x, nodo_alb.location.y - 320)
nt.links.new(ne.outputs['Color'], bsdf.inputs['Emission Color'])
bsdf.inputs['Emission Strength'].default_value = 1.0
bpy.ops.wm.save_mainfile()
print('[venas] texels de vena:', int((nucleo > 0.5).sum()), ' con halo:', int((emi > 0.05).sum()))
