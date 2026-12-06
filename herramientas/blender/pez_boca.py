"""(SKYLANCE) INTERIOR DE LA BOCA: el modelo de Tripo no tiene boca por dentro; por las rendijas de la
comisura se ve la cara interna de la piel (en el juego: agujeros, o placas claras). Se anade una CAVIDAD
oscura cerrada entre el paladar y la mandibula, siempre por dentro de la piel:
  - por rodajas del pico: ancho = una fraccion del ancho de la cabeza a la altura de la boca, y alto
    = una fraccion del grosor del pico de arriba y de la mandibula (medidos en la malla)
  - mitad de arriba -> 'head', mitad de abajo -> 'jaw' (al abrir la boca se estira como una membrana)
  - material propio 'boca_interior' (granate muy oscuro)
Va DESPUES de pez_rig.py (usa sus grupos y la misma linea de la boca) y ANTES de pez_cerrar_boca.py
(se mide con la boca abierta, como viene de Tripo; luego se cierra todo junto).
Uso: blender --background pez_rig.blend --python pez_boca.py -- <salida.blend> [y_fin_boca]
"""
import bpy, bmesh, sys, math
import numpy as np

_a = sys.argv[sys.argv.index('--') + 1:]
OUT = _a[0]
Y_FIN = float(_a[1]) if len(_a) > 1 else -0.67      # donde acaba la linea de la boca (perfil de pez_rig)
ob = bpy.data.objects['Pez']
me = ob.data
V = np.array([v.co[:] for v in me.vertices])

# isla mayor (la piel): solo con ella se mide
bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
vis = np.zeros(len(V), bool); islas = []
for v in bm.verts:
    if vis[v.index]:
        continue
    pila, isl = [v], []
    vis[v.index] = True
    while pila:
        x = pila.pop(); isl.append(x.index)
        for e in x.link_edges:
            o = e.other_vert(x)
            if not vis[o.index]:
                vis[o.index] = True; pila.append(o)
    islas.append(isl)
bm.free()
piel = np.zeros(len(V), bool); piel[max(islas, key=len)] = True

# linea de la boca (igual que pez_rig): mayor hueco en z por rodajas del pico
ys_m, zs_m = [], []
for y in np.arange(V[:, 1].min() + 0.02, -0.45, 0.02):
    s = V[piel & (np.abs(V[:, 1] - y) < 0.012) & (np.abs(V[:, 0]) < 0.09)][:, 2]
    if len(s) < 6:
        continue
    s = np.sort(s); i = int(np.argmax(np.diff(s)))
    if s[i + 1] - s[i] > 0.015:
        ys_m.append(y); zs_m.append((s[i] + s[i + 1]) / 2)
ys_m, zs_m = np.array(ys_m), np.array(zs_m)
ok = ys_m <= Y_FIN
ys_m, zs_m = ys_m[ok], zs_m[ok]
y0, y1 = ys_m.min() + 0.03, Y_FIN + 0.09                # de cerca de la punta a la garganta
zb = lambda y: float(np.interp(y, ys_m, zs_m))

# FUNDA: por rodajas del pico, rayos desde el EJE de la boca (x=0, z de la linea de la boca) hacia fuera en
# abanico; cada vertice de la funda va justo por dentro de la primera piel que encuentra (paladar, encias,
# paredes de las mejillas). Asi tapa TODO lo claro de dentro. Donde el rayo se escapa (la rendija entre
# los labios) se interpola de los vecinos: ahi la funda cierra el lado de la boca y, al abrirla, se estira
# como una membrana entre el labio de arriba y el de abajo.
from mathutils import Vector
from mathutils.bvhtree import BVHTree
_pp = [tuple(p_.vertices) for p_ in me.polygons if all(piel[v] for v in p_.vertices)]
bvh_piel = BVHTree.FromPolygons([tuple(v) for v in V], _pp)
SEG, PASO, HOLGURA, HUNDE = 32, 0.01, 0.003, 0.8
angs = [2 * math.pi * k / SEG for k in range(SEG)]
rodajas = []
for y in np.arange(y0, y1 + 1e-6, PASO):
    z0 = zb(y)
    s = V[piel & (np.abs(V[:, 1] - y) < 0.01)]
    cerca = s[np.abs(s[:, 2] - z0) < 0.04]
    if len(cerca) < 4:
        continue
    hw = np.abs(cerca[:, 0]).max()
    o = Vector((0, y, z0))
    r = np.full(SEG, np.nan)
    for k, t in enumerate(angs):
        d = Vector((math.cos(t), 0, math.sin(t)))
        hit = bvh_piel.ray_cast(o, d, 1.2 * hw + 0.05)[0]
        if hit is not None:
            r[k] = max((hit - o).length - HOLGURA, 0.002)
    if np.isnan(r).all():
        continue
    # huecos (rayos que salen entre los labios): interpolar en circulo
    idx = np.arange(SEG); okr = ~np.isnan(r)
    r = np.interp(idx, np.concatenate([idx[okr] - SEG, idx[okr], idx[okr] + SEG]), np.tile(r[okr], 3))
    r[~okr] *= HUNDE                      # el lado (membrana) va metido hacia dentro, nunca a ras del labio
    rodajas.append([y, z0, r])
