"""Empuja SUTILMENTE hacia fuera el fondo de la cuenca del ojo (para que el ojo no quede
metido hacia dentro). Va despues de ojos_planos.py y antes de ojos_material.py.

Uso: blender --background <archivo.blend> --python ojos_empujar.py -- [cantidad]
"""
import bpy, sys, math
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
EMPUJE = float(args[0]) if args else 0.018     # unidades del objeto (el ojo mide ~0.18)
R = 0.11                                         # radio de la zona que se mueve

ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.type == 'ARMATURE')
me = ob.data


def ss(a, b, t):
    t = min(max((t - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


n_mov = 0
for e in ob['ojos_planos']:
    c = Vector(e[0:3]); ax = Vector(e[3:6])
    for v in me.vertices:
        d = v.co - c
        prof = d.dot(ax)
        lat = (d - ax * prof).length
        if lat > R or abs(prof) > 0.09:
            continue
        w = ss(R, R * 0.35, lat) * ss(0.2, 0.85, v.normal.dot(ax))   # el fondo se mueve, la ceja no
        if w > 0:
            v.co += ax * EMPUJE * w
            n_mov += 1
me.update()
bpy.ops.wm.save_mainfile()
print('[ojos_empujar] vertices movidos:', n_mov)
