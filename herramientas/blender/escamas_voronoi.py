"""ESCAMAS BIEN DEFINIDAS generadas sobre la textura de una criatura (Voronoi 3D en la superficie).

  1. cada texel de la textura -> su punto 3D en la malla (rasterizando las UV)
  2. escamas = celdas de Voronoi 3D (con |x| -> simetricas): surco oscuro entre escamas, cupula
     suave y una variacion de tono por escama. Grandes en lomo/costados, pequenas en cabeza y patas.
  3. solo sobre la PIEL del cuerpo (la pieza mas grande, color verde): ni cuernos, pinchos, dientes,
     garras, ojos o boca. Las grietas pintadas por Tripo se suavizan antes para que no choquen.

Uso: blender --background <archivo.blend> --python escamas_voronoi.py -- [png_original] [png_resultado]
Guarda el .blend con la textura nueva empaquetada.
"""
import bpy, sys, math
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PNG_ORIG = args[0] if args else None
PNG_NUEVA = args[1] if len(args) > 1 else None

ob = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
me = ob.data
mat = ob.active_material
nodo = next(n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image and n.image.size[0] > 0)
img = nodo.image
W, H = img.size
px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
if PNG_ORIG:
    cp = img.copy(); cp.filepath_raw = PNG_ORIG; cp.file_format = 'PNG'; cp.save()
    bpy.data.images.remove(cp)
print('[escamas] textura', img.name, W, H)

# ---------------- 1. texel -> punto 3D (solo la pieza mas grande = cuerpo)
me.calc_loop_triangles()
uvl = me.uv_layers.active.data
V = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
tris = np.array([t.vertices[:] for t in me.loop_triangles], dtype=np.int64)
tuv = np.array([[uvl[l].uv[:] for l in t.loops] for t in me.loop_triangles], dtype=np.float32)
# piezas (union-find por vertices)
par = np.arange(len(V))
def raiz(i):
    while par[i] != i:
        par[i] = par[par[i]]; i = par[i]
    return i
for a, b, c in tris:
    ra = raiz(a)
    for j in (b, c):
        rj = raiz(j)
        if rj != ra:
            par[rj] = ra
pieza = np.array([raiz(t[0]) for t in tris])
cuerpo = np.bincount(pieza).argmax()
pos = np.zeros((H, W, 3), np.float32)
nor = np.zeros((H, W, 3), np.float32)
cov = np.zeros((H, W), bool)
for k in np.nonzero(pieza == cuerpo)[0]:
    uv = tuv[k] * np.array([W, H], np.float32)
    x0, y0 = np.floor(uv.min(0)).astype(int) - 1
    x1, y1 = np.ceil(uv.max(0)).astype(int) + 1
    x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W - 1), min(y1, H - 1)
    if x1 < x0 or y1 < y0:
        continue
    gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
    a, b, c = uv
    d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
    if abs(d) < 1e-9:
        continue
    l1 = ((b[0] - gx) * (c[1] - gy) - (c[0] - gx) * (b[1] - gy)) / d
    l2 = ((c[0] - gx) * (a[1] - gy) - (a[0] - gx) * (c[1] - gy)) / d
    l3 = 1 - l1 - l2
    m = (l1 >= -0.01) & (l2 >= -0.01) & (l3 >= -0.01)
    if not m.any():
        continue
    P = V[tris[k]]
    p3 = l1[m, None] * P[0] + l2[m, None] * P[1] + l3[m, None] * P[2]
    n = np.cross(P[1] - P[0], P[2] - P[0]); n = n / (np.linalg.norm(n) + 1e-12)
    yy, xx = gy[m].astype(int), gx[m].astype(int)
    pos[yy, xx] = p3; nor[yy, xx] = n; cov[yy, xx] = True
# rellenar unos texels alrededor de las costuras de UV
cv = cov.copy()
for _ in range(4):
    acc = np.zeros_like(pos); cn = np.zeros((H, W), np.float32)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        mk = np.roll(cv, (dy, dx), (0, 1))
        acc += np.roll(pos, (dy, dx), (0, 1)) * mk[..., None]; cn += mk
    nu = ~cv & (cn > 0)
    pos[nu] = acc[nu] / cn[nu][:, None]; cv |= nu
print('[escamas] texels del cuerpo:', int(cov.sum()))

# ---------------- mascara de PIEL (verde) dentro del cuerpo
rgb = px[..., :3]
r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
lum = 0.3 * r + 0.59 * g + 0.11 * b
piel = cv & (g >= r * 0.95) & (g >= b * 0.8) & (lum < 0.75) & ~((r > 0.35) & (r > 1.5 * g))
# suavizar el borde de la mascara
def blur(a, it=2):
    a = a.astype(np.float32)
    for _ in range(it):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5
    return a
