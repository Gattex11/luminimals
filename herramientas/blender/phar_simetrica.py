"""(PHARADRAX) Malla COMPLETAMENTE simetrica y CERRADA.

1. se corta por x = 0 y se conserva UN lado (el +X: el ojo con el brillo limpio); el otro es su ESPEJO con las
   MISMAS UV, asi que color, rugosidad y relieve quedan simetricos por construccion (como iso_simetrica.py)
2. se arreglan las aristas con mas de dos caras y se CIERRAN todos los agujeros (base de dientes y pinchos, fondo
   de los ojos, junta de la cabeza con el casco...). Cada tapa se pinta del color del borde de su agujero.
3. se comprueba: cada vertice con su espejo exacto y ni una arista abierta
Uso: python3 phar_simetrica.py <entrada.blend> <salida.blend> [nombre] [conserva -1|1]     (con el modulo bpy)
"""
import bpy, bmesh, sys
from mathutils import Vector
from mathutils.kdtree import KDTree

ent, sal = sys.argv[1], sys.argv[2]
NOMBRE = sys.argv[3] if len(sys.argv) > 3 else 'Pharadrax'
LADO = int(sys.argv[4]) if len(sys.argv) > 4 else 1

bpy.ops.wm.open_mainfile(filepath=ent)
ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
for o in list(bpy.data.objects):
    if o is not ob:
        bpy.data.objects.remove(o, do_unlink=True)
ob.name = ob.data.name = NOMBRE
me = ob.data
me.transform(ob.matrix_world)
ob.matrix_world.identity()

# el plano de simetria de verdad: el modelo no esta centrado justo en x = 0 (la punta del casco quedaria doble)
kd = KDTree(len(me.vertices))
for v in me.vertices:
    kd.insert(v.co, v.index)
kd.balance()


def asim(c):
    d = sorted(kd.find(Vector((2 * c - v.co.x, v.co.y, v.co.z)))[2] for v in me.vertices)
    return sum(d[:int(len(d) * 0.8)])


centro = min((i * 1e-4 for i in range(-80, 81)), key=asim)
print('[phar_simetrica] plano de simetria en x = %.4f' % centro)
for v in me.vertices:
    v.co.x -= centro


def abiertas(bm):
    return [e for e in bm.edges if e.is_boundary]


def bucles(bm):
    visto, out = set(), []
    for e in abiertas(bm):
        if e in visto:
            continue
        pila, k = [e], []
        visto.add(e)
        while pila:
            a = pila.pop()
            k.append(a)
            for v in a.verts:
                for b in v.link_edges:
                    if b.is_boundary and b not in visto:
                        visto.add(b)
                        pila.append(b)
        out.append(k)
    return out


bm = bmesh.new()
bm.from_mesh(me)
antes = len(bm.verts), len(bucles(bm))
# ---- se queda un lado
bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(1, 0, 0), dist=2e-4)
for v in bm.verts:
    if abs(v.co.x) < 2.1e-4:
        v.co.x = 0.0
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x * LADO < -1e-6], context='VERTS')
# caras que quedaron planas justo en x = 0 (serian dobles al espejar)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(v.co.x == 0.0 for v in f.verts)], context='FACES')
bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges[:])
# ---- PARCHES DUPLICADOS: trozos de superficie pegados encima de otra (aristas con mas de dos caras), con bordes
# al aire. Se quita el parche entero (el del iris dejaba una raya) y debajo queda la superficie buena
def parches(bm):
    malas = [e for e in bm.edges if len(e.link_faces) > 2]
    out = set()
    for e in malas:
        for f0 in e.link_faces:
            if f0 in out:
                continue
            zona, pila = {f0}, [f0]
            while pila and len(zona) < 60:
                for x in pila.pop().edges:
                    if len(x.link_faces) == 2:
                        for g in x.link_faces:
                            if g not in zona:
                                zona.add(g)
                                pila.append(g)
            if len(zona) < 60 and any(x.is_boundary for f in zona for x in f.edges):
                out |= zona
    return list(out)


for _ in range(4):
    p = parches(bm)
    print('[phar_simetrica] parches duplicados: %d caras' % len(p))
    if not p:
        break
    bmesh.ops.delete(bm, geom=p, context='FACES')
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
# ---- agujeros que estan enteros en este lado (los que cruzan el centro se cierran despues de espejar)
uv = bm.loops.layers.uv.active


