"""Exporta el .glb de una criatura YA animada (sin volver a hornear animaciones ni pesos): para cuando
solo cambia la textura. Uso: blender --background <rig.blend> --python exportar_glb.py -- <salida.glb>"""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fase1_pulir as P
out = sys.argv[sys.argv.index('--') + 1]
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
mesh = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm)
arm.animation_data.action = bpy.data.actions.get('idle') or arm.animation_data.action
bpy.context.scene.frame_set(1)
P.export(arm, mesh, out)
print('[exportar] ok', out)
