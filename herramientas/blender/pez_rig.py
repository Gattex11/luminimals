"""(SKYLANCE, pez volador) Esqueleto + pesos por zonas para el pez simetrico (sale de malla_simetrica.py).

Mismos nombres de hueso que el resto de criaturas en el cuerpo (root, hips, spine, neck, head, jaw,
tail1..tail5) para que rayos/anclas funcionen igual; y huesos propios del pez:
  ala1-3.L/R      alas (aletas pectorales gigantes): aleteo
  aleta_pel.L/R   aletas pelvicas (debajo del vientre)
  cola_inf        lobulo inferior de la aleta caudal
Los pesos NO son bone heat: las alas son laminas finas y el calor se escapa al cuerpo. Se reparten
por zonas: el cuerpo es un tubo que se pesa a lo largo de Y (mezcla suave en cada articulacion), las
alas por la distancia al eje (|x|), y la boca con la linea entre el pico de arriba y la mandibula.
Las piezas sueltas (ojos, dientes, lengua) van rigidas a cabeza o mandibula.

Cada fase tiene su PERFIL (posicion de los huesos y de las zonas, medidas en las vistas del modelo).
Uso: blender --background pez_simetrico.blend --python pez_rig.py -- <salida.blend> [pup|colt|max|dark]
"""
import bpy, bmesh, sys
import numpy as np
from mathutils import Vector

_a = sys.argv[sys.argv.index('--') + 1:]
OUT = _a[0]
PERFIL = _a[1] if len(_a) > 1 else 'pup'
ob = bpy.data.objects['Pez']
me = ob.data
scn = bpy.context.scene
scn.render.fps = 25

