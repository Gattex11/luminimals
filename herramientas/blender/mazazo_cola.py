"""Anade (o rehace) la animacion 'ataque_mazazo' a un rig ya terminado (Lightdrog Max / Oscuro) y exporta su .glb.
Sin rehacer el resto del pipeline: las demas animaciones y la malla se quedan como estan.
Uso: blender --background <copia del .blend final> --python mazazo_cola.py -- <salida.glb> <dir_renders>
"""
import bpy, sys, os, math, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim_v2, fase1_pulir as P
importlib.reload(anim_v2)

glb_out, render_dir = sys.argv[sys.argv.index('--') + 1:][:2]
scn = bpy.context.scene
scn.render.fps = 25
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
mesh = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm)
arm['ataque_cola'] = True
idle = bpy.data.actions.get('idle')
rig = anim_v2.Rig(arm)
act = anim_v2.ataque_mazazo(rig)
if arm.get('cola_suelo'):
    print('[mazazo] cola levantada del suelo en %d pasos' % anim_v2._cola_sobre_suelo(rig, act))

# fotogramas de control, de lado
scn.render.engine = 'BLENDER_WORKBENCH'
scn.display.shading.light = 'STUDIO'
scn.display.shading.color_type = 'TEXTURE'
scn.render.resolution_x, scn.render.resolution_y = 640, 420
cd = bpy.data.cameras.new("CamCheck")
cam = bpy.data.objects.new("CamCheck", cd)
scn.collection.objects.link(cam)
scn.camera = cam
from mathutils import Vector
bb = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
ctr = sum(bb, Vector()) / 8.0
largo = max((a - b).length for a in bb for b in bb)
cam.location = ctr + Vector((largo * 1.5, 0.0, largo * 0.25))
cam.rotation_euler = (math.radians(80), 0, math.radians(90))
cd.lens = 40
os.makedirs(render_dir, exist_ok=True)
for fr in (1, 12, 26, 29, 31, 34, 45, 70):
    scn.frame_set(fr)
    scn.render.filepath = os.path.join(render_dir, 'mazazo_%02d.png' % fr)
    bpy.ops.render.render(write_still=True)
bpy.data.objects.remove(cam, do_unlink=True)
arm.animation_data.action = idle
scn.frame_set(1)
P.export(arm, mesh, glb_out)
bpy.ops.wm.save_mainfile()
print('[mazazo] ok', sorted(a.name for a in bpy.data.actions))
