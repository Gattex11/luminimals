"""(SKYLANCE COLT) SEGUNDA DORSAL NUEVA (la pequena en hoz, junto a la cola). La de Tripo es una pieza suelta con
el borde de atras deshilachado (laminillas dobladas, picos). Se quita y se hace una aleta de verdad, como la cresta:
  - MEMBRANA continua de doble cara (gruesa en la base, fina en el borde) sobre la linea media de la espalda
  - forma de HOZ: borde de delante casi horizontal hasta la punta (atras) y borde de atras concavo que baja
    de la punta al cuerpo; los RADIOS salen de la base en abanico hacia el borde de atras
  - el borde de atras festoneado entre radio y radio; el de delante liso
  - textura propia con la paleta de la cresta (azul de la espalda -> lavanda -> rosa -> morado)
  - cada radio toma los pesos del punto de la espalda donde nace
La espalda bajo la aleta vieja esta cerrada: quitarla no deja agujero.
Va DESPUES de pez_cresta.py.
Uso: blender --background colt_pez_cresta.blend --python pez_dorsal2.py -- <salida.blend>
"""
import bpy, bmesh, sys, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

OUT = sys.argv[sys.argv.index('--') + 1]
Y0, Y1 = 0.205, 0.455         # base de la aleta en la espalda (de delante a atras)
PUNTA = (0.505, 0.902)        # (y, z) de la punta (la de la aleta vieja: y 0.468, z 0.89)
COMBA_DEL = 0.018             # el borde de delante se arquea un poco hacia arriba
COMBA_ATR = 0.075             # el borde de atras se curva hacia dentro (concavo)
RADIOS = 9
FESTON_MAX = 0.007            # cuanto entra el borde de atras entre dos radios
GROSOR = 0.008                # grosor en la base (en el borde es 0)
NU, NV = RADIOS * 6 + 1, 14   # columnas (de radio de delante a radio de atras) x filas (de la base al borde)
TW, TH = 512, 256

ob = bpy.data.objects['Pez']; me = ob.data

# ------------------------------------------------------------- 1. fuera la aleta vieja ----
bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
seen = set(); vieja = []
for v in bm.verts:
    if v.index in seen:
        continue
    st = [v]; I = []
    while st:
        x = st.pop()
        if x.index in seen:
            continue
        seen.add(x.index); I.append(x); st.extend(e.other_vert(x) for e in x.link_edges)
    P = np.array([q.co[:] for q in I]); c = P.mean(0)
    if len(I) < 3000 and abs(c[0]) < 0.01 and 0.3 < c[1] < 0.5 and c[2] > 0.7 and np.ptp(P[:, 0]) < 0.06:
        vieja += I
print('[dorsal2] aleta vieja quitada: %d vertices' % len(vieja))
bmesh.ops.delete(bm, geom=vieja, context='VERTS')
bm.to_mesh(me); bm.free()

# ------------------------------------------------------------- 2. la espalda (base) ----
V = np.array([v.co[:] for v in me.vertices])
bvh = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(p.vertices) for p in me.polygons])
def espalda(y):
    h = bvh.ray_cast(Vector((0, y, 1.8)), Vector((0, 0, -1)), 1.5)
    return h[0].z, h[2]

img0 = bpy.data.images['Pez_albedo']; W0, H0 = img0.size
PX = np.array(img0.pixels[:], dtype=np.float32).reshape(H0, W0, 4)
uv0 = me.uv_layers.active
def color_cara(fi):
    p = me.polygons[fi]
    cs = []
    for li in p.loop_indices:
        u, v = uv0.data[li].uv
        cs.append(PX[min(int(v * H0), H0 - 1), min(int(u * W0), W0 - 1), :3])
    return np.mean(cs, 0)
azul = np.mean([color_cara(espalda(y)[1]) for y in np.linspace(Y0, Y1, 8)], 0)
PALETA = [(0.0, azul), (0.22, np.array([0.40, 0.43, 0.74])), (0.5, np.array([0.71, 0.29, 0.61])),
          (1.0, np.array([0.46, 0.29, 0.66]))]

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
us = np.linspace(0, 1, NU); ts = np.linspace(0, 1, NV)
# base: la espalda, un poco hundida (asi la membrana nace dentro del cuerpo, sin rendija)
B = []
for u in us:
    y = Y0 + u * (Y1 - Y0)
    B.append(np.array([y, espalda(y)[0] - 0.008]))