# ------------------------------------------------------------------ perfiles ----
# (cabeza mirando a -Y, Z arriba; el cuerpo baja en diagonal de la cabeza a la cola)
#  cuerpo: (hueso, cabeza, punta) de la cadena central; juntas: y de cada articulacion de la cadena
#  zc: centro del cuerpo en z por y; ala: (y donde empieza, y donde acaba, |x| del hombro, |x| ala1/ala2, ala2/ala3)
#  pegote_zmax: piezas sueltas de la linea media del vientre (entre las pelvicas) por debajo de esto: fuera
#  pegotes_extra: mas zonas igual, [(y0, y1, z max)] (colt: entre los dos filamentos de la garganta)
#  espina: (y0, y1, z max, |x| max) pico de la piel en la linea media del vientre (tras las pelvicas): fuera y se tapa
#  pel_hueco: (y0, y1, z max, |x| max) hueco en el eje entre las dos pelvicas (sus lobulos de atras se juntaban)
#  pel_eje: la aleta pelvica llega hasta el eje (su lobulo de atras se curva hacia dentro)
#  pel: (z vientre, y0, y1); cinf: (z donde empieza el lobulo, y donde empieza); boca: y maxima de la linea de la boca
PERFILES = {
    'pup': dict(
        bones=[("hips", (0, 0.30, 0.59), (0, -0.05, 0.66)), ("spine", (0, -0.05, 0.66), (0, -0.35, 0.74)),
               ("neck", (0, -0.35, 0.74), (0, -0.48, 0.78)), ("head", (0, -0.48, 0.78), (0, -1.02, 0.88)),
               ("jaw", (0, -0.52, 0.775), (0, -1.00, 0.735)),
               ("tail1", (0, 0.30, 0.59), (0, 0.43, 0.545)), ("tail2", (0, 0.43, 0.545), (0, 0.56, 0.51)),
               ("tail3", (0, 0.56, 0.51), (0, 0.70, 0.52)), ("tail4", (0, 0.70, 0.52), (0, 0.85, 0.54)),
               ("tail5", (0, 0.85, 0.54), (0, 1.00, 0.56)), ("cola_inf", (0, 0.58, 0.46), (0, 0.76, 0.02))],
        alas=[(0.07, -0.08, 0.78), (0.33, 0.01, 0.90), (0.56, 0.10, 1.04), (0.78, 0.20, 1.24)],
        pelvica=[(0.05, 0.06, 0.56), (0.19, 0.12, 0.31)],
        juntas=[-0.48, -0.35, -0.05, 0.30, 0.43, 0.56, 0.70, 0.85],
        zc=([-0.5, -0.05, 0.30, 0.6], [0.78, 0.66, 0.59, 0.5]),
        ala=(-0.45, 0.42, 0.085, 0.17, 0.33, 0.56),
        pel=(0.53, -0.03, 0.23), cinf=(0.45, 0.53), boca=-0.655, pegote_zmax=0.56),
    'colt': dict(
        bones=[("hips", (0, 0.30, 0.74), (0, -0.05, 0.88)), ("spine", (0, -0.05, 0.88), (0, -0.35, 0.95)),
               ("neck", (0, -0.35, 0.95), (0, -0.52, 0.98)), ("head", (0, -0.52, 0.98), (0, -1.0, 1.0)),
               ("jaw", (0, -0.56, 0.92), (0, -0.92, 0.86)),
               ("tail1", (0, 0.30, 0.74), (0, 0.40, 0.66)), ("tail2", (0, 0.40, 0.66), (0, 0.50, 0.57)),
               ("tail3", (0, 0.50, 0.57), (0, 0.66, 0.50)), ("tail4", (0, 0.66, 0.50), (0, 0.82, 0.47)),
               ("tail5", (0, 0.82, 0.47), (0, 1.0, 0.44)), ("cola_inf", (0, 0.50, 0.50), (0, 0.52, 0.02))],
        alas=[(0.12, -0.2, 0.98), (0.38, -0.05, 1.18), (0.62, 0.08, 1.40), (0.84, 0.20, 1.64)],
        pelvica=[(0.05, 0.05, 0.74), (0.16, 0.12, 0.42)],
        juntas=[-0.52, -0.35, -0.05, 0.30, 0.40, 0.50, 0.66, 0.82],
        zc=([-0.6, -0.05, 0.30, 0.6], [0.97, 0.90, 0.74, 0.5]),
        ala=(-0.6, 0.35, 0.11, 0.20, 0.38, 0.62),
        pel=(0.72, -0.03, 0.24), cinf=(0.47, 0.40), boca=-0.67, pegote_zmax=0.75, pel_eje=True, pegotes_extra=[(-0.45, -0.30, 0.87)],
        espina=(0.13, 0.22, 0.675, 0.015), pel_hueco=(0.0, 0.21, 0.665, 0.03)),
    # MAX: cuerpo largo y casi horizontal (centro z 0.37 -> 0.34), mandibula larga, alas en flecha hacia atras
    # (hombro |x| 0.12 y -0.42 -> punta |x| 0.92 y 0.21 z 0.85), pelvicas a los lados (y 0.10..0.35); las aletas
    # de debajo de la cabeza y los bigotes van con el cuerpo
    'max': dict(
        bones=[("hips", (0, 0.30, 0.36), (0, -0.05, 0.37)), ("spine", (0, -0.05, 0.37), (0, -0.35, 0.38)),
               ("neck", (0, -0.35, 0.38), (0, -0.50, 0.39)), ("head", (0, -0.50, 0.39), (0, -1.0, 0.37)),
               ("jaw", (0, -0.60, 0.34), (0, -0.97, 0.30)),
               ("tail1", (0, 0.30, 0.36), (0, 0.42, 0.35)), ("tail2", (0, 0.42, 0.35), (0, 0.54, 0.345)),
               ("tail3", (0, 0.54, 0.345), (0, 0.68, 0.34)), ("tail4", (0, 0.68, 0.34), (0, 0.84, 0.34)),
               ("tail5", (0, 0.84, 0.34), (0, 1.0, 0.34)), ("cola_inf", (0, 0.62, 0.28), (0, 0.95, 0.07))],
        alas=[(0.12, -0.42, 0.45), (0.38, -0.22, 0.53), (0.62, -0.04, 0.67), (0.92, 0.21, 0.85)],
        pelvica=[(0.06, 0.10, 0.27), (0.21, 0.30, 0.09)],
        juntas=[-0.50, -0.35, -0.05, 0.30, 0.42, 0.54, 0.68, 0.84],
        zc=([-0.6, -0.05, 0.30, 0.6], [0.38, 0.37, 0.36, 0.34]),
        ala=(-0.52, 0.32, 0.10, 0.17, 0.38, 0.62),
        pel=(0.27, 0.08, 0.36), cinf=(0.27, 0.62), boca=-0.74),
    # OSCURO (Skylance Max que uso la Runa Oscura): pez mecanico en forma de X. Cuerpo recto (z 0.57 -> 0.6), alas de
    # arriba en flecha hacia arriba y atras (hombro |x| 0.08 y -0.5 -> punta |x| 0.45 y 0.45 z 1.06), aletas de abajo
    # igual pero hacia abajo, desde la garganta hasta casi la cola (y -0.62 -> 0.9, punta casi en el suelo). La aleta
    # de la cola va entera con la cola (sin lobulo aparte). La CADENA del cuello (eslabones sueltos) rigida a la cabeza
    'dark': dict(
        bones=[("hips", (0, 0.30, 0.57), (0, -0.05, 0.56)), ("spine", (0, -0.05, 0.56), (0, -0.35, 0.57)),
               ("neck", (0, -0.35, 0.57), (0, -0.52, 0.58)), ("head", (0, -0.52, 0.58), (0, -1.0, 0.57)),
               ("jaw", (0, -0.70, 0.50), (0, -0.98, 0.46)),
               ("tail1", (0, 0.30, 0.57), (0, 0.42, 0.58)), ("tail2", (0, 0.42, 0.58), (0, 0.54, 0.59)),
               ("tail3", (0, 0.54, 0.59), (0, 0.68, 0.60)), ("tail4", (0, 0.68, 0.60), (0, 0.84, 0.61)),
               ("tail5", (0, 0.84, 0.61), (0, 1.0, 0.62)), ("cola_inf", (0, 0.62, 0.55), (0, 0.95, 0.30))],
        alas=[(0.08, -0.50, 0.70), (0.20, -0.25, 0.82), (0.32, 0.05, 0.94), (0.45, 0.45, 1.06)],
        pelvica=[(0.07, -0.45, 0.47), (0.30, 0.45, 0.08)],
        juntas=[-0.52, -0.35, -0.05, 0.30, 0.42, 0.54, 0.68, 0.84],
        zc=([-0.6, -0.05, 0.30, 0.6], [0.58, 0.56, 0.57, 0.60]),
        ala=(-0.78, 0.75, 0.09, 0.15, 0.22, 0.33),
        pel=(0.47, -0.62, 0.95), cinf=None, boca=-0.72, cadena=(-0.75, -0.42, 0.38),
        linea_boca=[(-0.99, 0.494), (-0.90, 0.505), (-0.80, 0.50), (-0.72, 0.49)]),
}
PF = PERFILES[PERFIL]
print('[pez] perfil', PERFIL)

