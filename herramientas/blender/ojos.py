"""Pinta ojos nuevos por codigo sobre el albedo (estilo simple de portatil clasico).

1. Sube el albedo a 1024 px (el ojo necesita pixeles).
2. Busca los ojos: texels rojos de la cabeza, agrupados por lado (x>0 / x<0).
3. Para cada ojo calcula centro, normal y radio en 3D, y repinta cada texel
   del ojo segun su posicion en el plano del ojo: iris con degradado,
   pupila vertical de reptil, contorno oscuro y dos brillos.
Uso: blender --background <archivo.blend> --python ojos.py -- <dir_renders>
"""
import bpy, bmesh, sys, os, math
import numpy as np
from mathutils import Vector

_args = sys.argv[sys.argv.index('--') + 1:]
rdir = _args[0]
PIXELS = int(_args[1]) if len(_args) > 1 else 0      # 0 = suave; N = celdas a lo ancho del ojo
BRILLOS = (_args[2] != '0') if len(_args) > 2 else True
PUPILA = _args[3] if len(_args) > 3 else 'rendija'      # 'rendija' (reptil) o 'redonda'
IRIS = _args[4] if len(_args) > 4 else 'rojo'           # 'rojo' o 'ambar' (mas amable)
SIMETRICA = True
ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent)
alb = bpy.data.images['dino_albedo']
S0 = alb.size[0]
SIZE = 1024
a = np.array(alb.pixels[:], dtype=np.float32).reshape(S0, S0, 4)
if S0 != SIZE:
    a = a.repeat(SIZE // S0, axis=0).repeat(SIZE // S0, axis=1)
img = a[..., :3].copy()

# --- mapa texel -> posicion 3D y normal (solo caras de la cabeza)
bm = bmesh.new(); bm.from_mesh(ob.data)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
uvl = bm.loops.layers.uv.active
pos = np.full((SIZE, SIZE, 3), np.nan, dtype=np.float32)
nrm = np.zeros((SIZE, SIZE, 3), dtype=np.float32)
for f in bm.faces:
    c = f.calc_center_median()
    if not (c.y < -0.55 and c.z > 0.65):
        continue
    P = np.array([l.vert.co[:] for l in f.loops], dtype=np.float32)
    U = np.array([(l[uvl].uv.x * SIZE, l[uvl].uv.y * SIZE) for l in f.loops])
    x0, y0 = np.floor(U.min(0)).astype(int); x1, y1 = np.ceil(U.max(0)).astype(int)
    x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, SIZE - 1), min(y1, SIZE - 1)
    if x1 < x0 or y1 < y0:
        continue
    X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
    (ax, ay), (bx, by), (cx, cy) = U
    den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(den) < 1e-9:
        continue
    l1 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / den
    l2 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / den
    l3 = 1 - l1 - l2
    ins = (l1 >= -0.02) & (l2 >= -0.02) & (l3 >= -0.02)
    pp = l1[..., None] * P[0] + l2[..., None] * P[1] + l3[..., None] * P[2]
    sub = pos[y0:y1 + 1, x0:x1 + 1]
    sub[ins] = pp[ins]
    nsub = nrm[y0:y1 + 1, x0:x1 + 1]
    nsub[ins] = np.array(f.normal[:], dtype=np.float32)
bm.free()
valid = ~np.isnan(pos[..., 0])

# --- ojos: texels rojos en la cabeza
r, g, b = img[..., 0], img[..., 1], img[..., 2]
red = valid & (r > 0.30) & (r > g * 1.8) & (r > b * 1.8)
eyes = []
# malla simetrica: los dos ojos comparten textura -> basta con pintar uno
for side in ((1,) if SIMETRICA else (1, -1)):
    m = red & (pos[..., 0] * side > 0.08)
    if m.sum() < 5:
        continue
    pts = pos[m]
    c = np.median(pts, axis=0)
    near = np.linalg.norm(pts - c, axis=1) < 0.12        # descarta rojos sueltos (boca, etc.)
    pts = pts[near]
    c = pts.mean(axis=0)
    n = nrm[m][near].mean(axis=0)
    n /= np.linalg.norm(n)
    R = float(np.percentile(np.linalg.norm(pts - c, axis=1), 92)) * 1.05
    eyes.append((side, c, n, R, int(near.sum())))
print('[ojos] encontrados', [(s, [round(float(x), 3) for x in c], round(R, 3), k) for s, c, n, R, k in eyes])

OUT = np.array([0.07, 0.02, 0.02])
if IRIS == 'ambar':
    OUT = np.array([0.16, 0.10, 0.05])   # contorno marron suave en vez de negro
