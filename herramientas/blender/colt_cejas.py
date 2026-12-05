"""Rig de CEJAS para el LIGHTDROG COLT (copia de perro_cejas): dos huesos (brow.L / brow.R) hijos de 'head' sobre el
arco de cada ojo, con pesos suaves sacados del hueso de la cabeza. Asi la ceja sube (susto),
baja y se frunce (enfado/carga). Va despues del rig y antes de anim_aplicar.
Uso: blender --background <archivo.blend> --python perro_cejas.py
"""
import bpy
from mathutils import Vector
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm)
me = ob.data
# el Colt no tiene material de ojo propio: centros de los ojos medidos en las vistas ortograficas
centros = {}
for s_, sx in (('L', 1), ('R', -1)):
    c = Vector((0.055 * sx, -0.88, 0.50))
    centros[s_] = (c, c + Vector((0, 0.01, 0.05)))           # ojo, ceja (encima, algo atras)
def ss(a, b, t):
    t = min(max((t - a) / (b - a), 0.0), 1.0); return t * t * (3 - 2 * t)
bpy.context.view_layer.objects.active = arm
for o in bpy.context.selected_objects: o.select_set(False)
arm.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
eb = arm.data.edit_bones
for s, (c, b) in centros.items():
    n = f'brow.{s}'
    bone = eb.get(n) or eb.new(n)
    bone.head = b
    bone.tail = b + Vector((0, -0.10, 0))                     # apunta hacia delante
    bone.roll = 0.0
    bone.parent = eb['head']
    bone.use_deform = True
bpy.ops.object.mode_set(mode='OBJECT')
gh = ob.vertex_groups['head']
for s, (c, b) in centros.items():
    g = ob.vertex_groups.get(f'brow.{s}') or ob.vertex_groups.new(name=f'brow.{s}')
    n_ = 0
    for v in me.vertices:
        if (v.co.x > 0) != (s == 'L'):
            continue
        d = (v.co - b).length
        w = ss(0.07, 0.022, d) * ss(c.z + 0.005, c.z + 0.045, v.co.z)   # solo por encima del ojo
        if w <= 0.01:
            continue
        try:
            wh = gh.weight(v.index)
        except RuntimeError:
            continue
        g.add([v.index], wh * w, 'REPLACE')
        gh.add([v.index], wh * (1 - w), 'REPLACE')
        n_ += 1
    print('[cejas]', s, 'ojo %.3f %.3f %.3f' % tuple(c), 'vertices', n_)
bpy.ops.wm.save_mainfile()