# fuera los trozos sueltos de la linea media del vientre, entre las pelvicas: en el modelo de Tripo son laminillas
# mal puestas (pup: el espejo la deja como un pegote retorcido; colt: una aleta tiesa pegada a las caderas que no
# se mueve). No son ninguna aleta de verdad: se borran.
if PF.get('pegote_zmax'):
    _bm = bmesh.new(); _bm.from_mesh(me); _bm.verts.ensure_lookup_table()
    _zonas = [(-0.15, 0.15, PF['pegote_zmax'])] + PF.get('pegotes_extra', [])
    _vis, _fuera = set(), []
    for _v in _bm.verts:
        if _v.index in _vis:
            continue
        _st, _I = [_v], []
        while _st:
            _x = _st.pop()
            if _x.index in _vis:
                continue
            _vis.add(_x.index); _I.append(_x); _st.extend(e.other_vert(_x) for e in _x.link_edges)
        _P = np.array([q.co[:] for q in _I]); _c = _P.mean(0)
        if len(_I) < 1000 and abs(_c[0]) < 0.01 and any(_ya < _c[1] < _yb and _P[:, 2].max() < _zm for _ya, _yb, _zm in _zonas):
            _fuera += _I
    bmesh.ops.delete(_bm, geom=_fuera, context='VERTS')
    _bm.to_mesh(me); _bm.free()
    print('[pez] pegote del vientre quitado: %d vertices' % len(_fuera))