for side, c, n, R, _ in eyes:
    up = np.array([0, 0, 1.0]) - n * n[2]
    up /= np.linalg.norm(up)
    sideax = np.cross(up, n)
    if sideax[1] > 0:                      # u positivo = hacia delante (-Y)
        sideax = -sideax
    d3 = pos - c
    u = (d3 @ sideax) / R
    v = (d3 @ up) / R
    h = d3 @ n
    if PIXELS:   # rejilla de pixeles gordos sobre la superficie del ojo
        u = (np.floor(u * PIXELS / 2) + 0.5) / (PIXELS / 2)
        v = (np.floor(v * PIXELS / 2) + 0.5) / (PIXELS / 2)
    dist = np.sqrt(u * u + v * v)
    region = valid & (dist < 1.12) & (np.abs(h) < R * 0.9)
    # iris: naranja brillante en el centro -> rojo -> granate en el borde
    t = np.clip(dist, 0, 1)[..., None]
    if PIXELS and IRIS == 'ambar':   # ambar calido: amable, nada agresivo
        col = np.where(t < 0.55, np.array([1.00, 0.80, 0.28]),
              np.where(t < 0.80, np.array([0.93, 0.56, 0.14]), np.array([0.62, 0.32, 0.08])))
    elif PIXELS:   # pocos tonos planos, sin degradado suave
        col = np.where(t < 0.40, np.array([0.95, 0.35, 0.05]),
              np.where(t < 0.72, np.array([0.80, 0.05, 0.03]), np.array([0.45, 0.0, 0.01])))
    else:
        c_in, c_mid, c_out = np.array([1.0, 0.62, 0.12]), np.array([0.85, 0.06, 0.03]), np.array([0.38, 0.0, 0.01])
        col = np.where(t < 0.55, c_in + (c_mid - c_in) * (t / 0.55), c_mid + (c_out - c_mid) * ((t - 0.55) / 0.45))
        ring = (np.abs(dist - 0.42) < 0.05)[..., None]
        col = np.where(ring, col * 1.15, col)
    if PUPILA == 'redonda':
        # pupila redonda estandar (centrada); en rejilla de pixeles queda como un circulo pixelado
        slit = dist < 0.42
    else:
        # pupila vertical de reptil
        vv = np.clip(v / 0.82, -1, 1)
        slit = (np.abs(u) < (0.20 if PIXELS else 0.14) * np.sqrt(np.clip(1 - vv * vv, 0, 1))) & (np.abs(v) < 0.82)
    col = np.where(slit[..., None], np.array([0.02, 0.0, 0.0]), col)
    # contorno oscuro
    col = np.where((dist >= 0.95)[..., None], OUT, col)
    # brillos
    hl1 = ((u - 0.32) ** 2 + (v - 0.38) ** 2) < 0.17 ** 2
    hl2 = ((u + 0.28) ** 2 + (v + 0.32) ** 2) < 0.07 ** 2
    if BRILLOS:
        col = np.where((hl1 | hl2)[..., None], np.array([1.0, 0.98, 0.95]), col)
    img[region] = np.clip(col[region], 0, 1)

# --- guardar albedo nuevo
new = bpy.data.images.new("dino_albedo_tmp", SIZE, SIZE, alpha=False)
px = np.ones((SIZE, SIZE, 4), dtype=np.float32)
px[..., :3] = img
new.pixels[:] = px.ravel()
new.pack()
old_name = alb.name
alb.user_remap(new)
bpy.data.images.remove(alb)
new.name = old_name

# --- render de cerca de un ojo
scn = bpy.context.scene
scn.render.engine = 'BLENDER_WORKBENCH'
scn.display.shading.light = 'STUDIO'
scn.display.shading.color_type = 'TEXTURE'
scn.render.resolution_x, scn.render.resolution_y = 640, 420
cd = bpy.data.cameras.new("CamOjo")
cam = bpy.data.objects.new("CamOjo", cd)
scn.collection.objects.link(cam)
scn.camera = cam
cd.lens = 50
arm = ob.parent
arm.animation_data.action = bpy.data.actions.get('idle')
scn.frame_set(1)
for k, (side, c, n, R, _) in enumerate(eyes):
    tgt = Vector(c.tolist())
    loc = tgt + Vector(n.tolist()) * 0.9 + Vector((0, -0.35, 0.15))
    cam.location = loc
    cam.rotation_euler = (tgt - loc).to_track_quat('-Z', 'Y').to_euler()
    scn.render.filepath = os.path.join(rdir, f'ojo_{k}.png')
    bpy.ops.render.render(write_still=True)
cam.location = (0.6, -2.6, 1.1)
cam.rotation_euler = (Vector((0, -0.9, 0.85)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
scn.render.filepath = os.path.join(rdir, 'ojo_cara.png')
bpy.ops.render.render(write_still=True)
bpy.data.objects.remove(cam, do_unlink=True)
bpy.ops.wm.save_mainfile()
print('[ojos] ok')
