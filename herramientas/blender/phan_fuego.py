"""LA CRIN DE FUEGO DEL PHANTIRE (entre phan_rig.py y phan_anim.py).
  1. Laminas de llama en abanico de tres hojas (se ven desde cualquier lado): por el lomo, de la frente a la base de la cola, y por la
     cara de FUERA del rizo de la cola, hasta pasar la punta (la cola acaba en llama); por dentro del rizo, una hoja baja. Llevan los pesos de la piel donde nacen, asi que siguen todas las animaciones.
     UV: u = metros a lo largo del cuerpo, v = 0 en la piel, 1 en la punta. El dibujo de la llama lo pone el shader de scripts/rayos.gd
     (material "phantire_fuego"). Color de vertice: r = altura de la llama ahi, g = que hoja es.
  2. La piel de donde sale la llama se enciende (amarillo en la linea del lomo, naranja y rojo hacia los lados) en la textura phantire_lava.
Uso: python3 phan_fuego.py <rig.blend> <salida.blend>
"""
import bpy, sys
import numpy as np
import cv2
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ent, sal = sys.argv[1:3]
bpy.ops.wm.open_mainfile(filepath=ent)
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
ob = [o for o in bpy.data.objects if o.type == 'MESH' and 'fuego' not in o.name][0]
me = ob.data
DARK = bool(arm.get('oscuro', 0))
PUP = arm.get('forma', 'pup') == 'pup'
P = np.array([v.co for v in me.vertices])
F = [tuple(p.vertices) for p in me.polygons]
bvh = BVHTree.FromPolygons([Vector(p) for p in P], F)


def ss(a, b, x):
    k = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return k * k * (3 - 2 * k)


# ---- la linea central del cuerpo (en el plano x = 0): cabeza -> lomo -> cola
B = arm.data.bones
cola = sorted([b.name for b in B if b.name.startswith('tail')])
pts = [B['head'].tail_local, B['head'].head_local, B['neck'].head_local, B['spine'].head_local]
pts += [B['hips'].head_local] + [B[c].head_local for c in cola[1:]] + [B[cola[-1]].tail_local]
C = np.array([[p.y, p.z] for p in pts])
s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
N = 90
EXT = 12                                                       # columnas que siguen mas alla de la punta de la cola
u = np.linspace(0, s[-1], N)
c = np.stack([np.interp(u, s, C[:, i]) for i in (0, 1)], 1)
for _ in range(30):
    c[1:-1] = c[1:-1] * .5 + (c[:-2] + c[2:]) * .25
tg = np.gradient(c, axis=0)
tg /= np.linalg.norm(tg, axis=1)[:, None]
nr = np.stack([-tg[:, 1], tg[:, 0]], 1)                      # perpendicular: hacia el lomo (la cola se riza hacia delante: el lomo queda fuera)
u_cola = s[[i for i, p in enumerate(pts) if p == B[cola[1]].head_local][0]]


def piel(signo):
    """punto de la piel desde el eje hacia fuera (el mas lejano a menos de un palmo: los pinchos cuentan a medias)"""
    r = np.zeros(N)
    for i in range(N):
        d = Vector((0, *(nr[i] * signo)))
        o = Vector((0.004, *c[i]))
        t, q = 0., o
        for _ in range(6):
            h = bvh.ray_cast(q, d, .16)
            if h[0] is None:
                break
            t += h[3] + 1e-4
            q = h[0] + d * 1e-4
        r[i] = t if t else (r[i - 1] if i else .02)
    m = np.array([np.median(r[max(0, i - 4):i + 5]) for i in range(N)])
    for _ in range(12):
        m[1:-1] = m[1:-1] * .5 + (m[:-2] + m[2:]) * .25
    return m * (np.interp(np.arange(N) / (N - 1), [0, .3, .5, 1], [.55, .55, .75, .8]) if DARK else 1)      # (el Oscuro lleva cristales: la llama nace entre ellos)