def ojos(bm):
    """(Max) los ojos son dos discos sueltos dentro de un agujero de la cara: centro, normal y vertices de cada uno"""
    if 'Max' not in NOMBRE:
        return []
    visto, out = set(), []
    for v in bm.verts:
        if v in visto:
            continue
        pila, k = [v], []
        visto.add(v)
        while pila:
            a = pila.pop()
            k.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b not in visto:
                    visto.add(b)
                    pila.append(b)
        if len(k) <= 40:
            c = sum((x.co for x in k), Vector()) / len(k)
            nor = sum((f.normal * f.calc_area() for f in {f for x in k for f in x.link_faces}), Vector()).normalized()
            out.append((c, nor if nor.y < 0 else -nor, set(k)))
    return out


def tapar(bm):
    n = 0
    bm.normal_update()
    globos = ojos(bm)
    for k in bucles(bm):
        vs = {v for e in k for v in e.verts}
        if any(v.co.x == 0.0 for v in vs) and MEDIO:
            continue
        # el texel del borde: el de la cara vecina mas grande
        cara = max((e.link_faces[0] for e in k), key=lambda f: f.calc_area())
        base = sum((l[uv].uv for l in cara.loops), Vector((0, 0))) / len(cara.loops)
        mat = cara.material_index
        med = sum((v.co for v in vs), Vector()) / len(vs)
        for c, nor, suyos in globos:
            if (med - c).length < .035 and not (vs & suyos):  # la cuenca del ojo: la tapa va por DETRAS del globo
                ex = bmesh.ops.extrude_edge_only(bm, edges=[e for e in k if e.is_boundary])['geom']
                for f in [g for g in ex if isinstance(g, bmesh.types.BMFace)]:
                    f.material_index = mat
                    f.smooth = True
                    for j, l in enumerate(f.loops):
                        l[uv].uv = base + Vector(((j == 1) * 4e-4, (j == 2) * 4e-4))
                atras = [g for g in ex if isinstance(g, bmesh.types.BMVert)]
                bmesh.ops.translate(bm, verts=atras, vec=-nor * .03)
                k = [e for e in {e for v in atras for e in v.link_edges} if e.is_boundary]
                print('[phar_simetrica] cuenca del ojo: tapa por detras')
                break
        for intento in range(4):
            es = [e for e in k if e.is_valid and e.is_boundary]
            if not es:
                break
            nuevas = bmesh.ops.holes_fill(bm, edges=es, sides=0)['faces']
            if not nuevas:
                nuevas = [g for g in bmesh.ops.triangle_fill(bm, edges=es, use_beauty=True)['geom'] if isinstance(g, bmesh.types.BMFace)]
            if not nuevas:
                break
            tri = bmesh.ops.triangulate(bm, faces=nuevas)['faces']
            for f in tri:
                f.material_index = mat
                f.smooth = True
                for j, l in enumerate(f.loops):
                    l[uv].uv = base + Vector(((j == 1) * 4e-4, (j == 2) * 4e-4))
            n += len(tri)
    return n


MEDIO = True
n1 = tapar(bm)
# ---- espejo
dup = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])
nv = [g for g in dup['geom'] if isinstance(g, bmesh.types.BMVert)]
bmesh.ops.scale(bm, vec=(-1, 1, 1), verts=nv)
bmesh.ops.reverse_faces(bm, faces=[g for g in dup['geom'] if isinstance(g, bmesh.types.BMFace)])
bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v.co.x == 0.0], dist=1e-5)
MEDIO = False
n2 = tapar(bm)
if 'Oscuro' in NOMBRE and abiertas(bm):                      # rendijas de una placa del hombro: se sueldan sus bordes y se cierran
    bmesh.ops.remove_doubles(bm, verts=list({v for e in abiertas(bm) for v in e.verts}), dist=.0045)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges[:])
    n2 += tapar(bm)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.normal_update()
print('[phar_simetrica] %d vertices y %d agujeros -> %d vertices, %d agujeros (%d + %d caras de tapa), %d aristas malas' % (
    antes[0], antes[1], len(bm.verts), len(bucles(bm)), n1, n2, sum(len(e.link_faces) != 2 for e in bm.edges)))
for k in bucles(bm):
    vs = {v for e in k for v in e.verts}
    print('   abierto', len(k), [tuple(round(c, 3) for c in v.co) for v in list(vs)[:3]])
bm.to_mesh(me)
bm.free()
me.update()
kd = KDTree(len(me.vertices))
for v in me.vertices:
    kd.insert(v.co, v.index)
kd.balance()
print('[phar_simetrica] asimetria maxima %.2g m' % max(kd.find(Vector((-v.co.x, v.co.y, v.co.z)))[2] for v in me.vertices))
bpy.ops.wm.save_as_mainfile(filepath=sal)
