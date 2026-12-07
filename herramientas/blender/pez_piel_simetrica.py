"""(SKYLANCE PUP) PIEL SIMETRICA: la cabeza se horneo con una isla de textura por lado y quedaron distintas
(la franja de delante de los ojos, los blancos de la boca). Cada texel del lado x>0 toma el color de su punto
espejo (-x, y, z) del lado x<0 (que tiene mas resolucion). Vale para todas las texturas de la piel; el color
no se toca (sin manchas: la piel se queda como la pintada).
Va DESPUES de pez_cabeza_limpia.py (pup) y antes de pez_anim.py.
Uso: blender --background pez_cabeza.blend --python pez_piel_simetrica.py -- <salida.blend>
"""
import bpy, sys, math
import numpy as np
from mathutils.kdtree import KDTree

OUT = sys.argv[sys.argv.index('--') + 1]
ob = bpy.data.objects['Pez']; me = ob.data
arm = bpy.data.objects.get('Pez_rig')
if arm and arm.animation_data:
    arm['_accion'] = arm.animation_data.action.name if arm.animation_data.action else ''
    arm.animation_data.action = None
if arm:
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
me.calc_loop_triangles()
uv = me.uv_layers.active.data
V = np.array([v.co[:] for v in me.vertices])

def imagen_de(mat):
    if mat is None or not mat.use_nodes:
        return None
    for n in mat.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image:
            return n.image
    return None

def rasterizar(img, tris):
    """texel -> (indice de triangulo, baricentricas) para los triangulos dados"""
    W, H = img.size
    tri_id = np.full((H, W), -1, np.int32); bar = np.zeros((H, W, 3), np.float32)
    for t in tris:
        q = np.array([uv[l].uv[:] for l in t.loops]) * (W, H) - 0.5
        x0, y0 = np.floor(q.min(0)).astype(int); x1, y1 = np.ceil(q.max(0)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W - 1), min(y1, H - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        (ax_, ay), (bx, by), (cx, cy) = q
        den = (by - cy) * (ax_ - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        l0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
        l1 = ((cy - ay) * (gx - cx) + (ax_ - cx) * (gy - cy)) / den
        l2 = 1 - l0 - l1
        dentro = (l0 >= -0.01) & (l1 >= -0.01) & (l2 >= -0.01)
        tri_id[gy[dentro], gx[dentro]] = t.index
        bar[gy[dentro], gx[dentro]] = np.stack([l0, l1, l2], -1)[dentro]
    return tri_id, bar

def dilatar(px, cubierto, n=6):
    """rellena el margen de las islas con el color del vecino (sin costuras al hacer mipmaps)"""
    c = cubierto.copy()
    for _ in range(n):
        nuevo = c.copy(); acc = np.zeros_like(px); cnt = np.zeros(c.shape)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            s = np.roll(np.roll(c, dy, 0), dx, 1); sp = np.roll(np.roll(px, dy, 0), dx, 1)
            add = s & ~c
            acc[add] += sp[add]; cnt[add] += 1; nuevo |= add
        f = cnt > 0
        px[f] = acc[f] / cnt[f][:, None]
        c = nuevo
    return px

tris_por_img = {}
for t in me.loop_triangles:
    img = imagen_de(me.materials[t.material_index] if t.material_index < len(me.materials) else None)
    if img is not None:
        tris_por_img.setdefault(img.name, []).append(t)
TV = np.array([t.vertices[:] for t in me.loop_triangles])

# 1) todas las texturas: texel -> punto 3D y color. Un lado y su espejo pueden estar en texturas DISTINTAS
#    (la mandibula: un lado en la de la cabeza y el otro en la del cuerpo), asi que el espejo se busca en todas
datos = {}
for nombre, tris in tris_por_img.items():
    if nombre.startswith('dorsal') or nombre.startswith('cresta'):
        continue
    img = bpy.data.images[nombre]; W, H = img.size
    px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)
    tri_id, bar = rasterizar(img, tris)
    cub = tri_id >= 0
    iy, ix = np.nonzero(cub)
    P = np.einsum('nk,nkd->nd', bar[iy, ix], V[TV[tri_id[iy, ix]]])
    datos[nombre] = (img, px, cub, iy, ix, P, px[iy, ix, :3].copy())
# lado x<0 de todas las texturas en un solo arbol
fuente_col = []
kd = KDTree(sum(int((d[5][:, 0] < -0.002).sum()) for d in datos.values()))
for img, px, cub, iy, ix, P, col in datos.values():
    for k in np.nonzero(P[:, 0] < -0.002)[0]:
        kd.insert(P[k], len(fuente_col)); fuente_col.append(col[k])
kd.balance()
fuente_col = np.array(fuente_col)
# 2) lado x>0 <- su espejo, y escribir
for nombre, (img, px, cub, iy, ix, P, col) in datos.items():
    orig = col.copy()
    pos = np.nonzero(P[:, 0] > 0.002)[0]
    n_cp = 0
    # primero en la MISMA textura (si no, el ojo coge el color de la mejilla de la otra) y si no, en todas
    negs = np.nonzero(P[:, 0] < -0.002)[0]
    kd1 = KDTree(len(negs))
    for k in negs:
        kd1.insert(P[k], int(k))
    kd1.balance()
    for k in pos:
        p = P[k]
        q = (-p[0], p[1], p[2])
        _, j, d = kd1.find(q)
        if j is not None and d < 0.01:
            col[k] = orig[j]; n_cp += 1
            continue
        _, j, d = kd.find(q)
        if j is not None and d < 0.01:
            col[k] = fuente_col[j]; n_cp += 1
    px[iy, ix, :3] = col
    px[..., :3] = dilatar(px[..., :3], cub)
    img.pixels[:] = px.ravel(); img.pack()
    print('[simetria] %s: %d texels, lado x>0 %d, copiados del espejo %d' % (nombre, len(P), len(pos), n_cp))

if arm and arm.get('_accion'):
    arm.animation_data.action = bpy.data.actions[arm['_accion']]
bpy.ops.wm.save_as_mainfile(filepath=OUT)