# pico de la PIEL colgando en la linea media, detras de las pelvicas (colt: un piquito doble entre las dos aletas).
# No es pieza suelta: se borran sus caras y el corte que deja en el vientre se tapa.
if PF.get('espina'):
    _y0, _y1, _zt, _xm = PF['espina']
    _bm = bmesh.new(); _bm.from_mesh(me); _bm.verts.ensure_lookup_table()
    _dentro = lambda q: _y0 < q.co.y < _y1 and q.co.z < _zt and abs(q.co.x) < _xm
    _caras = [f for f in _bm.faces if all(_dentro(q) for q in f.verts)]
    bmesh.ops.delete(_bm, geom=_caras, context='FACES_ONLY')
    _sueltos = [q for q in _bm.verts if not q.link_faces]
    bmesh.ops.delete(_bm, geom=_sueltos, context='VERTS')
    _abiertas = [e for e in _bm.edges if len(e.link_faces) == 1 and all(_y0 - 0.02 < q.co.y < _y1 + 0.02 and abs(q.co.x) < _xm + 0.02 for q in e.verts)]
    _tapa = bmesh.ops.holes_fill(_bm, edges=_abiertas, sides=0)['faces']
    bmesh.ops.triangulate(_bm, faces=_tapa)
    _bm.to_mesh(me); _bm.free()
    print('[pez] pico del vientre quitado: %d caras, %d aristas tapadas' % (len(_caras), len(_abiertas)))
# los lobulos de atras de las dos PELVICAS se doblan hacia dentro y se juntan bajo el vientre: una sola lamina de lado
# a lado. Se abre un hueco en el eje (por debajo del vientre) y cada aleta queda suelta; las migas que queden en el
# hueco (piezas pequenas) fuera.
if PF.get('pel_hueco'):
    _y0, _y1, _zt, _xm = PF['pel_hueco']
    _bm = bmesh.new(); _bm.from_mesh(me); _bm.verts.ensure_lookup_table()
    # la lamina son triangulos grandes (del eje a |x| 0.1): se cortan por los planos x = +-hueco y se quita lo de en medio
    def _zona():
        return [f for f in _bm.faces if _y0 < f.calc_center_median().y < _y1 and all(q.co.z < _zt for q in f.verts)]
    for _sx in (1, -1):
        _z = _zona()
        _g = list({q for f in _z for q in f.verts}) + list({e for f in _z for e in f.edges}) + _z
        bmesh.ops.bisect_plane(_bm, geom=_g, plane_co=(_sx * _xm, 0, 0), plane_no=(1, 0, 0))
    _caras = [f for f in _zona() if abs(f.calc_center_median().x) < _xm]
    bmesh.ops.delete(_bm, geom=_caras, context='FACES_ONLY')
    bmesh.ops.delete(_bm, geom=[q for q in _bm.verts if not q.link_faces], context='VERTS')
    _bm.verts.ensure_lookup_table()
    _vis, _migas = set(), []
    for _v in _bm.verts:
        if _v.index in _vis:
            continue
        _st, _I = [_v], []
        while _st:
            _x = _st.pop()
            if _x.index in _vis:
                continue
            _vis.add(_x.index); _I.append(_x); _st.extend(e.other_vert(_x) for e in _x.link_edges)
        _c = np.mean([q.co[:] for q in _I], 0)
        if len(_I) < 200 and _y0 - 0.02 < _c[1] < _y1 + 0.02 and abs(_c[0]) < _xm + 0.03 and _c[2] < _zt + 0.02:
            _migas += _I
    bmesh.ops.delete(_bm, geom=_migas, context='VERTS')
    _bm.to_mesh(me); _bm.free()
    print('[pez] hueco entre las pelvicas: %d caras, %d migas' % (len(_caras), len(_migas)))
