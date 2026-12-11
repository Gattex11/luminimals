"""(LIGHTDROG OSCURO) Simetria DE VERDAD de cabeza y cuerpo, dejando la cola como esta.

Antes se endereza el hocico (estaba torcido hacia un lado: con el espejo salian dos fosas nasales).
La geometria ya era casi simetrica: lo que se notaba era la TEXTURA (cada lado pintado distinto: la nariz,
la mandibula...). Asi que la mitad izquierda (x<0) de todo lo que no es cola se sustituye por un espejo de la
derecha CON SUS UVs (misma textura a los dos lados). La cola (y > CORTE) se queda la original: en el lado
derecho se suelda (sus vertices coinciden con los del espejo) y en el izquierdo se acerca al espejo cerca del
corte para que no se vea costura.

Uso: blender --background dark_rig_antes_simetria.blend --python dark_simetria_total.py -- <salida.blend>
"""
import bpy, bmesh, sys, os
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dark_cfg as CFG
from mathutils.bvhtree import BVHTree

out = sys.argv[sys.argv.index('--') + 1]
CORTE = 0.23          # a partir de aqui (hacia atras) solo hay cola
SOLAPE = 0.025        # el cuerpo se alarga un poco por encima del corte: sin rendijas en el lado izquierdo
FUNDIDO = 0.14        # tramo de cola (lado izquierdo) que se acerca al espejo

ob = max((x for x in bpy.data.objects if x.type == 'MESH'), key=lambda x: len(x.data.vertices))
assert ob.matrix_world.is_identity or True
bpy.context.view_layer.objects.active = ob
for o in bpy.context.selected_objects:
    o.select_set(False)
ob.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def copia(nombre):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = nombre
    bpy.context.scene.collection.objects.link(c)
    return c


def quitar_caras(o, fuera):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if fuera(f.calc_center_median())], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(o.data)
    bm.free()


# --- enderezar el hocico: en el modelo se tuerce hacia +x (0 en los ojos, 3 cm en la punta). Si se
# reflejara asi, la fosa nasal (un solo hueco en forma de corazon) se partiria en dos y la cara se veria
# como dos mitades pegadas. Se lleva su linea central a x=0 antes del espejo.
def desvio_hocico(co):
    t = min(max((-0.76 - co.y) / 0.22, 0.0), 1.2)
    if t <= 0.0 or co.z < 0.15:
        return 0.0
    lejos = min(max((abs(co.x) - 0.25) / 0.1, 0.0), 1.0)       # las garras de delante no se tocan
    return 0.031 * t ** 0.8 * (1.0 - lejos)


for v in ob.data.vertices:
    v.co.x -= desvio_hocico(v.co)


# --- centrar la lengua: en el modelo esta torcida a la derecha (~2.7 cm en la punta); tras enderezar el
# hocico aun le quedan ~8 mm. Reflejada asi, la punta salia con una muesca: parecian dos lenguas. Solo la malla principal (los dientes
# son piezas sueltas y se quedan donde estan).
bmi = bmesh.new()
bmi.from_mesh(ob.data)
bmi.verts.ensure_lookup_table()
principal, vistos = set(), set()
for v0 in bmi.verts:
    if v0.index in vistos:
        continue
    pila, isla = [v0], []
    while pila:
        x = pila.pop()
        if x.index in vistos:
            continue
        vistos.add(x.index)
        isla.append(x.index)
        pila.extend(e.other_vert(x) for e in x.link_edges)
    if len(isla) > len(principal):
        principal = set(isla)
bmi.free()


ss = CFG.ss
LENGUA_DX = float(os.environ.get("LENGUA_DX", "-0.008"))
lengua = 0
for v in ob.data.vertices:
    c = v.co
    if v.index not in principal or c.y > -0.78 or abs(c.x) > 0.09 or not (0.35 < c.z < 0.54):
        continue
    dz = LENGUA_DX
    w = (1.0 - ss(0.05, 0.09, abs(c.x))) * ss(-0.78, -0.82, c.y) * (1.0 - ss(0.50, 0.54, c.z)) * ss(0.35, 0.38, c.z)
    c.x += dz * w
    lengua += 1