B = np.array(B)
pt = np.array(PUNTA)
# borde: de la punta (u=0) baja hasta casi la base de atras (u=1), curvado hacia dentro (hacia delante)
fin_atr = B[-1] + np.array([0.03, 0.05])        # piquito de abajo, como el de la vieja
cuerda = fin_atr - pt
normal = np.array([-cuerda[1], cuerda[0]]); normal /= np.linalg.norm(normal)
if normal[0] > 0:
    normal = -normal                                     # hacia delante (-y): concavo
fest = np.array([math.sin(math.pi * ((u * RADIOS) % 1.0)) ** 2 for u in us])   # 0 en cada radio, 1 entre dos
O = []
for u, f in zip(us, fest):
    o = pt + u * cuerda + normal * COMBA_ATR * math.sin(math.pi * u)
    O.append(o)
O = np.array(O)
for i in range(1, NU - 1):                               # festones: el borde entra un poco hacia la base
    d = B[i] - O[i]; L = np.linalg.norm(d)
    O[i] = O[i] + d / L * min(0.12 * L, FESTON_MAX) * fest[i]

def sm(t):
    return t * t * (3 - 2 * t)

def punto(i, k, lado):
    u, t = us[i], ts[k]
    p = B[i] + t * (O[i] - B[i])
    # el borde de delante (y los radios de delante) se arquean un poco hacia arriba
    p = p + np.array([0.0, COMBA_DEL * math.sin(math.pi * t) * (1 - u) ** 2])
    radio = 1 - min(fest[i] * 4, 1)
    cierre = min(u / 0.05, 1) * min((1 - u) / 0.05, 1)
    g = (GROSOR * (1 - t) ** 1.3 + 0.0012 * radio * (1 - t)) * cierre * 0.5
    return (lado * g, float(p[0]), float(p[1]))

nb = bmesh.new()
uvl = nb.loops.layers.uv.new(uv0.name)
dl = nb.verts.layers.deform.verify()
cols_w = [pesos((0, B[i][0], B[i][1] + 0.008)) for i in range(NU)]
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
idx = {v: key for key, v in vs.items()}
for f, i, k, lado in caras:
    for l in f.loops:
        ii, kk, _ = idx[l.vert]
        l[uvl].uv = (0.01 + 0.98 * us[ii], 0.01 + 0.98 * ts[kk])
for f, i, k, lado in caras:
    f.normal_update()
    if f.normal.x * lado < 0:
        f.normal_flip()

# ------------------------------------------------------------- 4. textura ----
tt = (np.arange(TH) + 0.5) / TH; uu = (np.arange(TW) + 0.5) / TW
grad = np.stack([np.interp(tt, [p[0] for p in PALETA], [p[1][c] for p in PALETA]) for c in range(3)], 1)
tx = np.repeat(grad[:, None, :], TW, 1)
fr = (uu * RADIOS) % 1.0
d = np.minimum(fr, 1 - fr) / RADIOS
ancho = 0.0028 * (1.2 - 0.6 * tt)[:, None]
linea = np.exp(-(d[None, :] / ancho) ** 2)
brillo = np.exp(-((d[None, :] - 2.2 * ancho) / ancho) ** 2) * 0.12
tx = tx * (1 - 0.25 * linea[..., None]) + brillo[..., None]
tx = tx + (np.clip((tt - 0.9) / 0.1, 0, 1) ** 2 * 0.08)[:, None, None]
tx = np.clip(tx, 0, 1)
img = bpy.data.images.new('dorsal2_piel', TW, TH, alpha=False)
px = np.ones((TH, TW, 4), np.float32); px[..., :3] = tx
img.pixels[:] = px.ravel(); img.pack()
mat = bpy.data.materials['pez_piel'].copy(); mat.name = 'dorsal2'
next(n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE').image = img

# ------------------------------------------------------------- 5. unir al pez ----
nm = bpy.data.meshes.new('dorsal2'); nb.to_mesh(nm); nb.free()
nm.materials.append(mat)
no = bpy.data.objects.new('Dorsal2', nm); bpy.context.scene.collection.objects.link(no)
for g in ob.vertex_groups:
    no.vertex_groups.new(name=g.name)
for o in bpy.context.view_layer.objects:
    o.select_set(False)
no.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active = ob
bpy.ops.object.join()
print('[dorsal2] aleta nueva: %d x %d, %d radios' % (NU, NV, RADIOS))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