BONES = [("root", (0, 0.10, 0.0), (0, -0.25, 0.0), None)]
_padre = {"hips": "root", "spine": "hips", "neck": "spine", "head": "neck", "jaw": "head", "tail1": "hips",
          "tail2": "tail1", "tail3": "tail2", "tail4": "tail3", "tail5": "tail4", "cola_inf": "tail2"}
BONES += [(n, h, t, _padre[n]) for n, h, t in PF['bones']]
_A = PF['alas']
for side, sx in (("L", 1), ("R", -1)):
    m = lambda p: (p[0] * sx, p[1], p[2])
    BONES += [
        (f"ala1.{side}", m(_A[0]), m(_A[1]), "spine"),
        (f"ala2.{side}", m(_A[1]), m(_A[2]), f"ala1.{side}"),
        (f"ala3.{side}", m(_A[2]), m(_A[3]), f"ala2.{side}"),
        (f"aleta_pel.{side}", m(PF['pelvica'][0]), m(PF['pelvica'][1]), "hips"),
    ]

arm_data = bpy.data.armatures.new("Pez_rig")
arm = bpy.data.objects.new("Pez_rig", arm_data)
scn.collection.objects.link(arm)
for o in bpy.context.selected_objects:
    o.select_set(False)
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
ebs = {}
for n, h, t, par in BONES:
    eb = arm_data.edit_bones.new(n)
    eb.head, eb.tail = Vector(h), Vector(t)
    eb.roll = 0.0
    ebs[n] = eb
for n, h, t, par in BONES:
    if par:
        ebs[n].parent = ebs[par]
        ebs[n].use_connect = (Vector(ebs[par].tail) - Vector(h)).length < 1e-4
bpy.ops.object.mode_set(mode='OBJECT')
arm.show_in_front = True
arm_data.display_type = 'STICK'
# el pez no tiene patas: sin hueso 'cog' (asi el ragdoll del duelo no intenta montarle patas)
arm['criatura'] = 'pez'

# ------------------------------------------------------------------ islas ----
bm = bmesh.new()
bm.from_mesh(me)
bm.verts.ensure_lookup_table()
seen, islands = set(), []
for v in bm.verts:
    if v.index in seen:
        continue
    stack, isl = [v], []
    while stack:
        x = stack.pop()
        if x.index in seen:
            continue
        seen.add(x.index)
        isl.append(x.index)
        stack.extend(e.other_vert(x) for e in x.link_edges)
    islands.append(isl)
bm.free()
islands.sort(key=len, reverse=True)
V = np.array([v.co[:] for v in me.vertices])
main = np.zeros(len(V), bool)
main[islands[0]] = True


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ------------------------------------------------- linea de la boca (z por y) ----
# por rodajas del pico: el mayor hueco en z entre el pico de arriba y la mandibula
ys_m, zs_m = [], []
for y in np.arange(-1.0, -0.5, 0.02):
    s = V[main & (np.abs(V[:, 1] - y) < 0.012) & (np.abs(V[:, 0]) < 0.09)][:, 2]
    if len(s) < 6:
        continue
    s = np.sort(s)
    i = int(np.argmax(np.diff(s)))
    if s[i + 1] - s[i] > 0.015:
        ys_m.append(y)
        zs_m.append((s[i] + s[i + 1]) / 2)
ys_m, zs_m = np.array(ys_m), np.array(zs_m)
if PF.get('linea_boca'):                         # (oscuro) medida a mano: detras del morro el hueco mayor es el del ojo
    ys_m, zs_m = np.array([p[0] for p in PF['linea_boca']]), np.array([p[1] for p in PF['linea_boca']])
