"""Prepara el perro-dragon (Tripo, simetrico, ojos con material propio) para el pipeline:
escala a 2.5 de largo, apoyado en el suelo, nombre fijo, sin camara/luz.
Uso: blender --background <copia.blend> --python perro_preparar.py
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
me.transform(Matrix.Translation((0, 0, -min(v.co.z for v in me.vertices))))
ob.name = me.name = "PerroDragon_F1"
ob['boca'] = [-0.95, 0.25, 0.85]      # zona de dientes para anim_aplicar
ob['escala_prep'] = s
bpy.ops.wm.save_mainfile()
print('[perro] escala', s, 'verts', len(me.vertices))
