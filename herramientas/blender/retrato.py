"""Retrato para la ficha del bestiario: render con fondo transparente, de 3/4, recortado a la silueta.

Uso: blender --background criatura.blend --python retrato.py -- <malla> <armature> <accion> <fotograma> <salida.png> [giro_grados]
  (no guarda el .blend: luces y camara solo existen durante el render)
"""
import bpy, sys, math
from mathutils import Vector, Euler

args = sys.argv[sys.argv.index('--') + 1:]
MALLA, ARM, ACCION, FOTO, SALIDA = args[:5]
GIRO = math.radians(float(args[5])) if len(args) > 5 else math.radians(-35.0)

scn = bpy.context.scene
ob = bpy.data.objects[MALLA]
arm = bpy.data.objects[ARM]
arm.animation_data.action = bpy.data.actions[ACCION]
scn.frame_set(int(FOTO))
for o in [o for o in scn.objects if o.type in ('CAMERA', 'LIGHT')]:
    bpy.data.objects.remove(o, do_unlink=True)

scn.render.engine = 'BLENDER_EEVEE'
scn.render.film_transparent = True
scn.render.resolution_x = scn.render.resolution_y = 1100
scn.render.image_settings.file_format = 'PNG'
scn.render.image_settings.color_mode = 'RGBA'
scn.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new('retrato')
scn.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.35, 0.4, 0.5, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = 0.6

# caja de la malla deformada: la camara la encuadra entera
dg = bpy.context.evaluated_depsgraph_get()
me = ob.evaluated_get(dg).to_mesh()
pts = [ob.matrix_world @ v.co for v in me.vertices]
ob.evaluated_get(dg).to_mesh_clear()
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
centro = (lo + hi) / 2
radio = (hi - lo).length / 2


def luz(nombre, tipo, energia, rot, color=(1, 1, 1)):
    ld = bpy.data.lights.new(nombre, tipo)
    ld.energy = energia
    ld.color = color
    o = bpy.data.objects.new(nombre, ld)
    scn.collection.objects.link(o)
    o.rotation_euler = Euler([math.radians(a) for a in rot])
    return o


# clave calida desde delante-arriba, relleno frio y contraluz para recortar la silueta
luz('clave', 'SUN', 3.2, (50, 0, GIRO * 180 / math.pi - 30), (1.0, 0.95, 0.88))
luz('relleno', 'SUN', 1.1, (70, 0, GIRO * 180 / math.pi + 70), (0.75, 0.85, 1.0))
luz('contra', 'SUN', 2.5, (-60, 0, GIRO * 180 / math.pi + 10), (0.85, 0.9, 1.0))

cd = bpy.data.cameras.new('cam')
cd.lens = 70
cam = bpy.data.objects.new('cam', cd)
scn.collection.objects.link(cam)
scn.camera = cam
d = Vector((math.sin(GIRO), -math.cos(GIRO), 0.42)).normalized()     # el modelo mira a -Y
cam.location = centro + d * radio * 3.4
cam.rotation_euler = (centro - cam.location).to_track_quat('-Z', 'Y').to_euler()
scn.render.filepath = SALIDA
bpy.ops.render.render(write_still=True)

# recorte a la silueta (con un margen)
img = bpy.data.images.load(SALIDA)
W, H = img.size
px = list(img.pixels)
xs, ys = [], []
for y in range(H):
    fila = y * W * 4
    for x in range(W):
        if px[fila + x * 4 + 3] > 0.02:
            xs.append(x)
            ys.append(y)
m = 12
x0, x1 = max(min(xs) - m, 0), min(max(xs) + m, W - 1)
y0, y1 = max(min(ys) - m, 0), min(max(ys) + m, H - 1)
nw, nh = x1 - x0 + 1, y1 - y0 + 1
out = bpy.data.images.new('recorte', nw, nh, alpha=True)
nuevo = [0.0] * (nw * nh * 4)
for y in range(nh):
    a = ((y + y0) * W + x0) * 4
    nuevo[y * nw * 4:(y + 1) * nw * 4] = px[a:a + nw * 4]
out.pixels = nuevo
out.filepath_raw = SALIDA
out.file_format = 'PNG'
out.save()
print('[retrato]', SALIDA, nw, 'x', nh)
