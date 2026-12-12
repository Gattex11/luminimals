"""(SKYLANCE OSCURO) Textura: CARA SIMETRICA y CADENA sin manchas naranjas.

1. CARA: el lado bueno es el +X (el izquierdo del pez). Cada texel de la cabeza del lado -X toma el color de su
   punto espejo (-x, y, z) del lado +X: un rayo desde fuera a lo largo de la normal espejada busca el punto VISIBLE
   de la piel buena (la malla es casi simetrica, ~8 mm). Se copian color, rugosidad y metal (el mapa de normales
   no: esta en el espacio de cada isla de UV). Transicion suave en la linea media y detras de la cabeza.
   La cadena NO se espeja (es distinta a cada lado) ni sirve de fuente.
2. CADENA: eslabones sueltos de color indigo alrededor del cuello. Los texels naranjas que se les colaron al
   pintar (r > b) se rellenan desde los texels indigo de alrededor del mismo eslabon (difusion).
Va DESPUES de pez_preparar.py.
Uso: blender --background skydark_prep.blend --python skydark_textura.py -- <salida.blend>
"""
import bpy, bmesh, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = sys.argv[sys.argv.index('--') + 1]
Y_CARA = (-0.40, -0.48)          # la cara: entera por delante de -0.48, nada por detras de -0.40
X_MEDIA = 0.012                  # transicion en la linea media

ob = bpy.data.objects['Pez']; me = ob.data
mat = ob.active_material
imgs = {}
for n in mat.node_tree.nodes:
    if n.type == 'TEX_IMAGE' and n.image:
        dest = [l.to_socket.name for o in n.outputs for l in o.links]
        imgs['color' if 'Base Color' in dest else 'rough' if 'Roughness' in dest else 'metal' if 'Metallic' in dest
             else 'normal'] = n.image
W, H = imgs['color'].size
px = {k: np.array(im.pixels[:], dtype=np.float32).reshape(H, W, 4) for k, im in imgs.items() if k != 'normal'}

bm = bmesh.new(); bm.from_mesh(me)
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
uvl = bm.loops.layers.uv.active
col = px['color']


def muestra(img, u, v):
    """bilineal; u, v en [0, 1] (v hacia arriba, como Blender)"""
    x = np.clip(u * W - 0.5, 0, W - 1.001); y = np.clip(v * H - 0.5, 0, H - 1.001)
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = (x - x0)[..., None]; fy = (y - y0)[..., None]
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy)
            + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)


# ---------------------------------------------------------------- islas: la cadena ----
seen, islas = set(), []
for v in bm.verts:
    if v.index in seen:
        continue
    st, I = [v], []
    while st:
        q = st.pop()
        if q.index in seen:
            continue
        seen.add(q.index); I.append(q); st.extend(e.other_vert(q) for e in q.link_edges)
    islas.append(I)
cadena = set()
for I in islas:
    c = np.mean([q.co[:] for q in I], 0)
    if len(I) > 260 or not (-0.78 < c[1] < -0.44 and c[2] > 0.38):
        continue
    caras = {f for q in I for f in q.link_faces}
    uvs = np.array([np.mean([l[uvl].uv[:] for l in f.loops], 0) for f in caras])
    m = np.median(muestra(col, uvs[:, 0], uvs[:, 1])[:, :3], 0)
    if m[2] > 0.25 and m[0] < 0.25 and m[1] < 0.08:          # indigo
        cadena |= caras
print('[skydark] cadena: %d caras' % len(cadena))


def texels(f, margen=1.5):
    """texels de la cara f (triangulada): [(iy, ix, bary)] con un margen en pixeles fuera del triangulo"""
    out = []
    lo = list(f.loops)
    for k in range(1, len(lo) - 1):
        tri = (lo[0], lo[k], lo[k + 1])
        P = np.array([[l[uvl].uv[0] * W, l[uvl].uv[1] * H] for l in tri])
        x0, y0 = np.floor(P.min(0) - margen).astype(int); x1, y1 = np.ceil(P.max(0) + margen).astype(int)
        xs, ys = np.meshgrid(np.arange(max(x0, 0), min(x1, W - 1) + 1), np.arange(max(y0, 0), min(y1, H - 1) + 1))
        q = np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5], 1)
        a, b, c = P
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9:
            continue
        l1 = ((b[1] - c[1]) * (q[:, 0] - c[0]) + (c[0] - b[0]) * (q[:, 1] - c[1])) / den
        l2 = ((c[1] - a[1]) * (q[:, 0] - c[0]) + (a[0] - c[0]) * (q[:, 1] - c[1])) / den
        L = np.stack([l1, l2, 1 - l1 - l2], 1)
        # distancia en pixeles a cada lado (bary * altura del vertice opuesto)
        alto = np.array([abs(den) / max(np.linalg.norm(b - c), 1e-9), abs(den) / max(np.linalg.norm(c - a), 1e-9),
                         abs(den) / max(np.linalg.norm(a - b), 1e-9)])
        ok = (L * alto).min(1) >= -margen
        Lc = np.clip(L[ok], 0, None); Lc /= Lc.sum(1, keepdims=True)
        out.append((ys.ravel()[ok], xs.ravel()[ok], Lc, [l.vert.co.copy() for l in tri]))
    return out


