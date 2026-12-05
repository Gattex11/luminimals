"""Hace SIMETRICA la forma de las patas (dedos y garras): cada vertice de los
pies del lado x<0 se pega a la superficie espejada del lado x>0.
La topologia no cambia (pesos y rig siguen valiendo); solo se mueven vertices.

Uso: blender --background <archivo.blend> --python pies_simetricos.py -- [z_max]
"""
import bpy, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ZMAX = float(args[0]) if args else 0.24     # altura hasta donde llega "el pie"
ZFUNDIDO = 0.06                              # transicion suave hacia arriba
MAXD = 0.10

ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.type == 'ARMATURE')
me = ob.data
V = [v.co.copy() for v in me.vertices]
# superficie del lado x>0 reflejada (caras con el orden invertido para que las normales cuadren)
caras = [list(p.vertices) for p in me.polygons if all(V[i].x > -0.02 for i in p.vertices)]
espejo = BVHTree.FromPolygons([Vector((-v.x, v.y, v.z)) for v in V], [c[::-1] for c in caras])

movidos = 0
for v in me.vertices:
    c = v.co
    if c.x > -0.05 or c.z > ZMAX + ZFUNDIDO:
        continue
    hit = espejo.find_nearest(c)
    if hit[0] is None or hit[3] > MAXD:
        continue
    w = 1.0 if c.z <= ZMAX else 1 - (c.z - ZMAX) / ZFUNDIDO
    v.co = c.lerp(hit[0], w)
    movidos += 1
me.update()
bpy.ops.wm.save_mainfile()
print('[pies] vertices ajustados:', movidos)
