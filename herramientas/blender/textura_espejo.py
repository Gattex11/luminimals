"""Hace SIMETRICA la textura de un modelo: copia el lado ORIGEN al otro lado.
Para cada texel del lado destino: punto 3D -> se espeja en X -> punto mas cercano de la
malla -> su UV -> color de la textura original. Guarda un PNG (no toca el .blend).

El plano de simetria puede estar girado (modelos de Tripo que salen rotados en Z):
normal = (cos yaw, sin yaw, 0) y pasa por (off, 0, 0).

Uso: blender --background <archivo.blend> --python textura_espejo.py -- <salida.png> [origen] [yaw_grados] [off]
  origen: 'der' = derecha de la criatura (lado -normal)  |  'izq' = lado +normal
"""
import bpy, sys, time
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:]
SALIDA = args[0]
ORIGEN = args[1] if len(args) > 1 else 'der'
SIGNO_DEST = 1.0 if ORIGEN == 'der' else -1.0     # lado que se sobrescribe
YAW = np.radians(float(args[2])) if len(args) > 2 else 0.0
OFF = float(args[3]) if len(args) > 3 else 0.0
NRM = np.array([np.cos(YAW), np.sin(YAW), 0.0]); P0 = np.array([OFF, 0.0, 0.0])
PAD = 6
t0 = time.time()

ob = next(o for o in bpy.data.objects if o.type == 'MESH')
me = ob.data
img = next(n.image for n in me.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE')
W, H = img.size
src = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
me.calc_loop_triangles()
uvd = me.uv_layers.active.data
tris = me.loop_triangles
P = np.array([[me.vertices[i].co[:] for i in t.vertices] for t in tris], dtype=np.float64)   # (T,3,3)
UV = np.array([[uvd[l].uv[:] for l in t.loops] for t in tris], dtype=np.float64)             # (T,3,2)
bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [t.vertices[:] for t in tris])
print('tris', len(tris), 'tex', W, H)


def bary(p, a, b, c):
    v0, v1, v2 = b - a, c - a, p - a
    d00 = (v0 * v0).sum(-1); d01 = (v0 * v1).sum(-1); d11 = (v1 * v1).sum(-1)
    d20 = (v2 * v0).sum(-1); d21 = (v2 * v1).sum(-1)
    den = d00 * d11 - d01 * d01
    den = np.where(np.abs(den) < 1e-20, 1e-20, den)
    v = (d11 * d20 - d01 * d21) / den
    w = (d00 * d21 - d01 * d20) / den
    return 1 - v - w, v, w


# --- rasterizar en UV: que texels son del lado destino y su punto 3D
cubierto = np.zeros((H, W), bool)
dest_xy, dest_p = [], []
for k in range(len(tris)):
    uv = UV[k] * [W, H] - 0.5
    x0, y0 = np.floor(uv.min(0)).astype(int) - 1
    x1, y1 = np.ceil(uv.max(0)).astype(int) + 1
    x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W - 1), min(y1, H - 1)
    if x1 < x0 or y1 < y0:
        continue
    gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
    q = np.stack([gx.ravel(), gy.ravel()], -1).astype(np.float64)
    l0, l1, l2 = bary(q, uv[0], uv[1], uv[2])
    m = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
    if not m.any():
        continue
    cubierto[gy.ravel()[m], gx.ravel()[m]] = True
    if ((P[k].mean(0) - P0) @ NRM) * SIGNO_DEST <= 0:
        continue
    l0, l1, l2 = np.clip(l0[m], 0, 1), np.clip(l1[m], 0, 1), np.clip(l2[m], 0, 1)
    s = l0 + l1 + l2
    p3 = (np.outer(l0, P[k, 0]) + np.outer(l1, P[k, 1]) + np.outer(l2, P[k, 2])) / s[:, None]
    dest_xy.append(np.stack([gy.ravel()[m], gx.ravel()[m]], -1))
    dest_p.append(p3)
dest_xy = np.concatenate(dest_xy); dest_p = np.concatenate(dest_p)
# un texel puede salir en dos tris vecinos: quedarse con uno
_, uniq = np.unique(dest_xy[:, 0] * W + dest_xy[:, 1], return_index=True)
dest_xy, dest_p = dest_xy[uniq], dest_p[uniq]
print('texels destino', len(dest_xy), '%.1fs' % (time.time() - t0))

# --- espejar y buscar el punto mas cercano
mir = dest_p - 2 * ((dest_p - P0) @ NRM)[:, None] * NRM
hit = np.zeros((len(mir), 3)); idx = np.zeros(len(mir), int)
fn = bvh.find_nearest
for i, p in enumerate(mir):
    loc, _, fi, _ = fn(Vector(p))
    hit[i] = loc; idx[i] = fi
print('bvh %.1fs' % (time.time() - t0))
a, b, c = P[idx, 0], P[idx, 1], P[idx, 2]
l0, l1, l2 = bary(hit, a, b, c)
l0, l1, l2 = np.clip(l0, 0, 1), np.clip(l1, 0, 1), np.clip(l2, 0, 1)
s = l0 + l1 + l2
uv = (UV[idx, 0] * l0[:, None] + UV[idx, 1] * l1[:, None] + UV[idx, 2] * l2[:, None]) / s[:, None]

# --- muestreo bilineal
fx = uv[:, 0] * W - 0.5; fy = uv[:, 1] * H - 0.5
ix = np.clip(np.floor(fx).astype(int), 0, W - 2); iy = np.clip(np.floor(fy).astype(int), 0, H - 2)
tx = np.clip(fx - ix, 0, 1)[:, None]; ty = np.clip(fy - iy, 0, 1)[:, None]
col = (src[iy, ix] * (1 - tx) * (1 - ty) + src[iy, ix + 1] * tx * (1 - ty)
       + src[iy + 1, ix] * (1 - tx) * ty + src[iy + 1, ix + 1] * tx * ty)
out = src.copy()
out[dest_xy[:, 0], dest_xy[:, 1]] = col

# --- padding: extender el color nuevo unos pixeles fuera de las islas (evita bordes)
hecho = np.zeros((H, W), bool); hecho[dest_xy[:, 0], dest_xy[:, 1]] = True
for _ in range(PAD):
    acc = np.zeros((H, W, 4), np.float32); n = np.zeros((H, W), np.float32)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        sh = np.roll(hecho, (dy, dx), (0, 1))
        acc += np.roll(out, (dy, dx), (0, 1)) * sh[..., None]; n += sh
    nuevo = (n > 0) & ~hecho & ~cubierto
    out[nuevo] = acc[nuevo] / n[nuevo][:, None]
    hecho |= nuevo

res = bpy.data.images.new('espejo', W, H, alpha=False)
res.pixels[:] = out.ravel()
res.filepath_raw = SALIDA
res.file_format = 'PNG'
res.save()
print('[textura_espejo] OK ->', SALIDA, '%.1fs' % (time.time() - t0))
