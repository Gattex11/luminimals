"""(SKYLANCE COLT) Quita la piececita suelta de la raiz de cada aleta pelvica: una lamina con dos puntas que
asomaba entre el cuerpo y la aleta (restos de cuando se separaron las dos pelvicas). Se borra en las dos
aletas, se cierra el hueco y las caras nuevas toman el color y el sombreado suave de la piel de al lado.

La pieza se reconoce por los centros de sus caras en la aleta izquierda (x > 0), medidos en colt_pez_anim.blend;
la derecha es su espejo.
Va despues de pez_pel_limpia.py y antes de pez_anim.py:
  blender --background colt_pez_anim.blend --python pez_pel_pieza.py [-- <salida.blend>]
"""
import bpy, bmesh, sys
from mathutils import Vector
from mathutils.kdtree import KDTree

TOL = 0.002                  # m: tolerancia al buscar cada cara por su centro
CENTROS = [
    (0.0305, 0.1256, 0.707), (0.0529, 0.1052, 0.7279), (0.0673, 0.0953, 0.6981), (0.0784, 0.0877, 0.6976),
    (0.065, 0.0909, 0.7058), (0.0432, 0.0904, 0.723), (0.0292, 0.0934, 0.73), (0.0419, 0.0715, 0.7396),
    (0.0416, 0.1397, 0.7331), (0.0459, 0.1287, 0.7129), (0.0257, 0.1165, 0.7087), (0.0198, 0.1258, 0.7399),
    (0.0223, 0.1224, 0.7141), (0.023, 0.1171, 0.71), (0.0467, 0.1025, 0.7035), (0.0788, 0.0814, 0.7015),
    (0.0849, 0.0743, 0.7026), (0.0885, 0.0701, 0.7011), (0.0143, 0.1114, 0.7317), (0.0234, 0.0988, 0.7299),
    (0.0485, 0.1109, 0.748), (0.0516, 0.098, 0.7515), (0.0398, 0.0824, 0.7302), (0.0641, 0.073, 0.7319),
    (0.0527, 0.0833, 0.7549), (0.0703, 0.0726, 0.7556), (0.0496, 0.0897, 0.7324), (0.0404, 0.0878, 0.7292),
    (0.0569, 0.1046, 0.7302), (0.0567, 0.0919, 0.7327), (0.0533, 0.0904, 0.7332), (0.0304, 0.0807, 0.7344),
    (0.0587, 0.0785, 0.7395), (0.0181, 0.1296, 0.722), (0.0265, 0.1154, 0.7285),
]
MAX_RESTO = 30               # caras: islas que queden sueltas al quitar la pieza
LADOS_HUECO = 60             # aristas: huecos que se cierran (los bordes de las aletas son mucho mayores)

ob = bpy.data.objects['Pez']; me = ob.data
bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
kd = KDTree(len(bm.faces))
for f in bm.faces:
    kd.insert(f.calc_center_median(), f.index)
kd.balance()
pieza = set()
for c in CENTROS:
    for p in (Vector(c), Vector((-c[0], c[1], c[2]))):
        _, i, d = kd.find(p)
        if d < TOL:
            pieza.add(i)
print('[pieza] caras encontradas %d de %d' % (len(pieza), 2 * len(CENTROS)))
caras = [bm.faces[i] for i in pieza]
zona = set(v for f in caras for v in f.verts)
bmesh.ops.delete(bm, geom=caras, context='FACES_ONLY')

# restos: islas pequenas que tocaban la pieza
bm.faces.ensure_lookup_table()
visto, quitar = set(), []
for f in bm.faces:
    if f.index in visto:
        continue
    pila, comp = [f], []
    visto.add(f.index)
    while pila:
        x = pila.pop(); comp.append(x)
        for e in x.edges:
            for g in e.link_faces:
                if g.index not in visto:
                    visto.add(g.index); pila.append(g)
    if len(comp) < MAX_RESTO and any(v in zona for g in comp for v in g.verts):
        quitar += comp
if quitar:
    bmesh.ops.delete(bm, geom=quitar, context='FACES')
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
zona = [v for v in zona if v.is_valid]

# cerrar el hueco
borde = [e for e in bm.edges if e.is_boundary and any(v in zona for v in e.verts)]
nuevas = bmesh.ops.holes_fill(bm, edges=borde, sides=LADOS_HUECO)['faces']
centros = []
if nuevas:
    # con un vertice en el centro de cada tapa (no un abanico de triangulos largos sobre un hueco curvo)
    r = bmesh.ops.poke(bm, faces=nuevas)
    nuevas = r['faces']; centros = r['verts']
    dl = bm.verts.layers.deform.active
    for c in centros:                      # el centro se mueve con los huesos de su borde
        anillo = [e.other_vert(c) for e in c.link_edges]
        pesos = {}
        for v in anillo:
            for g, w in v[dl].items():
                pesos[g] = pesos.get(g, 0.0) + w / len(anillo)
        for g, w in pesos.items():
            c[dl][g] = w
    zona = zona + list(centros)
    uvl = bm.loops.layers.uv.active
    nset = set(nuevas)
    for f in nuevas:                       # color, material y sombreado de la piel de al lado
        vec = [l for v in f.verts for l in v.link_loops if l.face not in nset]
        if vec:
            c = f.calc_center_median()
            l0 = min(vec, key=lambda l: (l.face.calc_center_median() - c).length)
            for l in f.loops:
                l[uvl].uv = l0[uvl].uv.copy()
            f.material_index = l0.face.material_index
        f.smooth = True
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
for _ in range(6):                         # sin pico en el cierre
    bmesh.ops.smooth_vert(bm, verts=zona, factor=0.4, use_axis_x=True, use_axis_y=True, use_axis_z=True)
ids_zona = {v.index for v in zona} | {v.index for f in nuevas for v in f.verts}
bm.to_mesh(me); me.update()
if me.has_custom_normals:                  # las normales propias de la malla: en el cierre, suaves (sin abanico)
    cn = [l.vector.copy() for l in me.corner_normals]
    for l in me.loops:
        if l.vertex_index in ids_zona:
            cn[l.index] = me.vertices[l.vertex_index].normal.copy()
    me.normals_split_custom_set(cn)
print('[pieza] normales propias:', me.has_custom_normals)
print('[pieza] restos %d, caras de cierre %d, caras %d' % (len(quitar), len(nuevas), len(me.polygons)))

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if args:
    bpy.ops.wm.save_as_mainfile(filepath=args[0])
else:
    bpy.ops.wm.save_mainfile()
