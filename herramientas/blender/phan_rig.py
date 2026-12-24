"""(PHANTIRE) Rig de cuatro patas con los huesos del Lightdrog (cog, hips, spine, neck, head, jaw, arm/forearm/hand,
thigh/shin/foot, tail1..5), dientes de color hueso y grietas de lava que BRILLAN (textura de emision).
Pesos: calor de Blender para el cuerpo; cabeza rigida; la mandibula se separa por distancia SOBRE LA SUPERFICIE a cada
labio (los colmillos de arriba y de abajo estan encajados y fundidos con la cara); pinchos enteros con su hueso.
El Pup, el Colt y el Max llevan los mismos huesos, recolocados: comparten animaciones (phan_anim.py).
Uso: python3 phan_rig.py <simetrica.blend> <salida.blend> [pup|colt|max|dark]
"""
import bpy, bmesh, sys
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components

ent, sal = sys.argv[1:3]
COLT = sys.argv[3:4] == ['colt']
DARK = sys.argv[3:4] == ['dark']                             # el Oscuro es un Max con pinchos: sus medidas y su lava rosa
MAX = sys.argv[3:4] == ['max'] or DARK
bpy.ops.wm.open_mainfile(filepath=ent)
ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
me = ob.data

COLA = [(.19, .205), (.28, .205), (.36, .222), (.42, .275), (.445, .36), (.375, .515)]
HUESOS = [  # nombre, cabeza, punta, padre, deforma
    ('root', (0, 0, 0), (0, .08, 0), None, False),
    ('cog', (0, .0, .21), (0, .0, .27), 'root', False),
    ('hips', (0, .13, .21), (0, .03, .215), 'cog', True),
    ('spine', (0, .03, .215), (0, -.12, .25), 'hips', True),
    ('neck', (0, -.12, .25), (0, -.20, .30), 'spine', True),
    ('head', (0, -.20, .30), (0, -.47, .27), 'neck', True),
    ('jaw', (0, -.275, .262), (0, -.455, .205), 'head', True),
    ('arm.L', (.105, -.135, .235), (.150, -.078, .140), 'spine', True),
    ('forearm.L', (.150, -.078, .140), (.160, -.175, .050), 'arm.L', True),
    ('hand.L', (.160, -.175, .050), (.185, -.270, .012), 'forearm.L', True),
    ('thigh.L', (.085, .11, .215), (.135, .045, .115), 'hips', True),
    ('shin.L', (.135, .045, .115), (.120, .195, .060), 'thigh.L', True),
    ('foot.L', (.120, .195, .060), (.160, .095, .012), 'shin.L', True),
]
COMISURA = (-.3315, .264)                                    # (y, z)
ARRIBA, ABAJO, DIENTES = 9, 40, None                         # grados bajo la comisura: labio de arriba, el de abajo, y entre los dientes sueltos
CUELLO = lambda z: -.225 + .24 * (z - .18)                   # el pliegue entre el cuello y la cabeza
VERDE = (.34, .52)                                           # cuanto verde (sobre rojo) tiene la lava
if COLT:
    COLA = [(.235, .29), (.38, .31), (.475, .37), (.48, .48), (.38, .575), (.215, .50)]
    HUESOS = [
        ('root', (0, 0, 0), (0, .08, 0), None, False),
        ('cog', (0, .04, .29), (0, .04, .35), 'root', False),
        ('hips', (0, .22, .30), (0, .08, .32), 'cog', True),
        ('spine', (0, .08, .32), (0, -.13, .36), 'hips', True),
        ('neck', (0, -.13, .36), (0, -.29, .355), 'spine', True),
        ('head', (0, -.29, .355), (0, -.47, .29), 'neck', True),
        ('jaw', (0, -.335, .288), (0, -.435, .17), 'head', True),
        ('arm.L', (.145, -.134, .323), (.190, -.065, .190), 'spine', True),
        ('forearm.L', (.190, -.065, .190), (.225, -.205, .058), 'arm.L', True),
        ('hand.L', (.225, -.205, .058), (.240, -.305, .015), 'forearm.L', True),
        ('thigh.L', (.100, .20, .300), (.150, .195, .145), 'hips', True),
        ('shin.L', (.150, .195, .145), (.175, .345, .100), 'thigh.L', True),
        ('foot.L', (.175, .345, .100), (.200, .270, .015), 'shin.L', True),
    ]
    COMISURA = (-.3717, .285)
    ARRIBA, ABAJO, DIENTES = 30, 66, 52
    CUELLO = lambda z: -.305 + .10 * (z - .30)
    VERDE = (.17, .31)