# suavizar entre rodajas vecinas (mediana de 3) y por angulo (media de 3)
R = np.array([rr[2] for rr in rodajas])
R = np.array([np.median(R[max(0, i - 1):i + 2], axis=0) for i in range(len(R))])
R = (np.roll(R, 1, 1) + R + np.roll(R, -1, 1)) / 3
n = len(rodajas)
fade = [min(1.0, (n - k - 0.5) / 2) for k in range(n)]      # solo se cierra en la garganta
print('[boca] rodajas %d  y %.2f .. %.2f' % (n, rodajas[0][0], rodajas[-1][0]))
nb = bmesh.new()
anillos = []
for (y, z0, _), rr, f in zip(rodajas, R, fade):
    f = math.sqrt(f)
    anillos.append([nb.verts.new((rr[k] * f * math.cos(t), y, z0 + rr[k] * f * math.sin(t))) for k, t in enumerate(angs)])
for r0, r1 in zip(anillos, anillos[1:]):
    for k in range(SEG):
        nb.faces.new((r0[k], r0[(k + 1) % SEG], r1[(k + 1) % SEG], r1[k]))
nb.faces.new(anillos[-1])          # por DELANTE va abierta: es la abertura de la boca
bmesh.ops.recalc_face_normals(nb, faces=nb.faces[:])
cav = bpy.data.meshes.new('boca_interior')
nb.to_mesh(cav); nb.free()
mat = bpy.data.materials.get('boca_interior') or bpy.data.materials.new('boca_interior')
mat.use_nodes = True
bsdf = next(nd for nd in mat.node_tree.nodes if nd.type == 'BSDF_PRINCIPLED')
bsdf.inputs['Base Color'].default_value = (0.05, 0.008, 0.012, 1)
bsdf.inputs['Roughness'].default_value = 0.6
cav.materials.append(mat)
cob = bpy.data.objects.new('boca_interior', cav)
bpy.context.scene.collection.objects.link(cob)
# pesos: arriba cabeza, abajo mandibula (mezcla en la linea de la boca)
gh = cob.vertex_groups.new(name='head'); gj = cob.vertex_groups.new(name='jaw')
for v in cav.vertices:
    d = v.co.z - zb(v.co.y)
    t = min(max((d + 0.006) / 0.012, 0.0), 1.0)
    t = t * t * (3 - 2 * t)
    if t > 0: gh.add([v.index], t, 'REPLACE')
    if t < 1: gj.add([v.index], 1 - t, 'REPLACE')
# CARA INTERIOR DE LABIOS Y ENCIAS (piel de la zona de la boca que queda POR DENTRO): al mismo material
# oscuro. Si no, el juego las pinta con la textura clara de la piel (placas grises en las comisuras).
if 'boca_interior' not in [m.name for m in me.materials]:
    me.materials.append(mat)
mi = [m.name for m in me.materials].index('boca_interior')
n_in = 0
ya, yb = ys_m.min(), Y_FIN + 0.05
# por RAYOS (las normales de Tripo no son fiables). Una cara es de DENTRO si:
#   - mirando en vertical (arriba si es del paladar, abajo si es de la mandibula) choca con piel, y
#   - NO SE VE DESDE EL COSTADO: un rayo que llega de fuera, en horizontal, choca antes con otra piel (el
#     labio). Asi la piel de fuera nunca se oscurece, ni la encia bajo el reborde del labio, ni las caras
#     de Tripo que asoman por la mejilla (capas dobles a 2-3 mm): todas esas se ven de lado.
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import collections
pv = [tuple(v) for v in V]
pp = [tuple(p_.vertices) for p_ in me.polygons if all(piel[v] for v in p_.vertices)]
bvh = BVHTree.FromPolygons(pv, pp)
def choca(c, d):
    return bvh.ray_cast(c + d * 0.003, d, 0.25)[0] is not None