k = u / s[-1]
kc = np.clip((u - u_cola) / (s[-1] - u_cola), 0, 1)           # 0 base de la cola, 1 punta
grande = .17 if PUP else .24 if DARK else .20
alto = grande * np.interp(k, [0, .05, .14, .26, .42, 1], [.0, .06, .85, 1., .72, .72] if DARK else [.12, .45, 1., .95, .62, .62]) * (1 - .55 * ss(0, .3, kc)) * (1.4 if DARK else 1)
fuera = grande * np.interp(kc, [0, .12, .35, .7, 1], [.02, .3, .85, 1.1, .95])
c = np.r_[c, c[-1] + tg[-1] * np.linspace(.012, .15 if PUP else .19, EXT)[:, None]]
tg = np.r_[tg, np.repeat(tg[-1:], EXT, 0)]
nr = np.r_[nr, np.repeat(nr[-1:], EXT, 0)]
u = np.r_[u, u[-1] + np.linspace(.012, .15 if PUP else .19, EXT)]
kc = np.r_[kc, np.ones(EXT)]
alto = np.r_[alto, alto[-1] * np.linspace(.9, .05, EXT)]
fuera = np.r_[fuera, fuera[-1] * np.linspace(.95, .08, EXT)]
bm_v, bm_f, uv, col, base = [], [], [], [], []
FIL = 7


def hoja(signo, angulo, h, atras, cual, desde=0.):
    r = np.r_[piel(signo) * (1 - .75 * ss(.72, 1, kc[:N])), np.full(EXT, -.006)]     # (en la punta, las hojas se cruzan: que no quede hueco)
    ix = [i for i in range(N + EXT) if u[i] >= desde]
    n0 = len(bm_v)
    for a, i in enumerate(ix):
        n = np.array([0, *(nr[i] * signo)])
        t = np.array([0, *tg[i]])
        p0 = np.array([0, *c[i]]) + n * r[i] * .82             # nace un poco dentro de la piel
        lado = np.array([np.sin(angulo), 0, 0]) + n * np.cos(angulo)
        p0 = p0 + np.array([np.sin(angulo) * min(r[i], .05) * .7, 0, 0])
        for j in range(FIL):
            v = j / (FIL - 1)
            al = h[i] * v
            bm_v.append(p0 + lado * al + t * atras * h[i] * v ** 1.6)
            uv.append((u[i], v))
            col.append((h[i] / .25, cual, 0, 1))
            base.append(p0)
    for a in range(len(ix) - 1):
        for j in range(FIL - 1):
            q = n0 + a * FIL + j
            bm_f.append((q, q + FIL, q + FIL + 1, q + 1))


hoja(1, 0., alto, .75, 0.)
hoja(1, .55, alto * .78, .7, .33)
hoja(1, -.55, alto * .78, .7, .66)
hoja(-1, 0., fuera, .55, .15, u_cola)
hoja(-1, .7, fuera * .8, .55, .5, u_cola)
hoja(-1, -.7, fuera * .8, .55, .85, u_cola)

fm = bpy.data.meshes.new('phantire_fuego')
fm.from_pydata([tuple(p) for p in bm_v], [], bm_f)
uvl = fm.uv_layers.new(name='UVMap')
cl = fm.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
for l in fm.loops:
    uvl.data[l.index].uv = uv[l.vertex_index]
for i, q in enumerate(col):
    cl.data[i].color = q