if MAX:
    COLA = [(.235, .325), (.37, .345), (.45, .43), (.465, .53), (.38, .62), (.18, .622)]
    HUESOS = [
        ('root', (0, 0, 0), (0, .08, 0), None, False),
        ('cog', (0, -.02, .30), (0, -.02, .36), 'root', False),
        ('hips', (0, .16, .32), (0, .02, .335), 'cog', True),
        ('spine', (0, .02, .335), (0, -.19, .345), 'hips', True),
        ('neck', (0, -.19, .345), (0, -.315, .33), 'spine', True),
        ('head', (0, -.315, .33), (0, -.49, .22), 'neck', True),
        ('jaw', (0, -.35, .265), (0, -.455, .15), 'head', True),
        ('arm.L', (.130, -.205, .305), (.225, -.165, .215), 'spine', True),
        ('forearm.L', (.225, -.165, .215), (.280, -.290, .070), 'arm.L', True),
        ('hand.L', (.280, -.290, .070), (.280, -.395, .025), 'forearm.L', True),
        ('thigh.L', (.100, .14, .320), (.165, .125, .155), 'hips', True),
        ('shin.L', (.165, .125, .155), (.190, .305, .135), 'thigh.L', True),
        ('foot.L', (.190, .305, .135), (.210, .220, .015), 'shin.L', True),
    ]
    COMISURA = (-.390, .2625)
    ARRIBA, ABAJO, DIENTES = 26, 72, None
    CUELLO = lambda z: -.305 + .27 * (z - .30)
    VERDE = (.17, .31)
if DARK:
    COLA = [(.235, .32), (.36, .385), (.402, .49), (.365, .59), (.265, .655), (.12, .665)]
    HUESOS = [
        ('root', (0, 0, 0), (0, .08, 0), None, False),
        ('cog', (0, -.02, .30), (0, -.02, .36), 'root', False),
        ('hips', (0, .15, .325), (0, .01, .34), 'cog', True),
        ('spine', (0, .01, .34), (0, -.22, .345), 'hips', True),
        ('neck', (0, -.22, .345), (0, -.36, .335), 'spine', True),
        ('head', (0, -.36, .335), (0, -.495, .235), 'neck', True),
        ('jaw', (0, -.375, .275), (0, -.455, .16), 'head', True),
        ('arm.L', (.145, -.265, .310), (.235, -.225, .200), 'spine', True),
        ('forearm.L', (.235, -.225, .200), (.250, -.325, .080), 'arm.L', True),
        ('hand.L', (.250, -.325, .080), (.255, -.435, .025), 'forearm.L', True),
        ('thigh.L', (.110, .09, .315), (.150, .085, .165), 'hips', True),
        ('shin.L', (.150, .085, .165), (.160, .265, .120), 'thigh.L', True),
        ('foot.L', (.160, .265, .120), (.205, .155, .015), 'shin.L', True),
    ]
    COMISURA = (-.410, .2725)
    ARRIBA, ABAJO, DIENTES = 28, 72, None
    CUELLO = lambda z: -.350 + .27 * (z - .30)
for i in range(5):
    HUESOS.append(('tail%d' % (i + 1), (0,) + COLA[i], (0,) + COLA[i + 1], 'hips' if i == 0 else 'tail%d' % i, True))
for h in [h for h in HUESOS if h[0].endswith('.L')]:
    m = lambda p: (-p[0], p[1], p[2])
    HUESOS.append((h[0][:-1] + 'R', m(h[1]), m(h[2]), h[3][:-1] + 'R' if h[3].endswith('.L') else h[3], True))

arm = bpy.data.objects.new('Phantire_rig', bpy.data.armatures.new('Phantire_rig'))
bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
for n, a, b, padre, defo in HUESOS:
    e = arm.data.edit_bones.new(n)
    e.head, e.tail, e.use_deform = a, b, defo
    if padre:
        e.parent = arm.data.edit_bones[padre]
bpy.ops.object.mode_set(mode='OBJECT')
nombres = [h[0] for h in HUESOS if h[4]]
ix = {n: i for i, n in enumerate(nombres)}

P = np.array([v.co for v in me.vertices], float)
N = len(P)
E = np.array([e.vertices[:] for e in me.edges])
G = coo_matrix((np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1) + 1e-6, (E[:, 0], E[:, 1])), shape=(N, N)).tocsr()
G = G + G.T
_, pz = connected_components(G)
orden = np.argsort(-np.bincount(pz))
piezas = [np.where(pz == j)[0] for j in orden]
cuerpo = piezas[0]
vecinos = [G.indices[G.indptr[i]:G.indptr[i + 1]] for i in range(N)]

# ---- calor solo en el cuerpo
tmp = ob.copy()
tmp.data = me.copy()
bpy.context.scene.collection.objects.link(tmp)
bm = bmesh.new()
bm.from_mesh(tmp.data)
capa = bm.verts.layers.int.new('orig')
bm.verts.ensure_lookup_table()
for v in bm.verts:
    v[capa] = v.index
