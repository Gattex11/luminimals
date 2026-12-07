"""(SKYLANCE PUP) PIEL SIMETRICA: la cabeza se horneo con una isla de textura por lado y quedaron distintas
(la franja de delante de los ojos, los blancos de la boca). Cada texel del lado x>0 toma el color de su punto
espejo del lado x<0 (que tiene mas resolucion), respecto al EJE real del pez (la malla se tuerce unos cm). Vale para todas las texturas de la piel.
Ademas, MORRO AZUL: la pintura traia una franja blanquecina por encima del pico hasta los ojos; en la mitad de
arriba del morro (por delante de Y_OJOS) se rellena con el azul de alrededor, conservando el relieve pintado.
Solo por encima de la boca; ni ojos ni encias se tocan.
Y SIN MARCAS BLANCAS: en toda la piel, lo casi blanco (vientre, mandibula, barbilla) se tine del azul claro del
vientre, con su relieve; los dientes (junto a lo oscuro de la boca) y los ojos se quedan como estan.
Va DESPUES de pez_cabeza_limpia.py (pup) y antes de pez_anim.py.
Uso: blender --background pez_cabeza.blend --python pez_piel_simetrica.py -- <salida.blend>
"""
import bpy, sys, math
import numpy as np
from mathutils.kdtree import KDTree

OUT = sys.argv[sys.argv.index('--') + 1]
Y_OJOS = -0.44               # por detras de esto no se toca (la cabeza ya tiene su azul)
ANCHO_CUERPO = 0.13          # |x| desde el eje hasta donde es cuerpo (mas alla: alas y aletas pares)
OJO_R = 0.024                # radio alrededor de cada ojo (el iris) que no se toca

ob = bpy.data.objects['Pez']; me = ob.data
arm = bpy.data.objects.get('Pez_rig')
if arm and arm.animation_data:
    arm['_accion'] = arm.animation_data.action.name if arm.animation_data.action else ''
    arm.animation_data.action = None
if arm:
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
me.calc_loop_triangles()
uv = me.uv_layers.active.data
V = np.array([v.co[:] for v in me.vertices])

def imagen_de(mat):
    if mat is None or not mat.use_nodes:
        return None
    for n in mat.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image:
            return n.image
    return None

def suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def rasterizar(img, tris):
    """texel -> (indice de triangulo, baricentricas) para los triangulos dados"""
    W, H = img.size
    tri_id = np.full((H, W), -1, np.int32); bar = np.zeros((H, W, 3), np.float32)
    for t in tris:
        q = np.array([uv[l].uv[:] for l in t.loops]) * (W, H) - 0.5
        x0, y0 = np.floor(q.min(0)).astype(int); x1, y1 = np.ceil(q.max(0)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W - 1), min(y1, H - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        (ax_, ay), (bx, by), (cx, cy) = q
        den = (by - cy) * (ax_ - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        l0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
        l1 = ((cy - ay) * (gx - cx) + (ax_ - cx) * (gy - cy)) / den
        l2 = 1 - l0 - l1
        dentro = (l0 >= -0.01) & (l1 >= -0.01) & (l2 >= -0.01)
        tri_id[gy[dentro], gx[dentro]] = t.index
        bar[gy[dentro], gx[dentro]] = np.stack([l0, l1, l2], -1)[dentro]
    return tri_id, bar

def dilatar(px, cubierto, n=6):
    """rellena el margen de las islas con el color del vecino (sin costuras al hacer mipmaps)"""
    c = cubierto.copy()
    for _ in range(n):
        nuevo = c.copy(); acc = np.zeros_like(px); cnt = np.zeros(c.shape)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            s = np.roll(np.roll(c, dy, 0), dx, 1); sp = np.roll(np.roll(px, dy, 0), dx, 1)
            add = s & ~c
            acc[add] += sp[add]; cnt[add] += 1; nuevo |= add
        f = cnt > 0
        px[f] = acc[f] / cnt[f][:, None]
        c = nuevo
    return px

tris_por_img = {}
for t in me.loop_triangles:
    img = imagen_de(me.materials[t.material_index] if t.material_index < len(me.materials) else None)
    if img is not None:
        tris_por_img.setdefault(img.name, []).append(t)
TV = np.array([t.vertices[:] for t in me.loop_triangles])

# 1) todas las texturas: texel -> punto 3D y color. Un lado y su espejo pueden estar en texturas DISTINTAS
#    (la mandibula: un lado en la de la cabeza y el otro en la del cuerpo), asi que el espejo se busca en todas
datos = {}
for nombre, tris in tris_por_img.items():
    if nombre.startswith('dorsal') or nombre.startswith('cresta'):
        continue
    img = bpy.data.images[nombre]; W, H = img.size
    px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)
    tri_id, bar = rasterizar(img, tris)
    cub = tri_id >= 0
    iy, ix = np.nonzero(cub)
    P = np.einsum('nk,nkd->nd', bar[iy, ix], V[TV[tri_id[iy, ix]]])
    datos[nombre] = (img, px, cub, iy, ix, P, px[iy, ix, :3].copy())
# EJE DEL PEZ: la malla no es simetrica al milimetro (el cuerpo se tuerce unos cm); el espejo se hace respecto a
# la linea central de cada rodaja de y (el centro del cuerpo sin las alas), no respecto a x = 0
_ys = np.arange(V[:, 1].min(), V[:, 1].max() + 0.02, 0.02)
_xc = []
for y in _ys:
    sel = V[(np.abs(V[:, 1] - y) < 0.02) & (np.abs(V[:, 0]) < 0.15), 0]
    _xc.append((np.percentile(sel, 5) + np.percentile(sel, 95)) / 2 if len(sel) > 8 else np.nan)
_xc = np.array(_xc); _ok = ~np.isnan(_xc)
_xc = np.convolve(np.interp(_ys, _ys[_ok], _xc[_ok]), np.ones(5) / 5, 'same')     # suave a lo largo del cuerpo


def eje(y):
    return np.interp(y, _ys, _xc)


def lado(P):
    return P[:, 0] - eje(P[:, 1])            # <0 lado fuente, >0 lado que se copia


def espejo(p):
    return (2.0 * float(eje(p[1])) - p[0], p[1], p[2])


print('[simetria] eje del pez: x de %.3f a %.3f' % (_xc.min(), _xc.max()))
# lado fuente de todas las texturas en un solo arbol
fuente_col = []
kd = KDTree(sum(int((lado(d[5]) < -0.002).sum()) for d in datos.values()))
for img, px, cub, iy, ix, P, col in datos.values():
    for k in np.nonzero(lado(P) < -0.002)[0]:
        kd.insert(P[k], len(fuente_col)); fuente_col.append(col[k])
kd.balance()
fuente_col = np.array(fuente_col)
# ojos: los texels amarillos de la cara (iris), uno por lado
amar = np.concatenate([d[5][(d[6][:, 0] > 0.55) & (d[6][:, 1] > 0.35) & (d[6][:, 2] < 0.25) & (d[5][:, 1] < Y_OJOS + 0.1)]
                       for d in datos.values()])
ojos = [amar[amar[:, 0] < 0].mean(0), amar[amar[:, 0] > 0].mean(0)] if len(amar) else []
print('[simetria] ojos en', [tuple(np.round(o, 3)) for o in ojos])
# lo que hay que mover el espejo del ojo derecho para caer en el izquierdo
DELTA_OJO = (ojos[0] - np.array([-ojos[1][0], ojos[1][1], ojos[1][2]])) if len(ojos) else np.zeros(3)
# borde de arriba de la boca por y: lo mas alto de lo oscuro de dentro de la boca (la franja va por ENCIMA)
oscuro = np.concatenate([d[5][(d[6].max(1) < 0.22) & (d[5][:, 1] < Y_OJOS) & (np.abs(d[5][:, 0]) < 0.08)] for d in datos.values()])
yb = np.arange(-1.05, Y_OJOS + 0.02, 0.02)
zb = np.array([oscuro[np.abs(oscuro[:, 1] - y) < 0.012][:, 2].max() if (np.abs(oscuro[:, 1] - y) < 0.012).any() else np.nan for y in yb])
okb = ~np.isnan(zb)

def zboca(y):
    return np.interp(y, yb[okb], zb[okb])

def caja(m, r):
    """media en caja (2r+1)^2 con numpy (sumas acumuladas): rapido en texturas grandes"""
    k = 2 * r + 1
    for eje in (0, 1):
        c = np.cumsum(np.pad(m, [(r + 1, r) if e == eje else (0, 0) for e in range(m.ndim)], mode='edge'), axis=eje)
        m = (np.take(c, range(k, c.shape[eje]), axis=eje) - np.take(c, range(0, c.shape[eje] - k), axis=eje)) / k
    return m


def franja(P, col):
    """0..1: cuanto es franja clara en la mitad de arriba del morro (mas palida y luminosa que su azul)"""
    mx = col.max(1); mn = col.min(1); sat = (mx - mn) / np.maximum(mx, 1e-4)
    zona = suave(Y_OJOS + 0.03, Y_OJOS - 0.03, P[:, 1]) * suave(0.003, 0.012, P[:, 2] - zboca(P[:, 1]))
    for o in ojos:
        zona *= suave(OJO_R, OJO_R * 1.6, np.linalg.norm(P - o, axis=1))
    ref = (zona > 0.9) & (sat > 0.55) & (col[:, 2] > col[:, 0])
    if ref.sum() < 50:
        return np.zeros(len(P))
    sat_az = float(np.median(sat[ref])); mx_az = float(np.median(mx[ref]))
    rojizo = col[:, 0] > col[:, 2]                                   # encias y lengua: nunca
    return zona * suave(sat_az - 0.05, sat_az - 0.3, sat) * suave(mx_az, mx_az + 0.12, mx) * ~rojizo


# lo oscuro de dentro de la boca (para no tocar los dientes que lo rodean)
kd_boca = KDTree(len(oscuro))
for k, q in enumerate(oscuro):
    kd_boca.insert(q, k)
kd_boca.balance()
# el azul claro del vientre: lo claro pero con color de toda la piel
_todo = np.concatenate([d[6] for d in datos.values()])
_mx = _todo.max(1); _sat = (_mx - _todo.min(1)) / np.maximum(_mx, 1e-4)
_claro = (_sat > 0.25) & (_sat < 0.5) & (_mx > 0.6) & (_todo[:, 2] > _todo[:, 0])
AZUL_VIENTRE = np.median(_todo[_claro], 0)
print('[simetria] azul del vientre', np.round(AZUL_VIENTRE, 3))


def blancos(P, col):
    """0..1: cuanto es marca blanca (poco color y mucha luz), fuera de dientes y ojos"""
    mx = col.max(1); sat = (mx - col.min(1)) / np.maximum(mx, 1e-4)
    w = suave(0.3, 0.14, sat) * suave(0.55, 0.72, mx)
    idx = np.nonzero(w > 0.01)[0]
    cerca = np.array([kd_boca.find(P[k])[2] < 0.014 for k in idx], bool)
    w[idx[cerca]] = 0.0
    for o in ojos:
        w *= suave(OJO_R * 0.9, OJO_R * 1.3, np.linalg.norm(P - o, axis=1))
    return w


def rellenar(px, cub, mascara, mezcla, iteraciones=500):
    """MORRO AZUL: rellena la franja con el color de alrededor (difusion desde el borde, como un 'rellenar
    segun contenido') y le devuelve el relieve pintado (luz/sombra de alta frecuencia)"""
    yy, xx = np.nonzero(mascara)
    if len(yy) == 0:
        return px
    H, W = mascara.shape; mg = 48
    y0, y1 = max(yy.min() - mg, 0), min(yy.max() + mg + 1, H)
    x0, x1 = max(xx.min() - mg, 0), min(xx.max() + mg + 1, W)
    sub = px[y0:y1, x0:x1, :3].copy(); m = mascara[y0:y1, x0:x1]
    azulado = (sub[..., 2] > sub[..., 0] + 0.08) & (sub.max(2) > 0.3)        # el relleno solo coge del azul (no de la boca)
    ok = cub[y0:y1, x0:x1] & ~m & azulado
    lum = sub.mean(2)
    relieve = np.clip(lum / np.maximum(caja(lum, 6), 1e-3), 0.93, 1.07)       # el detalle pintado (suave: sin motas)
    val = sub * ok[..., None]; valido = ok.copy()
    for _ in range(iteraciones):
        s = np.zeros_like(val); c = np.zeros(m.shape)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            s += np.roll(np.roll(val * valido[..., None], dy, 0), dx, 1)
            c += np.roll(np.roll(valido, dy, 0), dx, 1)
        f = m & (c > 0)
        val[f] = s[f] / c[f][:, None]
        valido = valido | f
    lleno = np.clip(val * relieve[..., None], 0, 1)
    a = (mezcla[y0:y1, x0:x1] * valido)[..., None]       # borde suave; lo que el relleno no alcanza se queda como estaba
    sub = np.where(m[..., None], sub * (1 - a) + lleno * a, sub)
    px[y0:y1, x0:x1, :3] = sub
    return px


# 2) lado x>0 <- su espejo; 3) morro azul (rellenar la franja); escribir
for nombre, (img, px, cub, iy, ix, P, col) in datos.items():
    orig = col.copy()
    pos = np.nonzero(lado(P) > 0.002)[0]
    n_cp = 0
    # primero en la MISMA textura (si no, el ojo coge el color de la mejilla de la otra) y si no, en todas
    negs = np.nonzero(lado(P) < -0.002)[0]
    kd1 = KDTree(len(negs))
    for k in negs:
        kd1.insert(P[k], int(k))
    kd1.balance()
    for k in pos:
        p = P[k]
        q = np.array(espejo(p))
        if len(ojos):                            # los ojos no estan a la misma altura: alrededor del ojo, ojo con ojo
            d_ojo = float(np.linalg.norm(p - ojos[1]))
            if d_ojo < OJO_R * 1.6:
                continue                         # el ojo se queda con su pintura (la malla de cada ojo es distinta)
            q = q + DELTA_OJO * float(suave(0.12, 0.05, d_ojo))
        _, j, d = kd1.find(q)
        if j is not None and d < 0.015:
            col[k] = orig[j]; n_cp += 1
            continue
        _, j, d = kd.find(q)
        # la otra textura; en el CUERPO (no en las alas, que comparten textura entre lados) se acepta mas
        # distancia: la malla se tuerce unos cm
        if j is not None and d < (0.08 if abs(lado(p[None])[0]) < ANCHO_CUERPO else 0.015):
            col[k] = fuente_col[j]; n_cp += 1
    px[iy, ix, :3] = col
    # morro azul: mascara de la franja (algo ensanchada para pillar su borde) y relleno desde alrededor
    w = np.zeros(px.shape[:2], np.float32); w[iy, ix] = franja(P, col)
    wb = caja(caja(w, 5), 5)                                # dos pasadas: transicion ancha y sin escalon
    mascara = (wb > 0.02) & cub
    n_azul = int(mascara.sum())
    px = rellenar(px, cub, mascara, np.clip(wb * 2.5, 0, 1))
    # sin marcas blancas: lo casi blanco al azul claro del vientre (con su relieve; borde suave en la textura)
    c2 = px[iy, ix, :3]
    wbl = np.zeros(px.shape[:2], np.float32); wbl[iy, ix] = blancos(P, c2)
    wbl = np.clip(caja(wbl, 2) * 1.3, 0, 1)[iy, ix]
    lum = c2.mean(1, keepdims=True)
    tinte = np.clip(AZUL_VIENTRE * np.clip(lum / max(float(AZUL_VIENTRE.mean()), 1e-3), 0.6, 1.0) * 0.97, 0, 1)   # nunca mas claro que el vientre
    px[iy, ix, :3] = c2 * (1 - wbl[:, None]) + tinte * wbl[:, None]
    n_blanco = int((wbl > 0.5).sum())
    px[..., :3] = dilatar(px[..., :3], cub)
    img.pixels[:] = px.ravel(); img.pack()
    print('[simetria] %s: %d texels, lado x>0 %d, copiados del espejo %d, morro %d, blancos %d' % (nombre, len(P), len(pos), n_cp, n_azul, n_blanco))

if arm and arm.get('_accion'):
    arm.animation_data.action = bpy.data.actions[arm['_accion']]
bpy.ops.wm.save_as_mainfile(filepath=OUT)
