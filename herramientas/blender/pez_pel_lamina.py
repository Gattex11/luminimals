"""(SKYLANCE COLT) Alisa la lamina extra de la raiz de cada aleta pelvica: un pliegue claro y con punta que
asomaba entre el cuerpo y la aleta. No es una pieza suelta sino un pliegue de la MISMA piel (todas sus caras
estan unidas al resto), asi que no se borra (abriria un hueco en el cuerpo): sus vertices de dentro se relajan
hacia la superficie que los rodea, con el borde del parche fijo. La piel sigue cerrada, con su textura y sus pesos.

El pliegue se reconoce por los centros de sus caras en la aleta izquierda (x > 0), medidos en colt_pez_anim.blend;
la derecha es su espejo.
Va despues de pez_pel_limpia.py y antes de pez_anim.py:
  blender --background colt_pez_anim.blend --python pez_pel_lamina.py [-- <salida.blend>]
"""
import bpy, bmesh, sys
from mathutils import Vector
from mathutils.kdtree import KDTree

TOL = 0.002                  # m: tolerancia al buscar cada cara por su centro
CENTROS = [
    (0.0305, 0.1256, 0.707), (0.0529, 0.1052, 0.7279), (0.0432, 0.0904, 0.723), (0.0292, 0.0934, 0.73),
    (0.0459, 0.1287, 0.7129), (0.0492, 0.1207, 0.7314), (0.0223, 0.1224, 0.7141), (0.023, 0.1171, 0.71),
    (0.0143, 0.1114, 0.7317), (0.0234, 0.0988, 0.7299), (0.0398, 0.0824, 0.7302), (0.086, 0.0684, 0.7297),
    (0.0496, 0.0897, 0.7324), (0.0404, 0.0878, 0.7292), (0.0204, 0.1119, 0.7327), (0.0195, 0.1031, 0.73),
    (0.035, 0.1056, 0.7314), (0.0569, 0.1046, 0.7302), (0.0567, 0.0919, 0.7327), (0.0533, 0.0904, 0.7332),
    (0.0304, 0.0807, 0.7344), (0.0181, 0.1296, 0.722),
]
PASADAS = 80                 # relajacion del pliegue (borde fijo): hasta quedar como una membrana tensa
CRECER = 1                   # anillos de caras que se anaden alrededor del pliegue
PASADAS_BORDE = 4            # repaso suave del anillo de alrededor, para que no quede escalon

ob = bpy.data.objects['Pez']; me = ob.data
bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
kd = KDTree(len(bm.faces))
for f in bm.faces:
    kd.insert(f.calc_center_median(), f.index)
kd.balance()
pliegue = set()
for c in CENTROS:
    for p in (Vector(c), Vector((-c[0], c[1], c[2]))):
        _, i, d = kd.find(p)
        if d < TOL:
            pliegue.add(i)
print('[lamina] caras encontradas %d de %d' % (len(pliegue), 2 * len(CENTROS)))
for _ in range(CRECER):                             # mas un anillo de caras: los restos del pliegue que no se ven de frente
    pliegue |= {g.index for i in list(pliegue) for v in bm.faces[i].verts for g in v.link_faces}
caras = [bm.faces[i] for i in pliegue]
dentro = [v for v in {v for f in caras for v in f.verts} if all(g.index in pliegue for g in v.link_faces)]
anillo = list({v for f in caras for v in f.verts} - set(dentro))


def relajar(verts, pasadas, k):
    for _ in range(pasadas):
        nuevo = {v: sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges) for v in verts}
        for v, p in nuevo.items():
            v.co = v.co.lerp(p, k)


antes = {v: v.co.copy() for v in dentro}
relajar(dentro, PASADAS, 0.5)                     # el pliegue se estira hasta su borde
relajar(anillo + dentro, PASADAS_BORDE, 0.3)      # y la union con la piel de alrededor, suave
mov = max(((v.co - antes[v]).length for v in dentro), default=0.0)
toc = {v.index for v in dentro + anillo}
bm.to_mesh(me); me.update()
if me.has_custom_normals:                         # normales propias de la malla: en la zona tocada, las suaves
    cn = [l.vector.copy() for l in me.corner_normals]
    for l in me.loops:
        if l.vertex_index in toc:
            cn[l.index] = me.vertices[l.vertex_index].normal.copy()
    me.normals_split_custom_set(cn)
print('[lamina] vertices del pliegue %d (movidos hasta %.1f cm), anillo %d' % (len(dentro), mov * 100, len(anillo)))

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if args:
    bpy.ops.wm.save_as_mainfile(filepath=args[0])
else:
    bpy.ops.wm.save_mainfile()