dentro = set(cuerpo.tolist())
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in dentro], context='VERTS')
bm.to_mesh(tmp.data)
bm.free()
bpy.ops.object.select_all(action='DESELECT')
tmp.select_set(True)
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
W = np.zeros((N, len(nombres)))
grupo = {g.index: g.name for g in tmp.vertex_groups}
orig = [d.value for d in tmp.data.attributes['orig'].data]
for v in tmp.data.vertices:
    for g in v.groups:
        if grupo[g.group] in ix:
            W[orig[v.index], ix[grupo[g.group]]] = g.weight
bpy.data.objects.remove(tmp, do_unlink=True)
vacios = [i for i in cuerpo if W[i].sum() < .01]
print('[phan_rig] %d piezas, cuerpo %d, sin calor %d' % (len(piezas), len(cuerpo), len(vacios)))
for _ in range(200):
    falta = [i for i in vacios if W[i].sum() < .01]
    if not falta:
        break
    for i in falta:
        s = W[vecinos[i]].sum(0)
        if s.sum() > .01:
            W[i] = s / s.sum()


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---- cabeza rigida desde el pliegue del cuello
x, y, z = P.T
linea = CUELLO(z)
cab = ss(linea + .035, linea - .05, y) * (z > .12)
W[:, ix['head']] += W[:, ix['jaw']]
W[:, ix['jaw']] = 0
for i in cuerpo:
    if cab[i] > 0:
        W[i] *= (1 - cab[i]) / max(W[i].sum(), 1e-9)
        W[i, ix['head']] += cab[i]
    if z[i] < .12:
        W[i, [ix['head'], ix['neck']]] = 0
# ---- mandibula
CY, CZ = COMISURA
r = np.hypot(y - CY, z - CZ)
ang = np.degrees(np.arctan2(CZ - z, -(y - CY)))
delante = np.zeros(N, bool)
delante[cuerpo] = True
delante &= (y < CY - .004) & (z > .12)
ar = np.where(delante & (ang < ARRIBA))[0]
ab = np.where(delante & (ang > ABAJO) & (ang < 130))[0]
sub = G.copy()
lejos = np.where(~delante)[0]                                # el camino no puede dar la vuelta por la comisura
masc = np.ones(N)
masc[lejos] = 0
sub = sub.multiply(masc[:, None]).multiply(masc[None, :]).tocsr()
sub.eliminate_zeros()
d1 = dijkstra(sub, indices=ar, min_only=True)
d2 = dijkstra(sub, indices=ab, min_only=True)
mand = np.where(delante, (d2 < d1).astype(float), 0) * ss(0, .025, r)
atras = (y >= CY - .004) & (y < CY + .09) & (z > .12)
mand = np.where(atras, ss(CY + .086, CY - .004, y) * ss(CZ + .004, CZ - .026, z), mand)
print('[phan_rig] mandibula %d vertices' % (mand > .5).sum())
for i in cuerpo:
    t = W[i, ix['head']] * mand[i]
    W[i, ix['head']] -= t
    W[i, ix['jaw']] += t
# ---- pinchos, enteros
kd = KDTree(len(cuerpo))
for i in cuerpo:
    kd.insert(P[i], int(i))
