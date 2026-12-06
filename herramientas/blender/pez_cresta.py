"""(SKYLANCE COLT) CRESTA DORSAL NUEVA. La de Tripo era un peine de laminas sueltas (4 piezas clavadas en la linea
media): cuchillas separadas, dobladas, rotas, con huecos entre medias. Se quita y se hace una aleta de verdad:
  - una MEMBRANA continua de doble cara (gruesa en la base, fina en el borde), sobre la linea media de la espalda
  - con la SILUETA de la original (alta delante, baja y larga detras), RADIOS inclinados hacia atras y el borde
    festoneado entre radio y radio
  - textura propia con la paleta de las alas (azul de la espalda -> lavanda -> rosa -> morado en el borde) y los
    radios marcados
  - cada columna de la aleta toma los pesos del punto de la espalda donde nace (se mueve con el cuerpo)
La espalda debajo de la cresta vieja esta cerrada: quitarla no deja agujero.
Va DESPUES de pez_cabeza_limpia.py.
Uso: blender --background colt_pez_cabeza.blend --python pez_cresta.py -- <salida.blend>
"""
import bpy, bmesh, sys, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

OUT = sys.argv[sys.argv.index('--') + 1]
Y0, Y1 = -0.45, 0.12          # donde empieza y acaba la cresta
# silueta de la cresta vieja: z del borde por y (medida en el modelo)
SIL = np.array([(-0.45, 1.118), (-0.43, 1.146), (-0.40, 1.205), (-0.37, 1.257), (-0.34, 1.285), (-0.31, 1.301),
                (-0.28, 1.278), (-0.25, 1.238), (-0.22, 1.198), (-0.19, 1.172), (-0.16, 1.160), (-0.13, 1.150),
                (-0.10, 1.143), (-0.07, 1.138), (-0.04, 1.130), (-0.01, 1.120), (0.02, 1.104), (0.05, 1.084),
                (0.08, 1.058), (0.11, 1.030), (0.12, 1.012)])
RADIOS = 17                   # radios (espinas) de la aleta
FESTON = 0.2                  # cuanto baja el borde entre dos radios (fraccion de la altura)
FESTON_MAX = 0.012            # ...pero nunca mas de esto (si no, con el barrido la membrana se dobla sobre si misma)
BARRIDO = 0.45                # inclinacion de los radios hacia atras (y que avanza por unidad de altura)
GROSOR = 0.009                # grosor en la base (en el borde es 0)
NU, NV = 17 * 8 + 1, 12       # rejilla (columnas a lo largo, filas a lo alto)
TW, TH = 1024, 256            # textura

ob = bpy.data.objects['Pez']; me = ob.data

# ------------------------------------------------------------- 1. fuera la cresta vieja ----
bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
seen = set(); isl = []
for v in bm.verts:
    if v.index in seen:
        continue
    st = [v]; I = []
    while st:
        x = st.pop()
        if x.index in seen:
            continue
        seen.add(x.index); I.append(x); st.extend(e.other_vert(x) for e in x.link_edges)
    isl.append(I)
isl.sort(key=len, reverse=True)
viejas = []
for I in isl[1:]:
    P = np.array([v.co[:] for v in I]); c = P.mean(0); p = np.ptp(P, 0)
    if abs(c[0]) < 0.01 and Y0 - 0.05 < c[1] < Y1 + 0.05 and c[2] > 1.0 and p[0] < 0.06:
        viejas += I
print('[cresta] piezas viejas quitadas: %d vertices' % len(viejas))
bmesh.ops.delete(bm, geom=viejas, context='VERTS')
bm.to_mesh(me); bm.free()

# ------------------------------------------------------------- 2. la espalda (base) ----
V = np.array([v.co[:] for v in me.vertices])
bvh = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(p.vertices) for p in me.polygons])
def espalda(y):
    h = bvh.ray_cast(Vector((0, y, 1.8)), Vector((0, 0, -1)), 1.5)
    return h[0].z, h[2]

# colores: la espalda (textura de la piel) y la paleta de las alas
img0 = bpy.data.images['Pez_albedo']; W0, H0 = img0.size
PX = np.array(img0.pixels[:], dtype=np.float32).reshape(H0, W0, 4)
uv0 = me.uv_layers.active
me.calc_loop_triangles()
def color_cara(fi):
    p = me.polygons[fi]
    cs = []
    for li in p.loop_indices:
        u, v = uv0.data[li].uv
        cs.append(PX[min(int(v * H0), H0 - 1), min(int(u * W0), W0 - 1), :3])
    return np.mean(cs, 0)
azul = np.mean([color_cara(espalda(y)[1]) for y in np.linspace(Y0, Y1, 12)], 0)
PALETA = [(0.0, azul), (0.3, np.array([0.40, 0.43, 0.74])), (0.62, np.array([0.71, 0.29, 0.61])),
          (1.0, np.array([0.46, 0.29, 0.66]))]
print('[cresta] azul de la espalda', np.round(azul, 3))

# pesos: los del vertice de la espalda mas cercano a la base de cada columna
kd = KDTree(len(V))
for i, p in enumerate(V):
    kd.insert(p, i)
kd.balance()
NG = len(ob.vertex_groups)
def pesos(p):
    w = np.zeros(NG); tot = 0.0
    for _, j, d in kd.find_n(p, 4):
        ww = 1.0 / max(d, 1e-4); tot += ww
        for g in me.vertices[j].groups:
            w[g.group] += g.weight * ww
    return w / tot

