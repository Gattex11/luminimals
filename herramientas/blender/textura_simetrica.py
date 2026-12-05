"""Hace SIMETRICAS las texturas del dino (albedo + emision): cada texel del lado
que se descarta copia el color de su punto gemelo (x -> -x) de la superficie.

Uso: blender --background <archivo.blend> --python textura_simetrica.py -- [lado] [dir_previews]
  lado = 'izq' (conserva x>0, por defecto) o 'der' (conserva x<0)
Funciona en el espacio de la malla en reposo; no depende de como esten las UV.
"""
import bpy, sys, os, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
LADO = args[0] if args else 'izq'
PREV = args[1] if len(args) > 1 else None
BANDA = 0.012          # fundido en la linea central (unidades del objeto)
MAXD = 0.15            # distancia maxima al punto gemelo (la malla de Tripo no es simetrica exacta)
DEBUG = os.environ.get('SIM_DEBUG') == '1'   # pinta de magenta lo que no se copia
MIN_DOT = 0.2          # el gemelo debe mirar mas o menos hacia el mismo lado

ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.type == 'ARMATURE')
me = ob.data
me.calc_loop_triangles()
uvl = me.uv_layers.active.data
V = [v.co.copy() for v in me.vertices]
tris = [(t.vertices[:], [uvl[l].uv.copy() for l in t.loops]) for t in me.loop_triangles]
# --- piezas sueltas (cuerpo, pinchos, garras, dientes...): cada una busca su
#     gemelo SOLO en su pieza espejo, si no un pincho central acabaria cogiendo
#     el color de la piel de al lado.
par = list(range(len(V)))
def raiz(i):
    while par[i] != i:
        par[i] = par[par[i]]; i = par[i]
    return i
for vi, _ in tris:
    a = raiz(vi[0])
    for j in vi[1:]:
        b = raiz(j)
        if a != b:
            par[b] = a
isla_de_tri = [raiz(vi[0]) for vi, _ in tris]
islas = {}
for ti, r in enumerate(isla_de_tri):
    islas.setdefault(r, []).append(ti)
cen = {}
for r, ts in islas.items():
    pts = [V[i] for ti in ts for i in tris[ti][0]]
    cen[r] = sum(pts, Vector()) / len(pts)
bvh_isla = {r: (BVHTree.FromPolygons(V, [tris[ti][0] for ti in ts]), ts) for r, ts in islas.items()}
espejo = {}
for r, c in cen.items():
    # la pieza espejo: la que mejor SE SOLAPA con esta pieza reflejada
    # (distancia media de sus vertices reflejados a la superficie candidata,
    #  en las dos direcciones, para no confundir un ojo con un pincho)
    vr = list({i for ti in islas[r] for i in tris[ti][0]})
    mir = [Vector((-V[i].x, V[i].y, V[i].z)) for i in vr]
    def coste(q):
        bq = bvh_isla[q][0]
        ida = sum((bq.find_nearest(p)[0] - p).length for p in mir) / len(mir)
        vq = list({i for ti in islas[q] for i in tris[ti][0]})
        br = bvh_isla[r][0]
        vuelta = sum((br.find_nearest(Vector((-V[i].x, V[i].y, V[i].z)))[0] - Vector((-V[i].x, V[i].y, V[i].z))).length
                     for i in vq) / len(vq)
        return ida + vuelta
    cands = sorted(cen, key=lambda q: (cen[q] - Vector((-c.x, c.y, c.z))).length)[:6]
    espejo[r] = min(cands, key=coste)
    if coste(espejo[r]) > 0.2:          # sin gemelo claro (cuerno fusionado, cola curvada): no se toca
        espejo[r] = None
    if espejo[r] is not None and espejo[r] != r:
        print('[sim] pieza', len(islas[r]), 'tris en', tuple(round(x, 2) for x in c), '-> espejo en',
              tuple(round(x, 2) for x in cen[espejo[r]]), 'coste', round(coste(espejo[r]), 4))
CUERPO = max(islas, key=lambda r: len(islas[r]))
print('[sim] piezas', len(islas))
sgn = 1.0 if LADO == 'izq' else -1.0

imgs = {}
for n in ob.active_material.node_tree.nodes:
    if n.type == 'TEX_IMAGE' and n.image:
        imgs[n.image.name] = n.image


