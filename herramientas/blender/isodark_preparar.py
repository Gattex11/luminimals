"""(ISOPOD OSCURO) Coloca el modelo como los otros isopodos y lo deja SIMETRICO de verdad.

El modelo de Tripo (un ciempies-escorpion de armadura azul con rayas amarillas, dos pinzas delante, un cuerno
en la cabeza y un hacha doble en la punta de la cola) venia mirando a +X, de 1 m de largo, y casi simetrico
(6.6 mm de media al espejo), pero cada lado pintado por separado. Pasos:
  1. se aplica la transformacion, se gira -90 grados en Z (cabeza hacia -Y) y se escala a 1.25 m de largo,
     el mismo que el Isopod Max
  2. el hacha de la cola esta desplazada 1.3 cm hacia +X: la cola (y > CORTE) se centra en x = 0, con un
     fundido para no doblar el cuerpo de golpe
  3. se corta por x = 0 y el lado -X se sustituye por el espejo del +X (el de la cara y el ojo mas nitidos)
     con las MISMAS UV: la textura queda simetrica sin repintar nada (como iso_simetrica.py)
  4. se apoya en el suelo y se centra en Y; la textura de color se empaqueta en el .blend
Uso: blender --background <copia.blend> --python isodark_preparar.py -- <salida.blend>
"""
import bpy, bmesh, sys, math
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

SALIDA = sys.argv[sys.argv.index('--') + 1]
LARGO = 1.25                 # m, como el Isopod Max
CORTE = (0.20, 0.26)         # m (antes de escalar): de aqui hacia atras solo hay cola y hacha
DESVIO_COLA = 0.0132         # m: el centro del hacha estaba en x = +1.3 cm
NOMBRE = 'IsoDark'

scn = bpy.context.scene
ob = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
if ob.name not in scn.collection.all_objects:
    scn.collection.objects.link(ob)
ob.name = ob.data.name = NOMBRE
me = ob.data

# 1. colocar
me.transform(Matrix.Rotation(math.radians(-90), 4, 'Z') @ ob.matrix_world)
ob.matrix_world = Matrix.Identity(4)
co = np.array([v.co[:] for v in me.vertices])
me.transform(Matrix.Translation((-(co[:, 0].min() + co[:, 0].max()) / 2, 0, 0)))

# 2. la cola al centro
for v in me.vertices:
    k = min(1.0, max(0.0, (v.co.y - CORTE[0]) / (CORTE[1] - CORTE[0])))
    v.co.x -= DESVIO_COLA * k * k * (3 - 2 * k)

# 3. espejo del lado +X
bm = bmesh.new(); bm.from_mesh(me)
antes = len(bm.verts)
bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(1, 0, 0), dist=1e-5)
for v in bm.verts:
    if abs(v.co.x) < 1e-5:
        v.co.x = 0.0
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < -1e-5], context='VERTS')
dup = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])
nuevos = [e for e in dup['geom'] if isinstance(e, bmesh.types.BMVert)]
bmesh.ops.scale(bm, vec=(-1, 1, 1), verts=nuevos)
bmesh.ops.reverse_faces(bm, faces=[e for e in dup['geom'] if isinstance(e, bmesh.types.BMFace)])
bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v.co.x == 0.0], dist=1e-5)
bm.normal_update(); bm.to_mesh(me); bm.free()

# 4. escala, suelo y centro
co = np.array([v.co[:] for v in me.vertices])
s = LARGO / (co[:, 1].max() - co[:, 1].min())
me.transform(Matrix.Scale(s, 4))
co *= s
me.transform(Matrix.Translation((0, -(co[:, 1].max() + co[:, 1].min()) / 2, -co[:, 2].min())))
me.update()

co = np.array([v.co[:] for v in me.vertices])
kd = KDTree(len(co))
for i, c in enumerate(co):
    kd.insert(c, i)
kd.balance()
peor = max(kd.find((-c[0], c[1], c[2]))[2] for c in co)
print('[isodark] %d -> %d vertices · tamano x %.3f y %.3f z %.3f · asimetria maxima %.2g m'
      % (antes, len(co), *(co.max(0) - co.min(0)), peor))
assert peor < 1e-5
for img in bpy.data.images:
    if img.size[0] and not img.packed_file:
        img.pack()
bpy.ops.wm.save_as_mainfile(filepath=SALIDA)
