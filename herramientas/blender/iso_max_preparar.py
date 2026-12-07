"""(ISOPOD MAX) Limpia el modelo, lo coloca como el Colt y hace que sus manchas rosas brillen de verdad.

El modelo ya viene simetrico (no se toca), pero en diagonal: su plano de simetria es x = -y y la cabeza mira
a (+x, -y). Pasos:
  1. Quita las islas PLANAS (grosor < 2 % de su largo): triangulos y tiras sueltas sobre la cabeza y una
     placa negra bajo la boca que vinieron del generador. Las piezas pequenas con volumen (dientes) se quedan.
  2. Gira -45 grados en Z (cabeza hacia -Y, simetria en x = 0), lo centra en Y y lo apoya en el suelo.
  3. Mascara de las manchas magenta del albedo (tono 285-335, saturacion > 0.35, brillo > 0.4), limpia de
     motas sueltas y con el borde suavizado -> textura de emision (rosa saturado) con fuerza EMISION.
     Solo brillan las franjas del lomo: el rosa de las puntas de patas y garras (caras por debajo de
     ALTURA_LOMO de la altura total) se apaga, que ademas no es simetrico.
Uso: blender --background isopod_max_original.blend --python iso_max_preparar.py -- <dir_texturas> <salida.blend>
"""
import bpy, bmesh, sys, os, math
import numpy as np
from mathutils import Matrix

args = sys.argv[sys.argv.index('--') + 1:]
TEX, SALIDA = args[0], args[1]
EMISION = 6.0
ALTURA_LOMO = 0.3                                  # fraccion de la altura: por debajo, sin brillo
NOMBRE = 'IsoMax'

ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
scn = bpy.context.scene
if ob.name not in scn.collection.all_objects:
    scn.collection.objects.link(ob)
ob.name = NOMBRE
for img in bpy.data.images:                        # texturas fuera del temporal del generador
    p = os.path.join(TEX, img.name + '.png')
    if os.path.exists(p):
        img.filepath = p
        img.reload()
        if img.packed_file:
            img.unpack(method='REMOVE')
            img.filepath = p
            img.reload()

# ------------------------------------------------------------------ 1. islas planas ----
me = ob.data
bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
vistas, fuera = set(), []
for f0 in bm.faces:
    if f0.index in vistas:
        continue
    pila, fs = [f0], []
    vistas.add(f0.index)
    while pila:
        f = pila.pop(); fs.append(f)
        for e in f.edges:
            for g in e.link_faces:
                if g.index not in vistas:
                    vistas.add(g.index); pila.append(g)
    P = np.array([v.co[:] for v in {v for f in fs for v in f.verts}])
    sv = np.linalg.svd(P - P.mean(0), compute_uv=False) if len(P) > 2 else np.zeros(3)
    if len(sv) < 3 or sv[2] / (sv[0] + 1e-9) < 0.02:
        fuera.extend(fs)
print('[iso_max] islas planas quitadas: %d caras' % len(fuera))
bmesh.ops.delete(bm, geom=fuera, context='FACES')
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
bm.to_mesh(me); bm.free()

# ------------------------------------------------------------------ 2. colocar ----
ob.data.transform(ob.matrix_world)
ob.matrix_world = Matrix.Identity(4)
ob.data.transform(Matrix.Rotation(math.radians(-45), 4, 'Z'))
co = np.array([v.co[:] for v in me.vertices])
me.transform(Matrix.Translation((0, -(co[:, 1].max() + co[:, 1].min()) / 2, -co[:, 2].min())))
co = np.array([v.co[:] for v in me.vertices])
# comprobacion de simetria: cada vertice reflejado en x tiene pareja cerca
from mathutils.kdtree import KDTree
kd = KDTree(len(co))
for i, c in enumerate(co):
    kd.insert(c, i)
kd.balance()
d = [kd.find((-c[0], c[1], c[2]))[2] for c in co[::7]]
print('[iso_max] tamano x %.3f y %.3f z %.3f · simetria: distancia media al espejo %.4f, max %.4f'
      % (*(co.max(0) - co.min(0)), float(np.mean(d)), float(np.max(d))))

