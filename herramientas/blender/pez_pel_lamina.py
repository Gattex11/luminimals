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
from mathutils.bvhtree import BVHTree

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
BOLSA = [(0.033, 0.121, 0.672)]   # la bolsa de dentro de la raiz izquierda (la derecha, su espejo)
RADIO_BOLSA = 0.035          # m: caras de la bolsa que se estiran
HUECO_MAX = 6                # aristas: agujeritos de la piel que se cierran junto a la bolsa
QUILLA_SEMILLAS = [(0.008, 0.201, 0.671), (0.014, 0.167, 0.689), (0.02, 0.221, 0.668), (0.014, 0.174, 0.693)]
QUILLA_CAJA = (0.04, 0.09, 0.2, 0.725)    # |x| max, y min, y max, z max donde puede crecer la quilla (m)
QUILLA_ANG = 0.61            # rad (35 grados): no cruza aristas mas vivas que esto
QUILLA_SUBE = 0.04           # m: hasta donde se busca el vientre por encima de la tira
QUILLA_DENTRO = -0.002       # m: la tira queda un pelo por debajo de la panza (la tapa por fuera, sin pelearse con ella)
QUILLA_ANILLOS = 3           # anillos de vertices alrededor por los que se reparte la subida
QUILLA_PASADAS = 150         # pasadas del reparto suave
PASADAS_BORDE = 4          # repaso suave del anillo de alrededor, para que no quede escalon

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
print('[lamina] vertices del pliegue %d (movidos hasta %.1f cm), anillo %d' % (len(dentro), mov * 100, len(anillo)))
toc = {v.index for v in dentro + anillo}

# BOLSA: entre las dos aletas, detras de su raiz, la piel tenia un agujerito y por dentro de cada raiz una bolsa
# honda; desde abajo se veia negro. Se cierra el agujerito y la bolsa se estira igual que el pliegue.
cerca = lambda p: min(min((p - Vector(c)).length, (p - Vector((-c[0], c[1], c[2]))).length) for c in BOLSA) < RADIO_BOLSA * 2
borde = [e for e in bm.edges if e.is_boundary and cerca((e.verts[0].co + e.verts[1].co) / 2)]
tapas = bmesh.ops.holes_fill(bm, edges=borde, sides=HUECO_MAX)['faces']
uvl = bm.loops.layers.uv.active
for f in tapas:                                   # color y material de la piel de al lado
    vec = [l for v in f.verts for l in v.link_loops if l.face not in tapas]
    if vec:
        l0 = min(vec, key=lambda l: (l.face.calc_center_median() - f.calc_center_median()).length)
        for l in f.loops:
            l[uvl].uv = l0[uvl].uv.copy()
        f.material_index = l0.face.material_index
    f.smooth = True
bm.faces.ensure_lookup_table()
bolsa = {f for f in bm.faces if min(min((f.calc_center_median() - Vector(c)).length,
                                         (f.calc_center_median() - Vector((-c[0], c[1], c[2]))).length) for c in BOLSA) < RADIO_BOLSA}
dentro_b = [v for v in {v for f in bolsa for v in f.verts} if all(g in bolsa for g in v.link_faces)]
anillo_b = list({v for f in bolsa for v in f.verts} - set(dentro_b))
antes = {v: v.co.copy() for v in dentro_b}
relajar(dentro_b, PASADAS, 0.5)
relajar(anillo_b + dentro_b, PASADAS_BORDE, 0.3)
mov = max(((v.co - antes[v]).length for v in dentro_b), default=0.0)
print('[lamina] bolsa: agujeros cerrados %d, vertices %d (movidos hasta %.1f cm)' % (len(tapas), len(dentro_b), mov * 100))
toc |= {v.index for v in dentro_b + anillo_b} | {v.index for f in tapas for v in f.verts}

# QUILLA: justo detras de la raiz de las pelvicas, la parte de abajo del vientre (la quilla, por el centro) es una
# segunda capa que cuelga 2-3 cm por debajo de la panza de verdad; por ese hueco se veia el fondo. La quilla se
# reconoce creciendo desde unas caras semilla sin cruzar aristas vivas, y cada vertice suyo que tenga la panza justo
# encima (una cara mirando hacia abajo a menos de QUILLA_SUBE) sube hasta ella; sus vecinos suben con suavidad
# para que no queden escalones. Solo la parte de delante (hasta y = 0.2): mas atras la quilla ya es el vientre.
bm.faces.ensure_lookup_table(); bm.verts.index_update(); bm.verts.ensure_lookup_table()
kdq = KDTree(len(bm.faces))
for f in bm.faces:
    kdq.insert(f.calc_center_median(), f.index)
kdq.balance()
dentro_caja = lambda c: abs(c.x) < QUILLA_CAJA[0] and QUILLA_CAJA[1] < c.y < QUILLA_CAJA[2] and c.z < QUILLA_CAJA[3]
tira = set()
for c in QUILLA_SEMILLAS:
    _, i, d = kdq.find(Vector(c))
    if d < 0.005:
        tira.add(i)
pila = list(tira)
while pila:
    f = bm.faces[pila.pop()]
    for e in f.edges:
        for g in e.link_faces:
            if g.index not in tira and dentro_caja(g.calc_center_median()) and f.normal.angle(g.normal, 0) < QUILLA_ANG:
                tira.add(g.index); pila.append(g.index)
bv = BVHTree.FromPolygons([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces if f.index not in tira])
resto_n = [f.normal.z for f in bm.faces if f.index not in tira]
vq = {v for i in tira for v in bm.faces[i].verts}
fijo = {}                                         # vertice -> cuanto sube (los que tienen la panza encima)
for v in vq:
    o = v.co + Vector((0, 0, 0.001)); sube = 0.0
    while True:
        hit = bv.ray_cast(o, Vector((0, 0, 1)), QUILLA_SUBE - sube)
        if hit[0] is None:
            break
        if resto_n[hit[2]] < -0.3:                    # la panza (mira hacia abajo): aqui se pega
            fijo[v] = hit[0].z + QUILLA_DENTRO - v.co.z
            break
        sube = hit[0].z - v.co.z; o = hit[0] + Vector((0, 0, 0.001))
# la subida se reparte con suavidad por toda la zona (los de fuera no suben), sin escalones entre vecinos
zona = set(vq)
for _ in range(QUILLA_ANILLOS):
    zona |= {e.other_vert(v) for v in list(zona) for e in v.link_edges}
dz = {v: fijo.get(v, 0.0) for v in zona}
libres = [v for v in zona if v not in fijo and all(e.other_vert(v) in zona for e in v.link_edges)]
for _ in range(QUILLA_PASADAS):
    dz.update({v: sum(dz[e.other_vert(v)] for e in v.link_edges) / len(v.link_edges) for v in libres})
for v, d in dz.items():
    if d > 1e-5:
        v.co.z += d; toc.add(v.index)
print('[lamina] quilla: %d caras, %d vertices con la panza encima (sube hasta %.1f cm), zona %d' %
      (len(tira), len(fijo), max(fijo.values(), default=0) * 100, len(zona)))
bm.to_mesh(me); me.update()
if me.has_custom_normals:                         # normales propias de la malla: en la zona tocada, las suaves
    cn = [l.vector.copy() for l in me.corner_normals]
    for l in me.loops:
        if l.vertex_index in toc:
            cn[l.index] = me.vertices[l.vertex_index].normal.copy()
    me.normals_split_custom_set(cn)

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if args:
    bpy.ops.wm.save_as_mainfile(filepath=args[0])
else:
    bpy.ops.wm.save_mainfile()
