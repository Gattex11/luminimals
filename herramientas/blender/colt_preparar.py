"""Prepara el LIGHTDROG COLT (Tripo, simetrico, escamas redefinidas) para el pipeline del Pup:
escala x2 (el cuerpo queda a la misma altura que el Pup -> las animaciones de anim_v2 valen tal cual),
apoyado en el suelo, mira a -Y, nombre fijo, sin camara/luz, texturas con nombre estandar.
Uso: blender --background <copia.blend> --python colt_preparar.py
"""
import bpy
from mathutils import Matrix
ob = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
for o in list(bpy.data.objects):
    if o.type in ('CAMERA', 'LIGHT'):
        bpy.data.objects.remove(o, do_unlink=True)
me = ob.data
s = 2.0
me.transform(Matrix.Scale(s, 4))
me.transform(Matrix.Translation((0, 0, -min(v.co.z for v in me.vertices))))
ob.name = me.name = "LightdrogColt"
mat = ob.active_material
mat.name = "colt_piel"
img = next(n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image)
img.name = "LightdrogColt_albedo"
ob['boca'] = [-0.70, 0.28, 0.58]          # zona de dientes (y_max, z_min, z_max) para anim_aplicar
ob['dientes_encia'] = True                # cada diente rigido al hueso de su encia (cabeza / mandibula)
ob['escala_prep'] = s
bpy.ops.wm.save_mainfile()
print('[colt] escala', s, 'verts', len(me.vertices))