# ------------------------------------------------------------------ 3. brillo ----
mat = me.materials[0]
nt = mat.node_tree
bsdf = nt.nodes['Principled BSDF']
alb = bsdf.inputs['Base Color'].links[0].from_node.image
W, H = alb.size
px = np.array(alb.pixels[:], dtype=np.float32).reshape(H, W, 4)[..., :3]
mx, mn = px.max(-1), px.min(-1)
s = (mx - mn) / (mx + 1e-6)
d_ = mx - mn + 1e-6
r, g, b = px[..., 0], px[..., 1], px[..., 2]
hue = np.where(mx == r, ((g - b) / d_) % 6, np.where(mx == g, (b - r) / d_ + 2, (r - g) / d_ + 4)) * 60
m = ((hue > 285) & (hue < 335) & (s > 0.35) & (mx > 0.4)).astype(np.float32)


def filtro(a, f, n):
    for _ in range(n):
        p = np.pad(a, 1, mode='edge')
        a = f([p[1 + dy:H + 1 + dy, 1 + dx:W + 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)], axis=0)
    return a


m = filtro(filtro(m, np.min, 1), np.max, 2)           # fuera motas sueltas, y un poco mas de mancha
for _ in range(2):                                    # borde suave
    p = np.pad(m, 1, mode='edge')
    m = sum(p[1 + dy:H + 1 + dy, 1 + dx:W + 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9.0
# fuera el rosa de las caras bajas (puntas de patas y garras): se borran sus triangulos en el espacio UV
uvs = me.uv_layers.active.data
zmax = max(v.co.z for v in me.vertices)
apagadas = 0
for pol in me.polygons:
    if pol.center.z >= ALTURA_LOMO * zmax:
        continue
    t = np.array([uvs[i].uv[:] for i in pol.loop_indices]) % 1.0 * (W, H)
    x0, y0 = np.floor(t.min(0)).astype(int) - 2
    x1, y1 = np.ceil(t.max(0)).astype(int) + 3
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if x1 <= x0 or y1 <= y0 or m[y0:y1, x0:x1].max() == 0:
        continue
    gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
    dentro = np.zeros(gx.shape, bool)
    for k in range(1, len(t) - 1):                    # abanico de triangulos, con 3 px de margen (el borde suavizado)
        a, b, c = t[0], t[k], t[k + 1]
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-12:
            continue
        l1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / den
        l2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / den
        l3 = 1 - l1 - l2
        tol = 3.0 / max(np.ptp(t[[0, k, k + 1]], 0).max(), 1.0)
        dentro |= (l1 > -tol) & (l2 > -tol) & (l3 > -tol)
    m[y0:y1, x0:x1][dentro] = 0
    apagadas += 1
print('[iso_max] caras bajas con rosa apagado: %d' % apagadas)
rosa = np.clip(px * 1.15 + np.array([0.12, -0.05, 0.1]), 0, 1)      # el mismo rosa, mas vivo
em = np.concatenate([rosa * m[..., None], np.ones((H, W, 1), np.float32)], -1)
img = bpy.data.images.new('IsoMax_emision', W, H)
img.pixels[:] = em.ravel()
img.filepath_raw = os.path.join(TEX, 'IsoMax_emision.png')
img.file_format = 'PNG'
img.save()
tn = nt.nodes.new('ShaderNodeTexImage')
tn.image = img
tn.location = (bsdf.location.x - 400, bsdf.location.y - 600)
nt.links.new(tn.outputs['Color'], bsdf.inputs['Emission Color'])
bsdf.inputs['Emission Strength'].default_value = EMISION
print('[iso_max] manchas que brillan: %.2f %% de la textura' % (100 * float((m > 0.5).mean())))

bpy.ops.wm.save_as_mainfile(filepath=SALIDA)
print('[iso_max] ->', SALIDA)