def se_ve(c, l):
    for dy in (0.0, 0.3, -0.3):
        d = Vector((l.x, dy, 0)).normalized()
        o = c + d * 0.4
        hit = bvh.ray_cast(o, -d, 0.45)
        if hit[0] is None or (hit[0] - c).length < 0.0045:
            return True
    return False
def lados_de(c):
    return [Vector((1, 0, 0)), Vector((-1, 0, 0))] if abs(c.x) < 0.01 else [Vector((1 if c.x > 0 else -1, 0, 0))]
def oculta(c, p_=None):
    # centro y esquinas (casi): una cara que CRUZA la piel de fuera (capas de Tripo que se cortan) asoma
    # por alguna esquina aunque su centro quede tapado
    pts = [c] + ([Vector(V[v]) * 0.8 + c * 0.2 for v in p_.vertices] if p_ is not None else [])
    return not any(se_ve(q, l) for q in pts for l in lados_de(c))
# caras que COSEN el paladar con la mandibula (vertices de 'head' y de 'jaw'): al abrir se estiran
gi = {g.name: g.index for g in ob.vertex_groups}
dom = {}
def mixta(p_):
    for v in p_.vertices:
        if v not in dom:
            w = {g.group: g.weight for g in me.vertices[v].groups}
            dom[v] = 'jaw' if w.get(gi['jaw'], 0) > w.get(gi['head'], 0) else 'head'
    return len({dom[v] for v in p_.vertices}) > 1
def en_zona(p_, margen=0.0):
    c = p_.center
    return all(piel[v] for v in p_.vertices) and ya - margen <= c.y <= yb and abs(c.z - zb(c.y)) <= 0.08 + margen
# COLOR de la textura: la piel de FUERA del labio de arriba es azul/turquesa (encia bajo el reborde del
# labio); por dentro es clara o rojiza. Arriba, una cara azul nunca se oscurece.
img = bpy.data.images['Pez_albedo']
IW, IH = img.size
PX = np.array(img.pixels[:], dtype=np.float32).reshape(IH, IW, 4)
uvl = me.uv_layers.active.data
def azul(p_):
    if p_.center.z < zb(p_.center.y):          # mandibula: por dentro tambien es azul clarito
        return False
    u = sum(uvl[li].uv[0] for li in p_.loop_indices) / p_.loop_total
    v = sum(uvl[li].uv[1] for li in p_.loop_indices) / p_.loop_total
    r, g, b, _ = PX[min(IH - 1, max(0, int((v % 1.0) * IH))), min(IW - 1, max(0, int((u % 1.0) * IW)))]
    return b - r > 0.18
# en la MANDIBULA los rayos de lado tambien van algo inclinados hacia abajo (paredes con escalones), y la
# cara ademas no puede verse de lado (ninguna, ni arriba ni abajo)
def de_dentro(c, p_):
    abajo = c.z < zb(c.y)
    for l in lados_de(c):
        if not any(choca(c, (l + Vector((0, 0, t))).normalized()) for t in ((0, -0.5) if abajo else (0,))):
            return False
    return oculta(c, p_)
ocultas = {}
YC = Y_FIN - 0.06                               # las costuras solo por delante de la comisura
for p_ in me.polygons:
    if not en_zona(p_) or azul(p_):
        continue
    c = p_.center
    up = Vector((0, 0, 1 if c.z > zb(c.y) else -1))
    if (mixta(p_) and c.y <= YC and oculta(c, p_)) or (choca(c, up) and de_dentro(c, p_)):
        p_.material_index = mi
        n_in += 1
# HUECOS: cara oculta rodeada casi del todo de caras oscuras (islitas sueltas en la pared de dentro)
arista_caras = collections.defaultdict(list)
for p_ in me.polygons:
    for ek in p_.edge_keys:
        arista_caras[ek].append(p_.index)
for _ in range(6):
    nuevas = []
    for p_ in me.polygons:
        if p_.material_index == mi or not en_zona(p_, 0.02) or p_.center.y > YC:
            continue
        vec = [q for ek in p_.edge_keys for q in arista_caras[ek] if q != p_.index]
        if vec and sum(me.polygons[q].material_index == mi for q in vec) >= 0.6 * len(vec)                 and not azul(p_) and oculta(p_.center, p_):
            nuevas.append(p_)
    for p_ in nuevas:
        p_.material_index = mi
    n_in += len(nuevas)