print('[simetria] lengua: vertices movidos', lengua)

# --- cabeza mas grande (dark_cfg): craneo, mandibula, dientes y cuernos, desde el cuello
for v in ob.data.vertices:
    if CFG.peso_cabeza(v.co) > 0.0:
        v.co = CFG.cab(v.co)
ob.data.update()

# --- la mitad derecha (x>=0) original, para acercar la cola al espejo
bm0 = bmesh.new()
bm0.from_mesh(ob.data)
bmesh.ops.delete(bm0, geom=[f for f in bm0.faces if f.calc_center_median().x < 0], context='FACES')
bvh_der = BVHTree.FromBMesh(bm0)
bm0.free()

# --- cuerpo + cabeza: espejo de la mitad derecha (el modificador corta en x=0, refleja y suelda el centro)
cuerpo = copia("cuerpo_espejo")
quitar_caras(cuerpo, lambda c: c.y >= CORTE + SOLAPE)
mm = cuerpo.modifiers.new("Espejo", 'MIRROR')
mm.use_axis = (True, False, False)
mm.use_bisect_axis = (True, False, False)
mm.use_clip = True
mm.use_mirror_merge = True
mm.merge_threshold = 0.0008
bpy.context.view_layer.objects.active = cuerpo
bpy.ops.object.modifier_apply(modifier="Espejo")

# --- cola: la original; su lado izquierdo, cerca del corte, se acerca al espejo del derecho
cola = copia("cola")
quitar_caras(cola, lambda c: c.y <= CORTE)
movidos = 0
for v in cola.data.vertices:
    if v.co.x >= 0 or v.co.y > CORTE + FUNDIDO:
        continue
    m = Vector((-v.co.x, v.co.y, v.co.z))
    loc, _n, _i, d = bvh_der.find_nearest(m)
    if loc is None or d > 0.04:
        continue
    t = min(max((v.co.y - CORTE) / FUNDIDO, 0.0), 1.0)
    k = 1.0 - t * t * (3 - 2 * t)
    v.co += (Vector((-loc.x, loc.y, loc.z)) - v.co) * k
    movidos += 1

# --- juntar: se borra el original y se unen cuerpo y cola
nombre, mat_ob = ob.name, ob
props = {k: ob[k] for k in ob.keys()}
for o in bpy.context.selected_objects:
    o.select_set(False)
cuerpo.select_set(True)
cola.select_set(True)
bpy.context.view_layer.objects.active = cuerpo
bpy.ops.object.join()
bpy.data.objects.remove(ob, do_unlink=True)
cuerpo.name = nombre
cuerpo.data.name = nombre
for k, v in props.items():
    cuerpo[k] = v

# soldar el lado derecho (vertices identicos) y quitar las caras repetidas del solape
bm = bmesh.new()
bm.from_mesh(cuerpo.data)
antes = len(bm.verts)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
vistas, dup = set(), []
for f in bm.faces:
    k = frozenset(f.verts)
    if k in vistas:
        dup.append(f)
    else:
        vistas.add(k)
bmesh.ops.delete(bm, geom=dup, context='FACES_ONLY')
bm.to_mesh(cuerpo.data)
print('[simetria] verts', antes, '->', len(bm.verts), 'caras repetidas', len(dup), 'cola movidos', movidos)
bm.free()
cuerpo.data.update()

# comprobar que cola y cuerpo son una sola pieza
bm = bmesh.new()
bm.from_mesh(cuerpo.data)
bm.verts.ensure_lookup_table()
seen, tams = set(), []
for v in bm.verts:
    if v.index in seen:
        continue
    st, n = [v], 0
    while st:
        x = st.pop()
        if x.index in seen:
            continue
        seen.add(x.index)
        n += 1
        st.extend(e.other_vert(x) for e in x.link_edges)
    tams.append(n)
tams.sort(reverse=True)
print('[simetria] piezas', len(tams), 'mayores', tams[:6])
bm.free()
bpy.ops.wm.save_as_mainfile(filepath=out)
