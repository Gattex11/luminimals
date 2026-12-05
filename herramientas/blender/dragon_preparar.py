"""Prepara el dragon verde (Tripo, ya enderezado y simetrico) para nuestro pipeline:
escala a 2.5 unidades de largo, nombre fijo, sin camara/luz.
Uso: blender --background <copia.blend> --python dragon_preparar.py
"""
import bpy
from mathutils import Matrix
ob = next(o for o in bpy.data.objects if o.type == 'MESH')
for o in list(bpy.data.objects):
    if o.type in ('CAMERA', 'LIGHT'):
        bpy.data.objects.remove(o, do_unlink=True)
me = ob.data
ys = [v.co.y for v in me.vertices]
s = 2.5 / (max(ys) - min(ys))
me.transform(Matrix.Scale(s, 4))
zmin = min(v.co.z for v in me.vertices)
me.transform(Matrix.Translation((0, 0, -zmin)))
ob.name = me.name = "DragonVerde_F1"
ob['boca'] = [-0.88, 0.38, 0.80]      # zona de dientes (anim_aplicar no la toca)
bpy.ops.wm.save_mainfile()
print('[dragon] escala', s, 'verts', len(me.vertices))