# detras de la comisura (bajo el ojo) el "hueco" ya no es la boca sino pliegues de la mejilla: fuera
ok = ys_m <= PF['boca']
ys_m, zs_m = ys_m[ok], zs_m[ok]
print('[pez] linea de la boca:', ' '.join('%.2f:%.3f' % p for p in zip(ys_m, zs_m)))
y_comisura = float(ys_m.max())


def z_boca(y):
    return np.interp(y, ys_m, zs_m)


# --------------------------------------------------------------- pesos ----
NB = [b[0] for b in BONES]
W = np.zeros((len(V), len(NB)))
col = {n: i for i, n in enumerate(NB)}
x, y, z = V[:, 0], V[:, 1], V[:, 2]
s = np.abs(x)

# 1) cuerpo: tubo pesado a lo largo de Y con mezcla suave en las articulaciones
CADENA = ["head", "neck", "spine", "hips", "tail1", "tail2", "tail3", "tail4", "tail5"]
JUNTAS = PF['juntas']
ANCHO = [0.05, 0.05, 0.08, 0.08, 0.05, 0.05, 0.05, 0.05]
cuerpo = np.zeros((len(V), len(CADENA)))
prev = np.ones(len(V))
for k, (j, a) in enumerate(zip(JUNTAS, ANCHO)):
    t = smooth(j - a, j + a, y)                  # 0 antes de la junta, 1 despues
    cuerpo[:, k] = prev * (1 - t)
    prev = prev * t
cuerpo[:, -1] = prev
cuerpo /= cuerpo.sum(1, keepdims=True)

# 2) mandibula: por debajo de la linea de la boca. Detras de la comisura solo la garganta (lo bajo),
#    que se desvanece hacia el cuello; la mejilla y el ojo se quedan en la cabeza
zb = z_boca(np.clip(y, ys_m.min(), ys_m.max()))
z_com = float(zs_m[np.argmax(ys_m)])
f_jaw = smooth(zb + 0.012, zb - 0.012, z) * smooth(y_comisura + 0.04, y_comisura, y)
gar = smooth(z_com - 0.01, z_com - 0.08, z) * smooth(JUNTAS[0] + 0.02, y_comisura + 0.02, y) * (y >= y_comisura)
f_jaw = np.maximum(f_jaw, gar)
# 3) alas: lejos del eje y por encima del centro del cuerpo, en la zona de los hombros
zc = np.interp(y, *PF['zc'])
ya0, ya1, s0, s1, j1, j2 = PF['ala']
f_ala = smooth(s0, s1, s) * smooth(zc - 0.06, zc + 0.02, z) * smooth(ya0, ya0 + 0.1, y) * smooth(ya1, ya1 - 0.1, y)
ala = np.stack([1 - smooth(j1 - 0.03, j1 + 0.03, s), smooth(j1 - 0.03, j1 + 0.03, s) * (1 - smooth(j2 - 0.03, j2 + 0.03, s)),
                smooth(j2 - 0.03, j2 + 0.03, s)], 1)
# 4) aletas pelvicas: por debajo del vientre, a los lados, en el centro del cuerpo
zv, py0, py1 = PF['pel']
f_pel = smooth(0.035, 0.07, s) * smooth(zv + 0.025, zv - 0.03, z) * smooth(py0 - 0.03, py0 + 0.03, y) * smooth(py1 + 0.03, py1 - 0.03, y) * (1 - f_ala)
lado_pel = (x >= 0).astype(float)
if PF.get('pel_eje'):
    # (colt) el lobulo de atras de la pelvica se curva hasta el eje: sin esto se queda pegado a las caderas y no
    # aletea. Solo la piel PRINCIPAL (las piezas sueltas, como la aleta anal, siguen con la regla de antes) y solo
    # bien por debajo del vientre; en el eje el peso se reparte entre las dos aletas
    _bm = bmesh.new(); _bm.from_mesh(me); _bm.verts.ensure_lookup_table()
    _vis = np.zeros(len(V), bool); _islas = []
    for _v in _bm.verts:
        if _vis[_v.index]:
            continue
        _st, _I = [_v], []
        _vis[_v.index] = True
        while _st:
            _q = _st.pop(); _I.append(_q.index)
            for _e in _q.link_edges:
                _o = _e.other_vert(_q)
                if not _vis[_o.index]:
                    _vis[_o.index] = True; _st.append(_o)
        _islas.append(_I)
    _bm.free()
    principal = np.zeros(len(V), bool); principal[max(_islas, key=len)] = True
    f_eje = smooth(zv - 0.03, zv - 0.07, z) * smooth(py0 - 0.03, py0 + 0.03, y) * smooth(py1 + 0.03, py1 - 0.03, y) * (1 - f_ala) * principal
    f_pel = np.maximum(f_pel, f_eje)
    lado_pel = smooth(-0.01, 0.01, x)