# ------------------------------------------------------------- 3. la aleta ----
def alto(y):
    return max(np.interp(y, SIL[:, 0], SIL[:, 1]) - espalda(y)[0], 0.004)

def sm(t):
    return t * t * (3 - 2 * t)

us = np.linspace(0, 1, NU); ts = np.linspace(0, 1, NV)
base = [Y0 + u * (Y1 - Y0) for u in us]
zesp = [espalda(y)[0] for y in base]
alt = np.array([alto(y) for y in base])
# alisado de la silueta (sin escalones de la medida)
for _ in range(6):
    alt[1:-1] = (alt[:-2] + 2 * alt[1:-1] + alt[2:]) / 4
fest = np.array([math.sin(math.pi * ((u * RADIOS) % 1.0)) ** 2 for u in us])   # 0 en cada radio, 1 entre dos
fin_ = np.minimum(us / 0.04, 1) * np.minimum((1 - us) / 0.04, 1)               # se cierra en los extremos

nb = bmesh.new()
uvl = nb.loops.layers.uv.new(uv0.name)
dl = nb.verts.layers.deform.verify()
cols_w = [pesos((0, y, z)) for y, z in zip(base, zesp)]
def punto(i, k, lado):
    t = ts[k]
    htop = alt[i] - min(FESTON * alt[i], FESTON_MAX) * fest[i]
    y = base[i] + BARRIDO * t * htop
    z = zesp[i] - 0.006 + t * (htop + 0.006)
    radio = 1 - min(fest[i] * 4, 1)                         # el radio abulta un poco
    g = (GROSOR * (1 - t) ** 1.3 + 0.0015 * radio * (1 - t)) * fin_[i] * 0.5
    return (lado * g, y, z)
vs = {}
for lado in (1, -1):
    for i in range(NU):
        for k in range(NV):
            borde = (k == NV - 1) or i == 0 or i == NU - 1
            key = (i, k, 0 if borde else lado)
            if key in vs:
                continue
            v = nb.verts.new(punto(i, k, lado if not borde else 0))
            w = cols_w[i]
            for g in np.nonzero(w > 0.004)[0]:
                v[dl][int(g)] = float(w[g])
            vs[key] = v
caras = []
for lado in (1, -1):
    def V_(i, k):
        borde = (k == NV - 1) or i == 0 or i == NU - 1
        return vs[(i, k, 0 if borde else lado)]
    for i in range(NU - 1):
        for k in range(NV - 1):
            q = [V_(i, k), V_(i + 1, k), V_(i + 1, k + 1), V_(i, k + 1)]
            if lado < 0:
                q = q[::-1]
            if len(set(q)) < 3:
                continue
            if len(set(q)) == 3:
                q = list(dict.fromkeys(q))
            f = nb.faces.new(q); f.smooth = True
            caras.append((f, i, k, lado))
# UV: u a lo largo, t a lo alto (las dos caras igual)
idx = {v: key for key, v in vs.items()}
for f, i, k, lado in caras:
    for l in f.loops:
        ii, kk, _ = idx[l.vert]
        l[uvl].uv = (0.01 + 0.98 * us[ii], 0.01 + 0.98 * ts[kk])
# normales hacia fuera (+x en la cara +x)
for f, i, k, lado in caras:
    f.normal_update()
    if f.normal.x * lado < 0:
        f.normal_flip()

# ------------------------------------------------------------- 4. textura ----
tx = np.zeros((TH, TW, 3), np.float32)
tt = (np.arange(TH) + 0.5) / TH; uu = (np.arange(TW) + 0.5) / TW
grad = np.stack([np.interp(tt, [p[0] for p in PALETA], [p[1][c] for p in PALETA]) for c in range(3)], 1)
tx[:] = grad[:, None, :]
# radios: lineas mas oscuras que se afinan hacia el borde, con un brillo al lado
fr = (uu * RADIOS) % 1.0
d = np.minimum(fr, 1 - fr) / RADIOS                         # distancia (en u) al radio mas cercano
ancho = 0.0022 * (1.2 - 0.6 * tt)[:, None]
linea = np.exp(-(d[None, :] / ancho) ** 2)
brillo = np.exp(-((d[None, :] - 2.2 * ancho) / ancho) ** 2) * 0.12
tx = tx * (1 - 0.35 * linea[..., None]) + brillo[..., None]
# borde un poco mas claro
tx = tx + (np.clip((tt - 0.9) / 0.1, 0, 1) ** 2 * 0.08)[:, None, None]
tx = np.clip(tx, 0, 1)
img = bpy.data.images.new('cresta_piel', TW, TH, alpha=False)
px = np.ones((TH, TW, 4), np.float32); px[..., :3] = tx
img.pixels[:] = px.ravel(); img.pack()
mat = bpy.data.materials['pez_piel'].copy(); mat.name = 'cresta'
next(n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE').image = img

# ------------------------------------------------------------- 5. unir al pez ----
nm = bpy.data.meshes.new('cresta'); nb.to_mesh(nm); nb.free()
nm.materials.append(mat)
no = bpy.data.objects.new('Cresta', nm); bpy.context.scene.collection.objects.link(no)
for g in ob.vertex_groups:
    no.vertex_groups.new(name=g.name)
for o in bpy.context.view_layer.objects:
    o.select_set(False)
no.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active = ob
bpy.ops.object.join()
print('[cresta] aleta nueva: %d x %d, %d radios' % (NU, NV, RADIOS))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
