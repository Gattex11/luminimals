"""Hace la MALLA del dino simetrica de verdad (lo que se hace en produccion):

  1. endereza la punta de la cola (gira el gancho lateral hacia el eje)
  2. centra en x=0 las piezas sueltas que estan casi en el eje (pincho de la frente...)
  3. corta por x=0, borra el lado x<0 y lo sustituye por el espejo del lado x>0,
     con las MISMAS UV (textura espejada = simetrica por construccion) y los pesos
     .L <-> .R intercambiados. Suelda la costura.

Uso: blender --background <archivo.blend> --python malla_simetrica.py
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix

ob = next((o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.type == 'ARMATURE'), None)
if ob is None:   # modelo sin esqueleto (p. ej. recien salido de Tripo): la malla mas grande
    ob = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
me = ob.data
assert not me.shape_keys

import sys
_a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
LADO = _a[0] if _a else 'der'
PIV_Y_ARG = float(_a[1]) if len(_a) > 1 else 1.0
Z_COLA = float(_a[3]) if len(_a) > 3 else -1e9   # solo lo que esta por encima cuenta para el centro de la cola (sin patas)      # donde empieza la cola que hay que enderezar      # lado que se CONSERVA: 'der' (x<0, tiene el globo ocular) o 'izq'

bm = bmesh.new()
bm.from_mesh(me)
bm.verts.ensure_lookup_table()

# --- 0. (opcional, 'eje') ENDEREZAR LA LINEA CENTRAL: si la cabeza o el cuerpo estan algo girados o
#     desplazados, al espejar por x=0 salen dos medio-hocicos que no casan (parece que tiene dos cabezas).
#     Por rodajas: el centro se mide con la parte de ARRIBA (lomo/cabeza: los pares de cuernos y pinchos
#     se compensan) y se lleva al eje. La cola la endereza despues el paso 1.
if len(_a) > 4 and _a[4] == 'eje':
    import numpy as _np
    _V = _np.array([v.co[:] for v in bm.verts])
    _ys = _np.arange(_V[:, 1].min(), PIV_Y_ARG + 0.09, 0.02)
    _cs = []
    for _y in _ys:
        _s = _V[_np.abs(_V[:, 1] - _y) < 0.015]
        if len(_s) < 10:
            _cs.append(_np.nan); continue
        _top = _s[_s[:, 2] > _s[:, 2].max() - 0.05]
        _cs.append((_top[:, 0].min() + _top[:, 0].max()) / 2 if len(_top) >= 30 else _np.nan)
    _cs = _np.array(_cs)
    _ok = ~_np.isnan(_cs)
    _cs = _np.interp(_ys, _ys[_ok], _cs[_ok])
    _cs = _np.array([_np.median(_cs[max(0, i - 2):i + 3]) for i in range(len(_cs))])     # sin picos
    _cs = _np.convolve(_np.pad(_cs, 2, mode='edge'), _np.ones(5) / 5, 'valid')          # suave
    _y_fin = PIV_Y_ARG - 0.06                      # donde la cola empieza a salir del cuerpo
    for v in bm.verts:
        _t = 1.0 if v.co.y <= _y_fin else max(0.0, 1.0 - (v.co.y - _y_fin) / 0.05)
        v.co.x -= float(_np.interp(v.co.y, _ys, _cs)) * _t
    print('[malla] linea central enderezada: desvio max %.3f (cabeza %.3f)' % (float(_np.max(_np.abs(_cs))), float(_cs[0])))

if LADO == 'der':
    # volteo previo en x (con pesos .L<->.R) para conservar el lado x<0 con el mismo codigo
    _n = [g.name for g in ob.vertex_groups]
    _i = {n: k for k, n in enumerate(_n)}
    _sw = {k: _i.get(n[:-2] + ('.R' if n.endswith('.L') else '.L'), k) if n[-2:] in ('.L', '.R') else k
           for k, n in enumerate(_n)}
    _dl = bm.verts.layers.deform.verify()
    for v in bm.verts:
        v.co.x = -v.co.x
        w = dict(v[_dl]); v[_dl].clear()
        for g, val in w.items():
            v[_dl][_sw[g]] = val
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    print('[malla] se conserva el lado x<0 (globo ocular)')


def corte(y0):
    vs = [v for v in bm.verts if y0 - 0.05 < v.co.y <= y0 + 0.05 and v.co.z > Z_COLA]
    return (min(v.co.x for v in vs) + max(v.co.x for v in vs)) / 2 if vs else 0.0


# --- 1. punta de la cola: girar el gancho alrededor de un eje vertical
PIV_Y = PIV_Y_ARG
piv = Vector((corte(PIV_Y), PIV_Y, 0))
punta = [v for v in bm.verts if v.co.y > PIV_Y + 0.05]
if punta:
    c = sum((v.co for v in punta), Vector()) / len(punta)
    ang = math.atan2(c.x - piv.x, c.y - piv.y)          # cuanto se desvia hacia un lado
    for v in bm.verts:
        if v.co.y <= PIV_Y:
            continue
        t = min((v.co.y - PIV_Y) / 0.08, 1.0)
        a = ang * t * t * (3 - 2 * t)          # giro antihorario: lleva el gancho hacia +y
        d = v.co - piv
        v.co.x = piv.x + d.x * math.cos(a) - d.y * math.sin(a)
        v.co.y = piv.y + d.x * math.sin(a) + d.y * math.cos(a)
        v.co.x -= piv.x * (1 - (1 - t))                  # lleva el pivote al eje
    print('[malla] punta de la cola girada %.1f grados' % math.degrees(ang))
    # lo que sigue curvado tras el giro: centrar rodaja a rodaja (si no, al espejar sale una Y)
    import numpy as np
    ymax = max(v.co.y for v in bm.verts)
    Y_INI = PIV_Y - 0.06
    ys = np.arange(Y_INI, ymax + 0.02, 0.02)
    VV = np.array([v.co[:] for v in bm.verts])
    cs = [0.0] * len(ys)
    c, medio = None, 0.05
    for i in range(len(ys) - 1, -1, -1):              # de la punta hacia el cuerpo
        s_ = VV[(np.abs(VV[:, 1] - ys[i]) < 0.012) & (VV[:, 2] > 0.04)]
        if c is not None:
            s_ = s_[np.abs(s_[:, 0] - c) < max(0.07, 1.5 * medio)]
        if len(s_) >= 4:
            c = (s_[:, 0].min() + s_[:, 0].max()) / 2
            medio = (s_[:, 0].max() - s_[:, 0].min()) / 2
        cs[i] = c if c is not None else 0.0
    cs = np.convolve(np.pad(cs, 2, mode='edge'), np.ones(5) / 5, 'valid')
    for v in bm.verts:
        if v.co.y > Y_INI:
            t = min((v.co.y - Y_INI) / 0.05, 1.0)
            v.co.x -= float(np.interp(v.co.y, ys, cs)) * t
    print('[malla] punta centrada, desvio max %.3f' % float(np.max(np.abs(cs))))

# --- 2. piezas sueltas casi centradas -> al eje
islas, visto = [], set()
for v in bm.verts:
    if v.index in visto:
        continue
    pila, isla = [v], []
    visto.add(v.index)
    while pila:
        x = pila.pop()
        isla.append(x)
        for e in x.link_edges:
            o = e.other_vert(x)
            if o.index not in visto:
                visto.add(o.index)
                pila.append(o)
    islas.append(isla)
cuerpo = max(islas, key=len)
n_c = 0
n_l = 0
y_min_m = min(v.co.y for v in bm.verts)
y_max_m = max(v.co.y for v in bm.verts)
centrales, protegidos, borrar_boca = [], set(), []
for isla in islas:
    if isla is cuerpo or len(isla) >= len(cuerpo) * 0.2:
        continue
    xs = [v.co.x for v in isla]
    cx = (min(xs) + max(xs)) / 2
    ancho = max(xs) - min(xs)
    cy = sum(v.co.y for v in isla) / len(isla)
    if cy < y_min_m + 0.18 * (y_max_m - y_min_m):
        # DIENTES (piezas de la boca): NUNCA se cortan por el centro (saldrian con dos puntas o
        # desaparecerian). Enteros: en el lado que se conserva -> se espejan enteros; en el otro -> fuera
        # (los cubre el espejo); justo en el centro -> se centran y se quedan UNICOS (sin espejar)
        if abs(cx) <= 0.004:
            for v in isla:
                v.co.x -= cx
            centrales.append(isla)
            protegidos.update(isla)
        elif cx < 0:
            borrar_boca += isla
        else:
            protegidos.update(isla)
        n_l += 1
        continue
    # resto de piezas: solo las que CRUZAN el eje y estan casi centradas (un pincho del lomo) se centran
    if min(xs) < -1e-4 and max(xs) > 1e-4 and abs(cx) < ancho * 0.35 and abs(cx) > 1e-4:
        for v in isla:
            v.co.x -= cx
        n_c += 1
print('[malla] piezas centradas:', n_c, ' dientes tratados enteros:', n_l, ' (unicos en el centro: %d)' % len(centrales))
bmesh.ops.delete(bm, geom=borrar_boca, context='VERTS')
en_centro = {v for isla in centrales for v in isla}

# --- 3. cortar, borrar x<0, espejar (sin tocar los dientes protegidos)
geom = [v for v in bm.verts if v not in protegidos]
geom += [e for e in bm.edges if e.verts[0] not in protegidos]
geom += [f for f in bm.faces if f.verts[0] not in protegidos]
bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, 0), plane_no=(1, 0, 0), dist=1e-5)
for v in bm.verts:
    if abs(v.co.x) < 1e-5 and v not in protegidos:
        v.co.x = 0.0
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < -1e-5 and v not in protegidos], context='VERTS')

# pesos: .L <-> .R
nombres = [g.name for g in ob.vertex_groups]
idx = {n: i for i, n in enumerate(nombres)}
def gemelo(n):
    if n.endswith('.L'):
        return n[:-2] + '.R'
    if n.endswith('.R'):
        return n[:-2] + '.L'
    return n
swap = {i: idx.get(gemelo(n), i) for i, n in enumerate(nombres)}
deform = bm.verts.layers.deform.verify()

dup = bmesh.ops.duplicate(bm, geom=[v for v in bm.verts if v not in en_centro] +
                         [e for e in bm.edges if e.verts[0] not in en_centro] +
                         [f for f in bm.faces if f.verts[0] not in en_centro])
nuevos = [e for e in dup['geom'] if isinstance(e, bmesh.types.BMVert)]
caras = [e for e in dup['geom'] if isinstance(e, bmesh.types.BMFace)]
bmesh.ops.scale(bm, vec=(-1, 1, 1), verts=nuevos)
bmesh.ops.reverse_faces(bm, faces=caras)
for v in nuevos:
    w = dict(v[deform])
    v[deform].clear()
    for g, val in w.items():
        v[deform][swap[g]] = val

# soldar la costura
costura = [v for v in bm.verts if v.co.x == 0.0]
bmesh.ops.remove_doubles(bm, verts=costura, dist=1e-5)
bm.normal_update()
bm.to_mesh(me)
bm.free()
me.update()

# comprobacion: cada vertice tiene su espejo
from mathutils.kdtree import KDTree
kd = KDTree(len(me.vertices))
for v in me.vertices:
    kd.insert(v.co, v.index)
kd.balance()
peor = max(kd.find(Vector((-v.co.x, v.co.y, v.co.z)))[2] for v in me.vertices)
print('[malla] vertices:', len(me.vertices), 'asimetria maxima:', peor)
OUT = _a[2] if len(_a) > 2 else None
if OUT:
    bpy.ops.wm.save_as_mainfile(filepath=OUT)
else:
    bpy.ops.wm.save_mainfile()