kd.balance()
for k in piezas[1:]:
    c = P[k].mean(0)
    W[k] = 0
    if COLT:                                                # lengua y dientes sueltos
        if len(k) > 100:
            W[k, ix['jaw']] = ss(-.352, -.385, P[k][:, 1])
            W[k, ix['head']] = 1 - W[k, ix['jaw']]
        else:
            W[k, ix['jaw' if np.degrees(np.arctan2(CZ - c[2], CY - c[1])) > DIENTES else 'head']] = 1
        continue
    if MAX:                                                 # la lengua
        W[k, ix['jaw']] = ss(-.362, -.392, P[k][:, 1])
        W[k, ix['head']] = 1 - W[k, ix['jaw']]
        continue
    if c[1] < -.22:
        W[k, ix['head']] = 1
        continue
    cerca = sorted((kd.find(P[i])[2], kd.find(P[i])[1]) for i in k)[:max(4, len(k) // 3)]
    s = sum(W[j] for _, j in cerca)
    s[[ix[n] for n in nombres if n[-2:] in ('.L', '.R')]] = 0
    W[k] = s / s.sum()
# ---- suavizado (menos la cabeza), simetria y 4 huesos como mucho
fijo = (W[:, ix['head']] + W[:, ix['jaw']]) > .98
for _ in range(4):
    M = W.copy()
    for i in cuerpo:
        if not fijo[i]:
            M[i] = .5 * W[i] + .5 * W[vecinos[i]].mean(0)
    W = M
W[W < .02] = 0
espejo = [ix[n[:-1] + ('R' if n.endswith('.L') else 'L')] if n[-2:] in ('.L', '.R') else ix[n] for n in nombres]
kd = KDTree(N)
for i, p in enumerate(P):
    kd.insert(p, i)
kd.balance()
par = [kd.find(Vector((-p[0], p[1], p[2])))[1] for p in P]
W = (W + W[par][:, espejo]) / 2
np.put_along_axis(W, np.argsort(W, 1)[:, :-4], 0, 1)
W /= W.sum(1, keepdims=True)
for g in list(ob.vertex_groups):
    ob.vertex_groups.remove(g)
for j, n in enumerate(nombres):
    g = ob.vertex_groups.new(name=n)
    for i in np.nonzero(W[:, j])[0]:
        g.add([int(i)], float(W[i, j]), 'REPLACE')
ob.parent = arm
ob.modifiers.new('rig', 'ARMATURE').object = arm

# ================================================================ color: dientes y lava
import cv2
b = [n for n in me.materials[0].node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
im = b.inputs['Base Color'].links[0].from_node.image
A = im.size[0]
px = np.empty(A * A * 4, np.float32)
im.pixels.foreach_get(px)
px = px.reshape(A, A, 4)
uv = np.array([l.uv for l in me.uv_layers.active.data])
boca = np.zeros((A, A), np.uint8)
for p in me.polygons:
    c = np.array(p.center)
    if CY - .14 < c[1] < CY + .02 and .19 < c[2] < .275 and r[p.vertices[0]] < .16:
        cv2.fillPoly(boca, [(uv[list(p.loop_indices)] * A).astype(np.int32)], 1)
c = px[..., :3]
mx, mn = c.max(2), c.min(2)
sat = (mx - mn) / np.maximum(mx, 1e-3)
marron = ss(.22, .38, mx) * ss(.10, .22, sat) * (1 - ss(.68, .80, sat)) * (c[..., 1] > c[..., 2] * .98) * (c[..., 0] < .82) * (not COLT and not MAX)
marron = cv2.GaussianBlur((marron * boca).astype(np.float32), (0, 0), 2.5)
luz = np.clip(mx * 1.35 + .22, 0, .97)[..., None] * np.array([1, .93, .80])
c[:] = c * (1 - marron[..., None]) + luz * marron[..., None]
print('[phan_rig] dientes: %d texeles' % (marron > .5).sum())
im.pixels.foreach_set(px.ravel())
im.update()
im.pack()
# las grietas: naranja o amarillo saturado (la piel es roja: casi sin verde)
R_, G_, B_ = c[..., 0], c[..., 1], c[..., 2]
lava = ss(*VERDE, G_ / np.maximum(R_, 1e-3)) * ss(*((.72, .90) if COLT or MAX else (.55, .75)), R_) * (1 - ss(.45, .62, B_ / np.maximum(G_, 1e-3))) * (1 - marron)
if DARK:                                                    # vetas rosas: claras y con algo de verde (la piel es magenta oscuro; las puntas crema, no)
    lava = ss(.60, .82, R_) * ss(.20, .34, G_ / np.maximum(R_, 1e-3)) * (1 - ss(.50, .60, G_ / np.maximum(R_, 1e-3)))
lava[boca > 0] = 0
lava = cv2.GaussianBlur(lava.astype(np.float32), (0, 0), 1.5)
halo = cv2.GaussianBlur(lava, (0, 0), 16)
em = lava[..., None] * np.stack([R_, G_ * (1.15 if COLT or MAX else .85), B_ * .35], 2) + halo[..., None] * np.array([.55, .10, .01]) * (1 - lava[..., None])
if DARK:
    em = lava[..., None] * np.stack([R_, G_ * .55, B_ * 1.35], 2) + halo[..., None] * np.array([.30, .03, .50]) * (1 - lava[..., None])
em = cv2.resize(em.astype(np.float32), (2048, 2048), interpolation=cv2.INTER_AREA)
print('[phan_rig] lava: %.1f %% de la piel' % (lava > .5).mean().__mul__(100))
ie = bpy.data.images.new('phantire_lava', 2048, 2048)
sa = np.ones((2048, 2048, 4), np.float32)
sa[..., :3] = np.clip(em, 0, 1)
ie.pixels.foreach_set(sa.ravel())
ie.update()
ie.pack()
mat = me.materials[0]
nt = mat.node_tree
t = nt.nodes.new('ShaderNodeTexImage')
t.image = ie
b = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'][0]
nt.links.new(t.outputs[0], b.inputs['Emission Color'])
b.inputs['Emission Strength'].default_value = 1.0
arm['oscuro'] = int(DARK)
arm['forma'] = 'max' if MAX else 'colt' if COLT else 'pup'
bpy.ops.wm.save_as_mainfile(filepath=sal)
