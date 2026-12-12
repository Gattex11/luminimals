"""RETRATO de un Skylance para su ficha del bestiario: render con fondo transparente, vista de 3/4 desde delante
y algo por arriba, en una pose del idle. Luego se recorta al contorno (con margen) y se guarda en PNG.
Uso: blender --background <pez>_anim.blend --python pez_retrato.py -- <salida.png> [fotograma] [derecha]
(derecha: la camara por el lado +X, el lado bueno del Oscuro)
"""
import bpy, sys, math
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
OUT = args[0]
FOTO = int(args[1]) if len(args) > 1 else 40
esc = bpy.context.scene

arm = bpy.data.objects.get('Pez_rig')
if arm and arm.animation_data and 'idle' in bpy.data.actions:
    arm.animation_data.action = bpy.data.actions['idle']
esc.frame_set(FOTO)
ob = bpy.data.objects['Pez']
dg = bpy.context.evaluated_depsgraph_get()
me = ob.evaluated_get(dg).to_mesh()
P = np.array([ob.matrix_world @ v.co for v in me.vertices])
centro = Vector(((P.min(0) + P.max(0)) / 2).tolist())

# camara ortografica de 3/4: delante (-Y), a la izquierda del pez y algo por arriba
d = Vector((0.62 if 'derecha' in args else -0.62, -0.72, 0.38)).normalized()
cam_d = bpy.data.cameras.new('retrato')
cam_d.type = 'ORTHO'
cam = bpy.data.objects.new('retrato', cam_d)
esc.collection.objects.link(cam)
cam.location = centro + d * 10
cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
bpy.context.view_layer.update()
inv = cam.matrix_world.inverted()
Q = np.array([(inv @ Vector(p.tolist()))[:2] for p in P])
cam_d.ortho_scale = float(max(np.ptp(Q[:, 0]), np.ptp(Q[:, 1]))) * 1.15
esc.camera = cam

# luces: principal calida, relleno frio y contraluz
for n, rot, e, col in [('key', (50, 0, -40), 4.0, (1.0, 0.95, 0.88)), ('fill', (60, 0, 130), 1.6, (0.75, 0.85, 1.0)),
                       ('rim', (-20, 0, 170), 3.0, (0.8, 0.95, 1.0))]:
    ld = bpy.data.lights.new(n, 'SUN')
    ld.energy = e; ld.color = col
    lo = bpy.data.objects.new(n, ld)
    lo.rotation_euler = [math.radians(a) for a in rot]
    esc.collection.objects.link(lo)
if esc.world is None:
    esc.world = bpy.data.worlds.new('w')
esc.world.use_nodes = True
bg = esc.world.node_tree.nodes.get('Background')
if bg:
    bg.inputs[0].default_value = (0.35, 0.4, 0.48, 1); bg.inputs[1].default_value = 0.6

for motor in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try:
        esc.render.engine = motor
        break
    except TypeError:
        pass
esc.render.film_transparent = True
esc.render.resolution_x = esc.render.resolution_y = 1024
esc.render.image_settings.file_format = 'PNG'
esc.render.image_settings.color_mode = 'RGBA'
esc.view_settings.view_transform = 'Standard'
esc.render.filepath = OUT
bpy.ops.render.render(write_still=True)

# recorte al contorno con un margen
img = bpy.data.images.load(OUT)
W, H = img.size
px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)
ys, xs = np.nonzero(px[..., 3] > 0.02)
m = 24
y0, y1 = max(ys.min() - m, 0), min(ys.max() + m, H - 1)
x0, x1 = max(xs.min() - m, 0), min(xs.max() + m, W - 1)
rec = px[y0:y1 + 1, x0:x1 + 1]
out = bpy.data.images.new('recorte', rec.shape[1], rec.shape[0], alpha=True)
out.pixels[:] = rec.ravel()
out.filepath_raw = OUT
out.file_format = 'PNG'
out.save()
print('[retrato] %s  %dx%d' % (OUT, rec.shape[1], rec.shape[0]))
