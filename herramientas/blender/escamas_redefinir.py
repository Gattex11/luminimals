"""REDEFINE las escamas que YA tiene pintadas la textura (no inventa un patron nuevo):

  1. detecta las lineas de las escamas existentes (pixeles mas oscuros que su entorno)
  2. las redibuja NITIDAS en el mismo sitio (surco limpio y oscuro), y el interior de cada escama
     pasa a un color limpio con un ligero relieve (cupula: mas claro en el centro)
  3. NO toca cuernos, pinchos ni salientes (se detectan por la FORMA del modelo: lo que sobresale
     de la superficie), ni dientes, garras, ojos o boca. Tampoco lo que no es piel verde.
  La malla ya es simetrica y comparte la textura entre lados -> el resultado es simetrico.

Uso: blender --background <archivo.blend> --python escamas_redefinir.py -- [png_resultado] [png_mascara]
"""
import bpy, sys
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PNG_NUEVA = args[0] if args else None
PNG_MASC = args[1] if len(args) > 1 else None
FUERZA_LINEA = float(args[2]) if len(args) > 2 else 0.35     # lo oscuro del surco (0..1)
UMBRAL = float(args[3]) if len(args) > 3 else 0.33           # lineas mas debiles que esto no se marcan

ob = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
me = ob.data
nodo = next(n for n in ob.active_material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image and n.image.size[0] > 0)
img = nodo.image
W, H = img.size
px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
rgb = px[..., :3].copy()

# ---------------- forma: cuanto SOBRESALE cada vertice de la superficie (cuernos, pinchos, crestas)
V = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
E = np.array([e.vertices[:] for e in me.edges], dtype=np.int64)
grado = np.bincount(E.ravel(), minlength=len(V)).astype(np.float32)
S = V.copy()
for _ in range(40):                                   # superficie muy suavizada
    acc = np.zeros_like(S)
    np.add.at(acc, E[:, 0], S[E[:, 1]]); np.add.at(acc, E[:, 1], S[E[:, 0]])
    S = np.where(grado[:, None] > 0, acc / np.maximum(grado, 1)[:, None], S)
saliente = np.linalg.norm(V - S, axis=1)

# ---------------- texel -> pieza + saliente (rasterizando las UV)
me.calc_loop_triangles()
uvl = me.uv_layers.active.data
tris = np.array([t.vertices[:] for t in me.loop_triangles], dtype=np.int64)
tuv = np.array([[uvl[l].uv[:] for l in t.loops] for t in me.loop_triangles], dtype=np.float32)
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
sal_tx = np.full((H, W), 9.0, np.float32)
en_cuerpo = np.zeros((H, W), bool)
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
    s3 = saliente[tris[k]]
    val = l1[m] * s3[0] + l2[m] * s3[1] + l3[m] * s3[2]
    yy, xx = gy[m].astype(int), gx[m].astype(int)
    sal_tx[yy, xx] = np.minimum(sal_tx[yy, xx], val)
    en_cuerpo[yy, xx] = True

def caja(a, r):
    """media en una ventana (2r+1)^2 con sumas acumuladas"""
    p = np.pad(a, ((r + 1, r), (r + 1, r)) + ((0, 0),) * (a.ndim - 2), mode='edge')
    c = p.cumsum(0).cumsum(1)
    n = 2 * r + 1
    return (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / (n * n)

r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
lum = 0.3 * r + 0.59 * g + 0.11 * b
SAL = 0.012                                            # mas de 1,2 cm fuera de la superficie = cuerno / pincho
piel = en_cuerpo & (sal_tx < SAL) & (g >= r * 0.95) & (g >= b * 0.8) & (lum < 0.75) & ~((r > 0.35) & (r > 1.5 * g))
w = np.clip(caja(piel.astype(np.float32), 2) * 1.6 - 0.3, 0, 1)            # borde suave de la mascara
w *= np.clip((SAL * 1.4 - np.minimum(sal_tx, 1.0)) / (SAL * 0.6), 0, 1)     # se desvanece al subir el cuerno
print('[escamas] texels de piel a redefinir:', int((w > 0.01).sum()))

# ---------------- 1. lineas de las escamas existentes
media = caja(lum, 6)
grieta = np.clip((media - lum) / 0.05, 0, 1)            # 1 = linea oscura (ancha, borrosa)
ancha = np.clip(caja(np.clip((grieta - 0.12) / 0.25, 0, 1), 1) * 1.5, 0, 1)   # todo el trazo antiguo
# FINA: solo la cresta (el centro) de cada linea: mas oscura que sus vecinos en horizontal o en vertical
gs = caja(grieta, 1)
cresta = ((gs >= np.roll(gs, 1, 1)) & (gs >= np.roll(gs, -1, 1))) | ((gs >= np.roll(gs, 1, 0)) & (gs >= np.roll(gs, -1, 0)))
fina = cresta * np.clip((gs - UMBRAL) / 0.3, 0, 1)
fina = np.clip(np.maximum(fina, caja(fina, 1) * 1.1), 0, 1)            # antialiasing (~1,5 px)
# ---------------- 2. interior limpio: el trazo antiguo se rellena con el color de la escama
peso = (1 - ancha)[..., None]
limpio = caja(rgb * peso, 5) / np.maximum(caja(peso, 5), 1e-3)
# relieve: distancia a la linea fina mas cercana -> cupula
dist = np.where(fina > 0.5, 0.0, 30.0).astype(np.float32)
for _ in range(14):
    dist = np.minimum(dist, np.minimum.reduce([np.roll(dist, 1, 0), np.roll(dist, -1, 0),
                                               np.roll(dist, 1, 1), np.roll(dist, -1, 1)]) + 1)
radio = np.maximum(caja(dist, 6) * 1.6, 3.0)
domo = np.clip(dist / radio, 0, 1) ** 0.6
nuevo = limpio * (0.9 + 0.13 * domo)[..., None]
nuevo *= (1 - FUERZA_LINEA * fina)[..., None]           # linea fina y nitida
out = rgb * (1 - w[..., None]) + nuevo * w[..., None]
res = px.copy(); res[..., :3] = np.clip(out, 0, 1)
img.pixels = res.ravel()
img.pack()
if PNG_NUEVA:
    cp = img.copy(); cp.filepath_raw = PNG_NUEVA; cp.file_format = 'PNG'; cp.save(); bpy.data.images.remove(cp)
if PNG_MASC:
    mk = bpy.data.images.new('mascara', W, H)
    mm = np.ones((H, W, 4), np.float32); mm[..., :3] = w[..., None]
    mk.pixels = mm.ravel(); mk.filepath_raw = PNG_MASC; mk.file_format = 'PNG'; mk.save()
bpy.ops.wm.save_mainfile()
print('[escamas] listo')
