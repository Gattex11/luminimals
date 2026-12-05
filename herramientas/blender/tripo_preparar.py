"""Prepara el modelo de Tripo (copia en MAIN) para nuestro pipeline:
quita el rig de Auto-Rig Pro, deja la malla en reposo y espacio mundo,
la orienta (Z arriba, mirando a -Y), la escala x2.5 y la apoya en el suelo.
Uso: blender --background <copia.blend> --python tripo_preparar.py -- <salida.json>
"""
import bpy, math, sys, json
from mathutils import Matrix, Vector

out_json = sys.argv[sys.argv.index('--') + 1]
ob = bpy.data.objects['tripo_node_0351e317']
mw = ob.matrix_world.copy()
ob.modifiers.clear()
ob.parent = None
ob.data.transform(mw)
ob.matrix_world = Matrix.Identity(4)
ob.vertex_groups.clear()
for o in list(bpy.data.objects):
    if o.name in ('rig', 'char_grp', 'cs_grp') or o.name.startswith('cs_'):
        bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    if c.name in ('character1_cs', 'character1_rig'):
        bpy.data.collections.remove(c)
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)
for arm in list(bpy.data.armatures):
    if arm.users == 0:
        bpy.data.armatures.remove(arm)


def bbox():
    vs = [v.co for v in ob.data.vertices]
    return (Vector([min(v[i] for v in vs) for i in range(3)]),
            Vector([max(v[i] for v in vs) for i in range(3)]), vs)


mn, mx, vs = bbox()


def mean_z(sel):
    pts = [v for v in vs if sel(v)]
    return sum(p.z for p in pts) / max(len(pts), 1)


# la cabeza es el extremo del eje largo con mas altura media
long_x = (mx.x - mn.x) >= (mx.y - mn.y)
if long_x:
    head_plus = mean_z(lambda v: v.x > mx.x - 0.15) > mean_z(lambda v: v.x < mn.x + 0.15)
    rotz = -math.pi / 2 if head_plus else math.pi / 2       # +X -> -Y  /  -X -> -Y
else:
    head_plus = mean_z(lambda v: v.y > mx.y - 0.15) > mean_z(lambda v: v.y < mn.y + 0.15)
    rotz = math.pi if head_plus else 0.0
ob.data.transform(Matrix.Rotation(rotz, 4, 'Z'))
ob.data.transform(Matrix.Scale(2.5, 4))
mn, mx, vs = bbox()
ob.data.transform(Matrix.Translation((-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z)))
ob.name = "DinoElectrico_F1"
ob.data.name = "DinoElectrico_F1"
mn, mx, vs = bbox()
bpy.ops.wm.save_mainfile()
json.dump({'eje_largo_x': long_x, 'cabeza_en_positivo': head_plus, 'rotz_grados': math.degrees(rotz),
           'bbox': [[round(x, 3) for x in mn], [round(x, 3) for x in mx]],
           'objetos': [o.name for o in bpy.data.objects], 'verts': len(vs)},
          open(out_json, 'w'), indent=1)
