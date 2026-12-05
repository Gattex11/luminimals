"""Renders de control del cuello y exportacion .glb.
Uso: blender --background <archivo.blend> --python revisar_cuello.py -- <salida.glb> <dir_renders>
"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fase1_pulir as P

glb_out, rdir = sys.argv[sys.argv.index('--') + 1:][:2]
scn = bpy.context.scene
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm)
scn.render.engine = 'BLENDER_WORKBENCH'
scn.display.shading.light = 'STUDIO'
scn.display.shading.color_type = 'TEXTURE'
scn.render.resolution_x, scn.render.resolution_y = 640, 420
cd = bpy.data.cameras.new("CamCheck")
cam = bpy.data.objects.new("CamCheck", cd)
scn.collection.objects.link(cam)
scn.camera = cam
cd.lens = 45
arm.animation_data.action = bpy.data.actions.get('idle')
scn.frame_set(1)
for name, loc, rot in (('lado', (1.9, -0.9, 0.95), (math.radians(82), 0, math.radians(80))),
                       ('frente', (0.9, -2.4, 0.9), (math.radians(84), 0, math.radians(20))),
                       ('arriba', (0.6, -1.2, 2.2), (math.radians(35), 0, math.radians(25)))):
    cam.location = loc
    cam.rotation_euler = rot
    scn.render.filepath = os.path.join(rdir, f'cuello_{name}.png')
    bpy.ops.render.render(write_still=True)
from mathutils import Vector
for name, loc, tgt in (('nuca', (0.35, 0.6, 1.9), (0, -0.6, 0.85)), ('nuca2', (-0.9, 0.2, 1.7), (0, -0.6, 0.85))):
    cam.location = loc
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scn.render.filepath = os.path.join(rdir, f'cuello_{name}.png')
    bpy.ops.render.render(write_still=True)
bpy.data.objects.remove(cam, do_unlink=True)
P.export(arm, ob, glb_out)
print('[cuello] ok')
