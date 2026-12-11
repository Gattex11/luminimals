"""Prepara el LIGHTDROG OSCURO (Tripo, mira a +X) para el pipeline del Max:
lo gira para que mire a -Y, escala x2 (misma altura que el Max -> las animaciones de anim_v2 valen tal cual),
apoyado en el suelo, nombre fijo, sin camara/luz, texturas con nombre estandar.
Uso: blender --background <copia.blend> --python dark_preparar.py
"""
import bpy, math
from mathutils import Matrix
ob = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
for o in list(bpy.data.objects):
    if o.type in ('CAMERA', 'LIGHT'):
        bpy.data.objects.remove(o, do_unlink=True)
me = ob.data
me.transform(ob.matrix_world)
ob.matrix_world = Matrix.Identity(4)
me.transform(Matrix.Rotation(math.radians(-90), 4, 'Z'))      # +X (morro) -> -Y
s = 2.0
me.transform(Matrix.Scale(s, 4))
xs = [v.co.x for v in me.vertices]
me.transform(Matrix.Translation((-(min(xs) + max(xs)) / 2, 0, -min(v.co.z for v in me.vertices))))
ob.name = me.name = "LightdrogDark"
mat = ob.active_material
mat.name = "dark_piel"
for n in mat.node_tree.nodes:
    if n.type == 'TEX_IMAGE' and n.image:
        for l in n.outputs['Color'].links:
            if l.to_socket.name == 'Base Color':
                n.image.name = "LightdrogDark_albedo"
ob['escala_prep'] = s
bpy.ops.wm.save_mainfile()
print('[dark] escala', s, 'verts', len(me.vertices), 'dims', tuple(round(d, 3) for d in ob.dimensions))