def sample(px, w, h, uv):
    """bilineal con repeticion"""
    x = uv[0] * w - 0.5
    y = uv[1] * h - 0.5
    x0, y0 = math.floor(x), math.floor(y)
    fx, fy = x - x0, y - y0
    c = 0
    for dx, dy, wt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        c = c + wt * px[(y0 + dy) % h, (x0 + dx) % w]
    return c


def simetrizar(img):
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    out = px.copy()
    hecho = np.zeros((h, w), bool)
    st = dict(copiado=0, sin_gemelo=0, lejos=0, normal=0, rojo=0)
    por_isla = {}
    def cuenta(k, r):
        st[k] += 1
        if DEBUG and k in ('normal', 'sin_gemelo', 'lejos'):
            out[ty, tx] = (1, 0, 1, 1)
        por_isla.setdefault(r, dict(st0)).__setitem__(k, por_isla.setdefault(r, dict(st0))[k] + 1)
    st0 = dict(st)
    for ti, (vi, uvs) in enumerate(tris):
        P = [V[i] for i in vi]
        # caja del triangulo en texels
        us = [u.x * w for u in uvs]; vs = [u.y * h for u in uvs]
        x0, x1 = max(int(min(us)) - 1, 0), min(int(max(us)) + 2, w)
        y0, y1 = max(int(min(vs)) - 1, 0), min(int(max(vs)) + 2, h)
        if x1 <= x0 or y1 <= y0:
            continue
        a, b, c = (Vector((u.x, u.y, 0)) for u in uvs)
        d = (b - a).cross(c - a).z
        if abs(d) < 1e-12:
            continue
        for ty in range(y0, y1):
            for tx in range(x0, x1):
                if hecho[ty, tx]:
                    continue
                q = Vector(((tx + 0.5) / w, (ty + 0.5) / h, 0))
                l1 = (b - q).cross(c - q).z / d
                l2 = (c - q).cross(a - q).z / d
                l3 = 1 - l1 - l2
                if min(l1, l2, l3) < -0.02:
                    continue
                p = P[0] * l1 + P[1] * l2 + P[2] * l3
                hecho[ty, tx] = True
                r_ = isla_de_tri[ti]
                # un pincho de la linea central es su propio espejo, pero puede estar algo
                # desplazado del centro: se refleja sobre SU eje, no sobre x=0
                propio = espejo[r_] == r_ and r_ != CUERPO
                eje = cen[r_].x if propio else 0.0
                banda = 0.002 if propio else BANDA
                s = (p.x - eje) * sgn
                if s >= banda:
                    continue                      # lado que se conserva
                if espejo[r_] is None:
                    cuenta('sin_gemelo', r_)
                    continue
                m = Vector((2 * eje - p.x, p.y, p.z))
                bvh, ts = bvh_isla[espejo[isla_de_tri[ti]]]
                hit = bvh.find_nearest(m)
                if hit[0] is None:
                    continue
                loc, nrm, fi, dist = hit
                # el gemelo tiene que estar cerca y mirar hacia el mismo lado (reflejado);
                # si no (p.ej. el ojo junto a un cuerno fusionado), se queda como estaba
                nt = (P[1] - P[0]).cross(P[2] - P[0]).normalized()
                if dist > MAXD:
                    cuenta('lejos', isla_de_tri[ti])
                    continue
                # solo en el cuerpo: en pinchos/dientes (caras planas e irregulares) partiria la pieza en dos
                nm = Vector((-nt.x, nt.y, nt.z))
                if isla_de_tri[ti] == CUERPO and nm.dot(nrm) < MIN_DOT:
                    # plan B: el mas cercano cae en otro pliegue -> rayo por la normal reflejada
                    ok = False
                    for o, dd in ((m + nm * 0.12, -nm), (m - nm * 0.12, nm)):
                        h2 = bvh.ray_cast(o, dd, 0.3)
                        if h2[0] is not None and h2[1].dot(nm) >= MIN_DOT and (h2[0] - m).length <= MAXD:
                            loc, nrm, fi = h2[0], h2[1], h2[2]
                            ok = True
                            break
                    if not ok:
                        cuenta('normal', isla_de_tri[ti])
                        continue
                fi = ts[fi]
                vj, uvj = tris[fi]
                Pj = [V[i] for i in vj]
                uvm = barycentric_transform(loc, *Pj, *(Vector((u.x, u.y, 0)) for u in uvj))
                if uvm.x != uvm.x or uvm.y != uvm.y:   # triangulo aplastado -> UV del vertice
                    uvm = Vector((uvj[0].x, uvj[0].y, 0))
                col = sample(px, w, h, (uvm.x, uvm.y))
                # el rojo (ojos, boca) no pisa la piel verde ni al reves: evita manchas en los bordes
                rojo = lambda q: q[0] > 0.35 and q[0] > 1.8 * q[1]
                # igual con el hueso: un pincho/cuerno fusionado a la cabeza no coge piel verde
                hueso = lambda q: q[0] >= q[1] >= q[2] and q[0] - q[2] > 0.06 and q[1] > 0.75 * q[0] and q[0] > 0.3
                if img.name.endswith('albedo') and hueso(px[ty, tx]) and not hueso(col):
                    cuenta('rojo', isla_de_tri[ti])
                    continue
                if img.name.endswith('albedo') and rojo(col) != rojo(px[ty, tx]):
                    cuenta('rojo', isla_de_tri[ti])
                    continue
                cuenta('copiado', isla_de_tri[ti])
                k = 1.0 if s <= -banda else 0.5 - 0.5 * s / banda     # fundido en el centro
                out[ty, tx] = px[ty, tx] * (1 - k) + col * k
    # rellena 4 px alrededor de las islas para que el mipmap no traiga el color viejo
    for _ in range(4):
        borde = ~hecho
        acc = np.zeros_like(out); cnt = np.zeros((h, w, 1), np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            m = np.roll(hecho, (dy, dx), (0, 1))
            acc += np.roll(out, (dy, dx), (0, 1)) * m[..., None]
            cnt += m[..., None]
        nuevo = borde & (cnt[..., 0] > 0)
        out[nuevo] = acc[nuevo] / cnt[nuevo]
        hecho |= nuevo
    img.pixels = out.ravel()
    img.pack()
    if PREV:
        img2 = img.copy()
        img2.filepath_raw = os.path.join(PREV, f'sim_{img.name}.png')
        img2.file_format = 'PNG'
        img2.save()
    print('[sim]', img.name, w, h, st)
    for r, d in sorted(por_isla.items(), key=lambda kv: -sum(v for k, v in kv[1].items() if k != 'copiado')):
        malos = sum(v for k, v in d.items() if k != 'copiado')
        if malos > 50:
            print('[isla]', len(islas[r]), 'tris centro', tuple(round(x, 2) for x in cen[r]),
                  'espejo', None if espejo[r] is None else tuple(round(x, 2) for x in cen[espejo[r]]), d)


def piezas_hueso(img):
    """pinchos, cuernos, dientes y garras sueltos: color hueso LIMPIO y simetrico
    (mediana de la pieza), mas oscuro en la base y claro en la punta. Quita las
    sombras pintadas por Tripo, que eran distintas en cada lado."""
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    cuerpo = bvh_isla[CUERPO][0]
    n_piezas = 0
    for r, ts in islas.items():
        if r == CUERPO:
            continue
        # texels de la pieza + su altura sobre el cuerpo
        texels = []
        for ti in ts:
            vi, uvs = tris[ti]
            P = [V[i] for i in vi]
            us = [u.x * w for u in uvs]; vs = [u.y * h for u in uvs]
            a, b, c = (Vector((u.x, u.y, 0)) for u in uvs)
            d = (b - a).cross(c - a).z
            if abs(d) < 1e-12:
                continue
            for ty in range(max(int(min(vs)) - 1, 0), min(int(max(vs)) + 2, h)):
                for tx in range(max(int(min(us)) - 1, 0), min(int(max(us)) + 2, w)):
                    q = Vector(((tx + 0.5) / w, (ty + 0.5) / h, 0))
                    l1 = (b - q).cross(c - q).z / d
                    l2 = (c - q).cross(a - q).z / d
                    if min(l1, l2, 1 - l1 - l2) < -0.05:
                        continue
                    pt = P[0] * l1 + P[1] * l2 + P[2] * (1 - l1 - l2)
                    texels.append((ty, tx, cuerpo.find_nearest(pt)[3]))
        if not texels:
            continue
        cols = np.array([px[ty, tx, :3] for ty, tx, _ in texels])
        med = np.percentile(cols, 70, axis=0)   # tono limpio (sin las sombras pintadas)
        # solo piezas de color hueso (ni verdes ni rojas)
        if not (med[0] >= med[1] >= med[2] and med[0] - med[2] > 0.06 and med[1] > 0.75 * med[0]):
            continue
        alt = np.array([t[2] for t in texels])
        a0, a1 = np.percentile(alt, 5), np.percentile(alt, 95)
        for (ty, tx, d), _ in zip(texels, cols):
            t = np.clip((d - a0) / max(a1 - a0, 1e-4), 0, 1)
            px[ty, tx, :3] = med * (0.82 + 0.26 * t)
        n_piezas += 1
    img.pixels = px.ravel()
    img.pack()
    print('[sim] piezas de hueso limpias:', n_piezas)


def es_hueso(q):
    return q[0] >= q[1] >= q[2] and q[0] - q[2] > 0.06 and q[1] > 0.75 * q[0] and q[0] > 0.25


def es_rojo(q):
    return q[0] > 0.35 and q[0] > 1.8 * q[1]


def es_marron(q):
    """manchas marron/oscuras que pinto Tripo (sombras, suciedad)"""
    return q[0] >= q[1] * 0.95 and q[2] < q[1] * 0.85 and not es_rojo(q)


def limpieza(img, orig):
    """RECREA el cuerpo de forma simetrica por construccion (los dos lados):
    hueso solo donde lo es en el punto Y en su espejo (en la textura original);
    las manchas de un solo lado pasan a piel, y la piel se toma del gemelo."""
    w, h = img.size
    cur = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    out = cur.copy()
    todo = BVHTree.FromPolygons(V, [t[0] for t in tris])
    # tono hueso limpio = el de las piezas sueltas en la textura original
    hueso_cols = []
    hecho = np.zeros((h, w), bool)
    n_h = n_p = 0
    for ti in islas[CUERPO]:
        vi, uvs = tris[ti]
        P = [V[i] for i in vi]
        us = [u.x * w for u in uvs]; vs = [u.y * h for u in uvs]
        a, b, c = (Vector((u.x, u.y, 0)) for u in uvs)
        d = (b - a).cross(c - a).z
        if abs(d) < 1e-12:
            continue
        for ty in range(max(int(min(vs)) - 1, 0), min(int(max(vs)) + 2, h)):
            for tx in range(max(int(min(us)) - 1, 0), min(int(max(us)) + 2, w)):
                if hecho[ty, tx]:
                    continue
                q = Vector(((tx + 0.5) / w, (ty + 0.5) / h, 0))
                l1 = (b - q).cross(c - q).z / d
                l2 = (c - q).cross(a - q).z / d
                if min(l1, l2, 1 - l1 - l2) < -0.02:
                    continue
                hecho[ty, tx] = True
                pt = P[0] * l1 + P[1] * l2 + P[2] * (1 - l1 - l2)
                yo = cur[ty, tx]
                if es_rojo(yo):
                    continue                                   # ojos / boca: intactos
                m = Vector((-pt.x, pt.y, pt.z))
                loc, _, fi, _ = todo.find_nearest(m)
                vj, uvj = tris[fi]
                uvm = barycentric_transform(loc, *[V[i] for i in vj], *(Vector((u.x, u.y, 0)) for u in uvj))
                if uvm.x != uvm.x or uvm.y != uvm.y:   # triangulo aplastado -> UV del vertice
                    uvm = Vector((uvj[0].x, uvj[0].y, 0))
                o_yo = orig[ty, tx]
                o_el = sample(orig, w, h, (uvm.x, uvm.y))
                el = sample(cur, w, h, (uvm.x, uvm.y))
                if es_hueso(o_yo) and es_hueso(o_el):
                    hueso_cols.append((ty, tx))
                    n_h += 1
                elif es_marron(yo) or es_hueso(yo):
                    # mancha de un solo lado -> piel (la del gemelo si es piel)
                    if not (es_marron(el) or es_hueso(el) or es_rojo(el)):
                        out[ty, tx] = el
                        n_p += 1
    # hueso limpio, mismo tono que las piezas sueltas
    if hueso_cols:
        ref = np.array([orig[ty, tx, :3] for ty, tx in hueso_cols])
        tono = np.percentile(ref, 70, axis=0)
        for ty, tx in hueso_cols:
            out[ty, tx, :3] = tono
    img.pixels = out.ravel()
    img.pack()
    print('[sim] limpieza: hueso', n_h, 'manchas -> piel', n_p)


for im in imgs.values():
    orig = np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4)
    simetrizar(im)
    if im.name.endswith('albedo'):
        limpieza(im, orig)
        piezas_hueso(im)
bpy.ops.wm.save_mainfile()
print('[sim] guardado')