# ------------------------------------------------------------- 1. cara simetrica ----
fuente = [f for f in bm.faces if f not in cadena and f.calc_center_median().x > -0.002 and f.calc_center_median().y < -0.3]
tris, tri_uv = [], []
for f in fuente:
    lo = list(f.loops)
    for k in range(1, len(lo) - 1):
        tris.append([lo[0].vert.index, lo[k].vert.index, lo[k + 1].vert.index])
        tri_uv.append([lo[0][uvl].uv[:], lo[k][uvl].uv[:], lo[k + 1][uvl].uv[:]])
vco = [v.co.copy() for v in bm.verts]
bvh = BVHTree.FromPolygons(vco, tris)
# la piel del lado bueno que queda BAJO la cadena tiene pintada su sombra: no sirve de fuente
from mathutils.kdtree import KDTree
_cv = {q for f in cadena for q in f.verts if q.co.x > 0}
kd_cad = KDTree(max(len(_cv), 1))
for q in _cv:
    kd_cad.insert(q.co, q.index)
kd_cad.balance()
tri_uv = np.array(tri_uv)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


nuevo = {k: v.copy() for k, v in px.items()}
peso_max = np.zeros((H, W), np.float32)
n_tex, n_fallo = 0, 0
for f in bm.faces:
    cc = f.calc_center_median()
    if f in cadena or cc.x > 0.004 or cc.y > Y_CARA[0] + 0.02:
        continue
    nm = Vector((-f.normal.x, f.normal.y, f.normal.z))
    for ys, xs, L, (A, B, C) in texels(f):
        P = L[:, :1] * np.array(A) + L[:, 1:2] * np.array(B) + L[:, 2:] * np.array(C)
        w = smooth(0.0, -X_MEDIA, P[:, 0]) * smooth(Y_CARA[0], Y_CARA[1], P[:, 1])
        uvs = np.full((len(P), 2), np.nan)
        for i, p in enumerate(P):
            if w[i] <= 0.0:
                continue
            pm = Vector((-p[0], p[1], p[2]))
            loc, nor, idx, _d = bvh.ray_cast(pm + nm * 0.03, -nm, 0.06)
            lejos = abs(_d - 0.03) if idx is not None else 9.0
            if idx is None or nor.dot(nm) < 0.2:
                loc, nor, idx, _d = bvh.find_nearest(pm, 0.03)
                lejos = _d if idx is not None else 9.0
            if idx is None:
                n_fallo += 1
                continue
            # la malla no es simetrica del todo: si el espejo cae lejos de la piel buena, otra pieza -> se deja
            w[i] *= float(smooth(0.02, 0.008, np.array(lejos)))
            if _cv:
                w[i] *= float(smooth(0.012, 0.035, np.array(kd_cad.find(loc)[2])))
            if w[i] <= 0.0:
                continue
            a, b, c = (vco[j] for j in tris[idx])
            # baricentricas del punto en su triangulo
            v0, v1, v2 = b - a, c - a, loc - a
            d00, d01, d11, d20, d21 = v0.dot(v0), v0.dot(v1), v1.dot(v1), v2.dot(v0), v2.dot(v1)
            den = d00 * d11 - d01 * d01
            if abs(den) < 1e-14:
                continue
            bb = (d11 * d20 - d01 * d21) / den; cb = (d00 * d21 - d01 * d20) / den
            uvs[i] = tri_uv[idx][0] * (1 - bb - cb) + tri_uv[idx][1] * bb + tri_uv[idx][2] * cb
        ok = ~np.isnan(uvs[:, 0]) & (w > peso_max[ys, xs])
        if not ok.any():
            continue
        yy, xx, ww = ys[ok], xs[ok], w[ok][:, None]
        for k in nuevo:
            s = muestra(px[k], uvs[ok, 0], uvs[ok, 1])
            nuevo[k][yy, xx] = px[k][yy, xx] * (1 - ww) + s * ww
        peso_max[yy, xx] = w[ok]
        n_tex += int(ok.sum())
print('[skydark] cara: %d texels copiados del lado bueno (%d sin pareja)' % (n_tex, n_fallo))

# ------------------------------------------------------- 2. cadena sin naranja ----
mask = np.zeros((H, W), bool)
for f in cadena:
    for ys, xs, L, _ in texels(f, margen=2.0):
        mask[ys, xs] = True
c = nuevo['color']
hueco = mask & (c[..., 0] > c[..., 2] - 0.02)
bien = mask & ~hueco
print('[skydark] cadena: %d texels, %d naranjas' % (int(mask.sum()), int(hueco.sum())))
acc = c.copy()
for it in range(200):
    if not hueco.any():
        break
    s = np.zeros_like(acc); n = np.zeros((H, W), np.float32)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        b = np.roll(np.roll(bien, dy, 0), dx, 1)
        s += np.roll(np.roll(acc, dy, 0), dx, 1) * b[..., None]
        n += b
    llena = hueco & (n > 0)
    acc[llena] = s[llena] / n[llena][:, None]
    bien |= llena; hueco &= ~llena
if hueco.any():                                 # (eslabon entero naranja) el indigo tipico de la cadena
    acc[hueco] = np.median(acc[mask & ~hueco], 0)
nuevo['color'] = acc

for k, im in imgs.items():
    if k in nuevo:
        im.pixels.foreach_set(nuevo[k].ravel())
        im.pack()
bm.free()
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('[skydark] ok')