wsk = np.clip(blur(piel, 3) * 1.4 - 0.2, 0, 1)

# ---------------- 2. suavizar las grietas pintadas por Tripo (solo en la piel)
suave = rgb.copy()
for _ in range(3):
    suave = (suave + np.roll(suave, 1, 0) + np.roll(suave, -1, 0) + np.roll(suave, 1, 1) + np.roll(suave, -1, 1)) / 5
# las grietas son mas oscuras que su entorno: se aclaran hacia el entorno
osc = np.clip((suave.mean(-1) - rgb.mean(-1)) / 0.08, 0, 1)[..., None]
base = rgb * (1 - 0.75 * osc * wsk[..., None]) + suave * (0.75 * osc * wsk[..., None])

# ---------------- 3. Voronoi 3D simetrico
def hash3(c):
    c = c.astype(np.int64)
    n = (c[..., 0] * 73856093) ^ (c[..., 1] * 19349663) ^ (c[..., 2] * 83492791)
    n = (n ^ (n >> 13)) * 1274126177
    return ((n ^ (n >> 16)) & 0xffff) / 65535.0
def worley(Q, cell):
    q = Q / cell
    bse = np.floor(q)
    F1 = np.full(q.shape[:-1], 9.0, np.float32); F2 = F1.copy(); ID = np.zeros(q.shape[:-1], np.float32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                c = bse + np.array([dx, dy, dz])
                j = np.stack([hash3(c), hash3(c + 17), hash3(c + 43)], -1) * 0.8 + 0.1
                d = np.linalg.norm(q - (c + j), axis=-1).astype(np.float32)
                hid = hash3(c + 91).astype(np.float32)
                m1 = d < F1
                F2 = np.where(m1, F1, np.minimum(F2, d)); ID = np.where(m1, hid, ID); F1 = np.where(m1, d, F1)
    return F1, F2, ID
def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

ys_, xs_ = np.nonzero(wsk > 0.01)
Q = pos[ys_, xs_].copy()
Q[:, 0] = np.abs(Q[:, 0])                       # simetrico
N = nor[ys_, xs_]
ymin, ymax = V[:, 1].min(), V[:, 1].max()
largo = ymax - ymin
# tamano: grandes en lomo y costados, pequenas en cabeza, patas y punta de la cola
cabeza = ss(ymin + 0.30 * largo, ymin + 0.20 * largo, Q[:, 1])
patas = ss(0.40 * Q[:, 2].max() + 0.02, 0.25 * Q[:, 2].max(), Q[:, 2])
cola = ss(ymin + 0.70 * largo, ymin + 0.95 * largo, Q[:, 1])
peq = np.clip(np.maximum(np.maximum(cabeza, patas), cola), 0, 1)
CEL = 0.022 * largo                              # escama grande (~2 % del largo)
f1a, f2a, ida = worley(Q, CEL)
f1b, f2b, idb = worley(Q, CEL * 0.6)
borde = ss(0.0, 0.14, f2a - f1a) * (1 - peq) + ss(0.0, 0.14, f2b - f1b) * peq     # 0 en el surco
domo = (1 - np.clip(f1a, 0, 1) ** 2) * (1 - peq) + (1 - np.clip(f1b, 0, 1) ** 2) * peq
idv = ida * (1 - peq) + idb * peq
# vientre (normal hacia abajo): placas mas suaves y algo mas claras
vientre = ss(-0.2, -0.7, N[:, 2])
surco = (1 - borde) * (1 - 0.5 * vientre)
luz = np.clip(N[:, 2] * 0.5 + 0.5, 0, 1)         # el borde de arriba de cada escama, algo mas claro
shade = 1 - 0.42 * surco + 0.10 * (domo - 0.5) + 0.08 * (idv - 0.5) + 0.05 * vientre + 0.04 * borde * luz
out = base.copy()
w = wsk[ys_, xs_]
nuevo = base[ys_, xs_] * shade[:, None]
nuevo[:, 0] += 0.012 * (idv - 0.5)               # matiz: unas escamas mas calidas, otras mas frias
nuevo[:, 2] -= 0.010 * (idv - 0.5)
out[ys_, xs_] = base[ys_, xs_] * (1 - w[:, None]) + nuevo * w[:, None]
res = px.copy(); res[..., :3] = np.clip(out, 0, 1)
img.pixels = res.ravel()
img.pack()
if PNG_NUEVA:
    cp = img.copy(); cp.filepath_raw = PNG_NUEVA; cp.file_format = 'PNG'; cp.save()
    bpy.data.images.remove(cp)
bpy.ops.wm.save_mainfile()
print('[escamas] listo: texels con escamas', len(ys_))
