# Paso 1 del retoque de ojos del LIGHTDROG OSCURO (se ejecuta en Blender):
#   blender --background --python ojos_lightdrog_oscuro_expuesto.py -- <lightdrog_dark.glb> <salida.json> 0.09 0.06 0.35
# Busca las caras alrededor de los ojos que quedan EXPUESTAS fuera de la cuenca (rayos por el hemisferio de la
# normal: si casi todos escapan sin tocar hueso cerca, la cara esta por fuera) y guarda sus poligonos en UV.
# Argumentos: radio alrededor del ojo, distancia de los rayos, fraccion de choques por debajo de la cual esta fuera.
import bpy, sys, math, random
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import json
args = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=args[0])
m = max([o for o in bpy.data.objects if o.type == 'MESH'], key=lambda o: len(o.data.vertices))
[o for o in bpy.data.objects if o.type == 'ARMATURE'][0].data.pose_position = 'REST'
dg = bpy.context.evaluated_depsgraph_get()
me = m.data; mw = m.matrix_world
bvh = BVHTree.FromObject(m.evaluated_get(dg), dg)
uv = me.uv_layers.active.data
random.seed(1)
dirs = []
while len(dirs) < 48:
    v = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))
    if 0.1 < v.length <= 1: dirs.append(v.normalized())
W = 2048
polys = []
ojos = [Vector((0.088 * s, -0.984, 0.623)) for s in (1, -1)]
n_exp = n_tot = 0
for p in me.polygons:
    c = mw @ p.center
    if min((c - o).length for o in ojos) > float(args[2]):
        continue
    n_tot += 1
    nrm = p.normal
    hits = tot = 0
    for d in dirs:
        if d.dot(nrm) <= 0.05: continue
        tot += 1
        h = bvh.ray_cast(p.center + nrm * 1e-4, d, float(args[3]))
        if h[0] is not None: hits += 1
    if tot and hits / tot < float(args[4]):          # casi todo cielo abierto: por fuera de la cuenca
        n_exp += 1
        pts = [(uv[li].uv[0] * W, (1 - uv[li].uv[1]) * W) for li in p.loop_indices]
        polys.append(pts)
json.dump(polys, open(args[1], 'w'))
print('[exp] caras', n_tot, 'expuestas', n_exp)