mat = bpy.data.materials.new('phantire_fuego')
mat.use_nodes = True
bs = [n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
bs.inputs['Base Color'].default_value = (1, .35, .05, 1)
at = mat.node_tree.nodes.new('ShaderNodeVertexColor')        # (enlazado para que el .glb se lleve el color de vertice)
at.layer_name = 'Col'
mat.node_tree.links.new(at.outputs[0], bs.inputs['Base Color'])
mat.use_backface_culling = False
fm.materials.append(mat)
fo = bpy.data.objects.new('Phantire_fuego', fm)
bpy.context.scene.collection.objects.link(fo)
fo.parent = arm
fo.modifiers.new('Armature', 'ARMATURE').object = arm
# pesos: los de la piel donde nace cada columna (la punta de la llama se mueve con su raiz)
eje = ['head', 'neck', 'spine', 'hips'] + cola
gs = {g.index: g.name for g in ob.vertex_groups}
cent = np.where(abs(P[:, 0]) < .06)[0]
W = np.zeros((len(P), len(eje)))
for i in cent:
    for g in me.vertices[i].groups:
        if gs[g.group] in eje:
            W[i, eje.index(gs[g.group])] = g.weight
bs_, inv = np.unique(np.round(np.array(base), 5), axis=0, return_inverse=True)
w = np.zeros((len(bs_), len(eje)))
for i, b in enumerate(bs_):
    d = np.linalg.norm(P[cent] - b, axis=1)
    q = np.argsort(d)[:8]
    w[i] = (W[cent[q]] / (d[q, None] + .01)).sum(0)
    w[i] /= max(w[i].sum(), 1e-9)
w = w[inv.ravel()]
for j, n in enumerate(eje):
    g = fo.vertex_groups.new(name=n)
    for i in np.where(w[:, j] > .01)[0]:
        g.add([int(i)], float(w[i, j]), 'REPLACE')

# ---- la piel encendida bajo la llama
c, tg, nr, kc = c[:N], tg[:N], nr[:N], kc[:N]
eje3 = np.stack([np.zeros(N), *c.T], 1)
nr3 = np.stack([np.zeros(N), *nr.T], 1)
val = np.full(len(P), 9.)
for signo, gordo in ((1, 1 - .6 * ss(.1, .5, kc)), (-1, ss(.05, .3, kc))):
    lomo = eje3 + nr3 * signo * piel(signo)[:, None]
    dv = np.linalg.norm((P[:, None] - lomo[None]) * np.array([1, .8, .8]), axis=2)
    ig = dv.argmin(1)
    ancho = np.interp(k, [0, .1, .25, .6, .8, 1], [.0 if DARK else .035, .055, .055, .038, .036, .034]) * (.9 if PUP else .75 if DARK else 1) * np.maximum(gordo, .05)
    fren = np.einsum('ij,ij->i', P - eje3[ig], nr3[ig]) * signo > 0
    val = np.minimum(val, np.where(fren, dv.min(1) / ancho[ig], 9.))
b = [n for n in me.materials[0].node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
ie = b.inputs['Emission Color'].links[0].from_node.image
A = ie.size[0]
UVs = np.zeros(len(me.loops) * 2)
me.uv_layers.active.data.foreach_get('uv', UVs)
UVs = UVs.reshape(-1, 2) * A
mapa = np.full((A, A), 9., np.float32)
me.calc_loop_triangles()
for t in me.loop_triangles:
    vs = val[list(t.vertices)]
    if vs.min() > 1.7:
        continue
    q = UVs[list(t.loops)]
    x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 2, 0)
    x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 3, A)
    if x1 <= x0 or y1 <= y0:
        continue
    X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
    M = np.array([[q[0, 0] - q[2, 0], q[1, 0] - q[2, 0]], [q[0, 1] - q[2, 1], q[1, 1] - q[2, 1]]])
    det = np.linalg.det(M)
    if abs(det) < 1e-6:
        continue
    l = np.einsum('ij,jhw->ihw', np.linalg.inv(M), np.stack([X - q[2, 0], Y - q[2, 1]]))
    l = np.concatenate([l, 1 - l.sum(0, keepdims=True)])
    borde = 2.5 / np.sqrt(abs(det))                            # un par de texeles de margen
    d = (l.min(0) > -borde)
    z = np.einsum('i,ihw->hw', vs, l)
    trozo = mapa[y0:y1, x0:x1]
    trozo[d] = np.minimum(trozo[d], z[d])
rng = np.random.default_rng(3)
ru = sum(cv2.resize(rng.standard_normal((n, n)).astype(np.float32), (A, A), interpolation=cv2.INTER_CUBIC) * a for n, a in ((48, .16), (110, .10), (230, .05)))
z = mapa + ru
px = np.empty(A * A * 4, np.float32)
ie.pixels.foreach_get(px)
px = px.reshape(A, A, 4)
TONOS = ((.16, .02, .42), (.42, .09, .95), (.86, .50, 1.)) if DARK else ((.50, .035, .0), (.95, .20, .015), (1., .62, .13))      # rojo, naranja, amarillo (el Oscuro, morados)
for lim, colr in zip((1.15, .80, .42), TONOS):
    a = (1 - ss(lim - .10, lim + .06, z))[..., None] * (mapa < 8)[..., None]
    px[..., :3] = px[..., :3] * (1 - a) + np.maximum(px[..., :3], np.array(colr)) * a
ie.pixels.foreach_set(px.astype(np.float32).ravel())
ie.update()
ie.pack()
bpy.ops.wm.save_as_mainfile(filepath=sal)
print('[phan_fuego] %d vertices de llama, largo %.2f m, piel encendida %.1f %%' % (len(bm_v), s[-1], 100 * (z < .8).mean()))
