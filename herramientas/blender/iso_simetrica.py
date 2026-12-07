"""(ISOPOD PUP) Cuerpo y textura COMPLETAMENTE simetricos.

El modelo de Tripo era casi simetrico (90 % de los vertices a menos de 1 mm de su espejo, el peor a 12 mm),
pero los dos lados estaban pintados por separado: el ojo del lado +X tenia una mancha roja en el iris y el
contorno del parpado mas irregular. Se conserva el lado -X (el izquierdo mirandolo de frente), el mas limpio:
  1. se aplica la transformacion del objeto (la malla queda en espacio mundo: Z arriba, mira a -Y)
  2. se corta por x = 0, se borra el lado +X y se sustituye por el ESPEJO del lado -X con las MISMAS UV: cada
     punto del lado nuevo lee el mismo texel que su gemelo, asi que la textura (color, rugosidad, metalico y
     relieve) queda simetrica por construccion, sin repintar nada
  3. se suelda la costura del centro y se comprueba que cada vertice tiene su espejo exacto
El objeto pasa a llamarse 'Iso' (los demas scripts del isopodo lo buscan por ese nombre).
Uso: blender --background <isopod.blend> --python iso_simetrica.py
"""
import bpy
import bmesh
from mathutils import Vector
from mathutils.kdtree import KDTree

CONSERVA = -1          # lado que se conserva: -1 -> x < 0

ob = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]
ob.name = 'Iso'
ob.data.name = 'Iso'
me = ob.data
me.transform(ob.matrix_world)
ob.matrix_world.identity()

bm = bmesh.new()
bm.from_mesh(me)
antes = len(bm.verts)
bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0),
                       plane_no=(1, 0, 0), dist=1e-5)
for v in bm.verts:
    if abs(v.co.x) < 1e-5:
        v.co.x = 0.0
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x * CONSERVA < -1e-5], context='VERTS')

dup = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])
nuevos = [e for e in dup['geom'] if isinstance(e, bmesh.types.BMVert)]
caras = [e for e in dup['geom'] if isinstance(e, bmesh.types.BMFace)]
bmesh.ops.scale(bm, vec=(-1, 1, 1), verts=nuevos)
bmesh.ops.reverse_faces(bm, faces=caras)
bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v.co.x == 0.0], dist=1e-5)
bm.normal_update()
bm.to_mesh(me)
bm.free()
me.update()

kd = KDTree(len(me.vertices))
for v in me.vertices:
    kd.insert(v.co, v.index)
kd.balance()
peor = max(kd.find(Vector((-v.co.x, v.co.y, v.co.z)))[2] for v in me.vertices)
print('[iso_simetrica] %d -> %d vertices; asimetria maxima %.2g m' % (antes, len(me.vertices), peor))
assert peor < 1e-5
bpy.ops.wm.save_mainfile()