# 5) lobulo inferior de la cola
if PF['cinf']:
    zl, yl = PF['cinf']
    f_cinf = smooth(zl + 0.025, zl - 0.03, z) * smooth(yl - 0.03, yl + 0.03, y)
else:                                            # sin lobulo aparte: la aleta de la cola va con la cola
    f_cinf = np.zeros(len(V))

resto = np.clip(1 - f_jaw - f_ala - f_pel - f_cinf, 0, 1)
for k, n in enumerate(CADENA):
    W[:, col[n]] += cuerpo[:, k] * resto
W[:, col["jaw"]] += f_jaw
izq = x >= 0
for k in range(3):
    W[:, col[f"ala{k + 1}.L"]] += f_ala * ala[:, k] * izq
    W[:, col[f"ala{k + 1}.R"]] += f_ala * ala[:, k] * ~izq
W[:, col["aleta_pel.L"]] += f_pel * lado_pel
W[:, col["aleta_pel.R"]] += f_pel * (1 - lado_pel)
W[:, col["cola_inf"]] += f_cinf

# 6) piezas sueltas de la CABEZA rigidas: ojos -> cabeza, lengua/dientes de abajo -> mandibula.
#    (las del resto del cuerpo, como crestas y velas, se quedan con los pesos por zonas)
rig_n = {"head": 0, "jaw": 0}
for isl in islands[1:]:
    c = V[isl].mean(0)
    if PF.get('cadena') and len(isl) <= 260 and PF['cadena'][0] < c[1] < PF['cadena'][1] and c[2] > PF['cadena'][2]:
        W[isl] = 0.0                              # eslabon de la cadena del cuello: con la cabeza
        W[isl, col["head"]] = 1.0
        rig_n["head"] += 1
        continue
    if c[1] > JUNTAS[0] + 0.05:
        continue
    ojo = len(isl) >= 80 and np.ptp(V[isl], 0).max() < 0.1
    if ojo or c[1] > y_comisura + 0.08:            # fondo de la boca (junto a la comisura): segun la altura
        b = "head"
    else:
        b = "jaw" if c[2] < z_boca(c[1]) else "head"
    W[isl] = 0.0
    W[isl, col[b]] = 1.0
    rig_n[b] += 1
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
print('[pez] piezas rigidas', rig_n)

# --------------------------------------------------- volcar a vertex groups ----
for g in list(ob.vertex_groups):
    ob.vertex_groups.remove(g)
grupos = {n: ob.vertex_groups.new(name=n) for n in NB if n != "root"}
for n, g in grupos.items():
    w = W[:, col[n]]
    for i in np.nonzero(w > 0.005)[0]:
        g.add([int(i)], float(w[i]), 'REPLACE')
ob.parent = arm
mod = ob.modifiers.new("Armature", 'ARMATURE')
mod.object = arm
print('[pez] huesos %d, sin peso %d' % (len(NB), int((W.sum(1) < 0.5).sum())))
for n in NB:
    print('   %-12s %5d verts' % (n, int((W[:, col[n]] > 0.5).sum())))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