# SUELO DE LA MANDIBULA: Tripo hizo la mandibula como una barra maciza; su cara de arriba ENTRE LAS DOS
# FILAS DE DIENTES es el suelo de la boca (se ve claro y la boca parece hueca). Se oscurece la piel de la
# mandibula que queda por dentro de las filas de dientes de abajo y es la de ARRIBA (encima no hay mas
# mandibula).
dientes = np.zeros(len(V), bool)
for isl in islas:
    if len(isl) < len(V) // 4:
        c_ = V[isl].mean(0)
        if ya - 0.03 <= c_[1] <= yb and c_[2] < zb(c_[1]) and abs(c_[0]) < 0.2:
            dientes[isl] = True
D_ = V[dientes]
ybin = np.arange(ya - 0.03, yb + 0.03, 0.01)
xd = []
for y_ in ybin:
    m_ = np.abs(D_[:, 1] - y_) < 0.008
    xd.append(np.abs(D_[m_, 0]).min() if m_.any() else np.nan)
xd = np.array(xd); ok_ = ~np.isnan(xd)
def x_dientes(y):
    return float(np.interp(y, ybin[ok_], xd[ok_]))
gi_j = gi['jaw']; gi_h = gi['head']
def es_mandibula(v):
    w = {g.group: g.weight for g in me.vertices[v].groups}
    return w.get(gi_j, 0) > w.get(gi_h, 0)
caras_mand = [p_ for p_ in me.polygons if all(piel[v] for v in p_.vertices) and all(es_mandibula(v) for v in p_.vertices)]
bvh_m = BVHTree.FromPolygons(pv, [tuple(p_.vertices) for p_ in caras_mand])
n_s = 0
for p_ in caras_mand:
    c = p_.center
    if p_.material_index == mi or not (ya - 0.03 <= c.y <= Y_FIN + 0.03) or ok_.sum() == 0:
        continue
    if abs(c.x) > x_dientes(c.y) + 0.008 or c.z > zb(c.y) + 0.02:     # hasta el pie de los dientes
        continue
    arriba = bvh_m.ray_cast(c + Vector((0, 0, 0.002)), Vector((0, 0, 1)), 0.05)[0]
    abajo = bvh_m.ray_cast(c - Vector((0, 0, 0.002)), Vector((0, 0, -1)), 0.2)[0]
    if arriba is None and abajo is not None:
        p_.material_index = mi
        n_s += 1
print('[boca] suelo de la mandibula oscurecido:', n_s)
# LO QUE SE VE DESDE DENTRO DE LA BOCA: rayos densos desde el eje (en abanico y algo inclinados hacia
# delante y atras); la primera cara de piel que tocan es pared de dentro -> oscura. Los rayos que salen por
# la rendija de los labios no tocan nada (y no pueden tocar la piel de fuera).
_vis = 0
_oculta_c = {}     # (y que no se vea de lado: un rayo que sale por la rendija no pinta la mejilla)
_caras_piel = [p_.index for p_ in me.polygons if all(piel[v] for v in p_.vertices)]
for y in np.arange(ys_m.min(), Y_FIN + 0.06, 0.004):
    z0 = zb(y)
    o = Vector((0, y, z0))
    for k in range(72):
        t = 2 * math.pi * k / 72
        for dy in (0.0, 0.35, -0.35):
            d = Vector((math.cos(t), dy, math.sin(t))).normalized()
            hit = bvh_piel.ray_cast(o, d, 0.3)
            if hit[0] is None:
                continue
            p_ = me.polygons[_caras_piel[hit[2]]]
            if p_.material_index != mi and _oculta_c.setdefault(p_.index, oculta(p_.center)):
                p_.material_index = mi
                _vis += 1
n_in += _vis
print('[boca] vistas desde dentro:', _vis)
print('[boca] caras interiores oscurecidas:', n_in)
# unir al pez (se conservan grupos y materiales)
for o in bpy.context.selected_objects:
    o.select_set(False)
cob.select_set(True); ob.select_set(True)
bpy.context.view_layer.objects.active = ob
bpy.ops.object.join()
print('[boca] cavidad anadida: %d vertices' % (n * SEG))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
