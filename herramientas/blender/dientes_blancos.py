"""DIENTES MAS BLANCOS: solo la textura de los dientes (piezas sueltas dentro de la boca, color hueso).
Pasan a un blanco marfil conservando su sombreado (cada diente mantiene sus luces y sombras).
Garras, pinchos y cuernos no se tocan.

Uso: blender --background <archivo.blend> --python dientes_blancos.py -- [fuerza 0..1]
"""
import bpy, sys
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
FUERZA = float(args[0]) if args else 0.85
MARFIL = np.array([0.97, 0.95, 0.90], np.float32)

ob = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
me = ob.data
nodo = next(n for n in ob.active_material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image and n.image.size[0] > 0)
img = nodo.image
W, H = img.size
px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)

me.calc_loop_triangles()
uvl = me.uv_layers.active.data
V = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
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
ids, cuenta = np.unique(pieza, return_counts=True)
cuerpo = ids[cuenta.argmax()]
ymin, ymax = V[:, 1].min(), V[:, 1].max()
largo = ymax - ymin
zmax = V[:, 2].max()

def texels(ks):
    out = []
    for k in ks:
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
        m = (l1 >= -0.02) & (l2 >= -0.02) & (1 - l1 - l2 >= -0.02)
        out.append(np.stack([gy[m].astype(int), gx[m].astype(int)], -1))
    return np.concatenate(out) if out else np.zeros((0, 2), int)

n_d = 0
for pid in ids:
    if pid == cuerpo:
        continue
    ks = np.nonzero(pieza == pid)[0]
    vs = np.unique(tris[ks].ravel())
    c = V[vs].mean(0)
    # dentro de la boca: delante (cabeza) y a media altura de la cabeza, cerca del centro
    if not (c[1] < ymin + 0.18 * largo and 0.3 * zmax < c[2] < 0.8 * zmax and abs(c[0]) < 0.12):
        continue
    t = texels(ks)
    if len(t) == 0:
        continue
    col = px[t[:, 0], t[:, 1], :3]
    med = np.median(col, 0)
    satur = (med.max() - med.min()) / max(med.max(), 1e-3)
    if not (med.mean() > 0.2 and satur < 0.35 and not (med[1] > med[0] * 1.08)):   # hueso: poco saturado (ni ojo rojo ni piel verde)
        continue
    lum = col.mean(1)
    ref = np.percentile(lum, 85)
    sombra = np.clip(lum / max(ref, 1e-3), 0.55, 1.06)
    blanco = MARFIL[None, :] * sombra[:, None]
    px[t[:, 0], t[:, 1], :3] = np.clip(col * (1 - FUERZA) + blanco * FUERZA, 0, 1)
    n_d += 1
img.pixels = px.ravel()
img.pack()
bpy.ops.wm.save_mainfile()
print('[dientes] blanqueados:', n_d)
