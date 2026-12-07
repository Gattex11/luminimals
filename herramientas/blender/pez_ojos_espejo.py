"""(SKYLANCE MAX) OJOS IGUALES: el ojo de un lado se copia en espejo sobre el otro.

Los dos ojos se pintaron por separado en la textura y quedaron distintos (el del lado x<0 mas pequeno y
deforme). Los dos tienen la misma densidad de textura (~69 texels/cm2), asi que se elige el que esta MEJOR
PINTADO: el de x>0 (el de la DERECHA mirando al pez de frente).
La MALLA de los ojos si es simetrica (cada vertice a ~0.5 mm de su espejo), asi que la copia es exacta:
  1. se localiza el iris del ojo bueno (texels naranjas de la textura de color); su espejo es el centro de la
     zona a repintar en el otro lado
  2. cada texel del ojo malo (y un borde de MARGEN texels de su isla de UV) es un punto 3D; su espejo (-x, y, z)
     se busca en la superficie del ojo bueno con un rayo desde fuera a lo largo de la normal espejada (da el
     punto VISIBLE: el globo o el parpado, que dentro de la cuenca estan pegados). Emparejar triangulos gemelos
     no basta: un tercio de los del ojo no tienen gemelo exacto y conservaban la pupila vieja (salia borrosa)
  3. ese punto da la UV en el ojo bueno, y se lee con un filtro bilineal que solo mezcla texels de la isla
     (en el borde, el filtro normal mezclaba el hueco de la textura: puntitos blancos)
  4. dentro de R_DENTRO se copia entero y hasta R_FUERA se funde con lo que habia (sin costura alrededor).
     En las texturas de color, rugosidad y metalico; el mapa de normales no (la malla ya es simetrica, y girar
     sus vectores al otro lado sacaba puntitos de brillo en el parpado). Se empaquetan en el .blend
  5. y ademas el ojo malo pasa a usar las UV del bueno (ver el paso 5): asi es EL MISMO ojo, con la misma
     textura en todo, relieve incluido; los pasos 2-4 dejan la franja de alrededor igual para que no haya costura
Va despues de pez_rig y antes de pez_anim (que exporta el .glb):
  blender --background max_pez_anim.blend --python pez_ojos_espejo.py
"""
import itertools
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

OJO_APROX = Vector((0.0, -0.69, 0.378))   # y, z del ojo en reposo (x se busca en cada lado)
R_DENTRO, R_FUERA = 0.05, 0.065           # m: copia total hasta R_DENTRO (toda la zona del ojo: parpados y
                                          #    cuenca), fundido hasta R_FUERA
R_UV = 0.05                               # m: caras (con los 3+ vertices dentro) que pasan a usar las UV del ojo bueno
TOL_GEMELO = 0.0025                       # m: distancia maxima entre un vertice del ojo malo y el espejo de su gemelo
MARGEN = 2.0                              # texels: borde de las islas de UV del ojo malo que tambien se repinta
BUENO = 1                                 # lado fuente: +1 -> x > 0

ob = bpy.data.objects['Pez']
me = ob.data
arm = bpy.data.objects.get('Pez_rig')
accion = None
if arm and arm.animation_data:
    accion = arm.animation_data.action
    arm.animation_data.action = None
if arm:
    for pb in arm.pose.bones:
        pb.matrix_basis.identity()
me.calc_loop_triangles()
uv = me.uv_layers.active.data
V = np.array([v.co[:] for v in me.vertices])
tris = list(me.loop_triangles)
TV = np.array([t.vertices[:] for t in tris])
cent = V[TV].mean(1)


def imagenes(mat):
    """texturas de la piel, menos el mapa de normales (va a un nodo Normal Map)"""
    if mat is None or not mat.use_nodes:
        return []
    return [n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image
            and not any(l.to_node.type == 'NORMAL_MAP' for s in n.outputs for l in s.links)]


def rasterizar(W, H, lista, margen=0.0, libre=None):
    """texel -> (indice de triangulo, baricentricas) para los triangulos dados.
    margen: tambien los texels hasta 'margen' texels FUERA de cada triangulo (el borde de la isla de UV, que la
    GPU tambien lee al filtrar), pero solo donde libre[y, x] (texels que no son de ningun otro triangulo)"""
    tri_id = np.full((H, W), -1, np.int32)
    bar = np.zeros((H, W, 3), np.float32)
    for pasada in ((0.0, 0.01),) if margen == 0 else ((margen, None), (0.0, 0.01)):   # el interior manda
        m, tol = pasada
        for t in lista:
            q = np.array([uv[l].uv[:] for l in t.loops]) * (W, H) - 0.5
            x0, y0 = np.floor(q.min(0) - m).astype(int)
            x1, y1 = np.ceil(q.max(0) + m).astype(int)
            x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W - 1), min(y1, H - 1)
            if x1 < x0 or y1 < y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
            (ax, ay), (bx, by), (cx, cy) = q
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-12:
                continue
            l0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
            l1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
            l2 = 1 - l0 - l1
            if tol is not None:
                dentro = (l0 >= -tol) & (l1 >= -tol) & (l2 >= -tol)
            else:                                         # distancia en texels a cada lado: l_i * 2A / lado_i
                lados = [np.hypot(bx - cx, by - cy), np.hypot(cx - ax, cy - ay), np.hypot(ax - bx, ay - by)]
                dentro = ((l0 >= -m * lados[0] / abs(den)) & (l1 >= -m * lados[1] / abs(den))
                          & (l2 >= -m * lados[2] / abs(den)) & libre[gy, gx])
            tri_id[gy[dentro], gx[dentro]] = t.index
            bar[gy[dentro], gx[dentro]] = np.stack([l0, l1, l2], -1)[dentro]
    return tri_id, bar


def bilineal(px, u, v, valido):
    """lectura bilineal que solo mezcla texels de la isla (valido): en el borde de una isla de UV, el filtro normal
    mezclaria el hueco de la textura y salian puntitos blancos en el borde de los parpados"""
    H, W = px.shape[:2]
    x = np.clip(u * W - 0.5, 0, W - 1.001)
    y = np.clip(v * H - 0.5, 0, H - 1.001)
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    fx = x - x0
    fy = y - y0
    acc = np.zeros((len(u), px.shape[2]))
    tot = np.zeros(len(u))
    for dy, dx, w in ((0, 0, (1 - fx) * (1 - fy)), (0, 1, fx * (1 - fy)), (1, 0, (1 - fx) * fy), (1, 1, fx * fy)):
        w = w * valido[y0 + dy, x0 + dx]
        acc += px[y0 + dy, x0 + dx] * w[:, None]
        tot += w
    cerc = px[np.clip(np.rint(y).astype(int), 0, H - 1), np.clip(np.rint(x).astype(int), 0, W - 1)]
    return np.where(tot[:, None] > 1e-6, acc / np.maximum(tot, 1e-6)[:, None], cerc)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# 1. iris del ojo bueno: texels naranjas de la textura de color cerca del ojo
cerca_b = (cent[:, 0] * BUENO > 0.01) & (np.abs(cent[:, 1] - OJO_APROX.y) < 0.05) & (np.abs(cent[:, 2] - OJO_APROX.z) < 0.05)
ojo_bueno = None
for img in imagenes(me.materials[tris[int(np.nonzero(cerca_b)[0][0])].material_index]):
    W, H = img.size
    px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)
    tid, bar = rasterizar(W, H, [tris[i] for i in np.nonzero(cerca_b)[0]])
    iy, ix = np.nonzero(tid >= 0)
    P = np.einsum('nk,nkd->nd', bar[iy, ix], V[TV[tid[iy, ix]]])
    c = px[iy, ix, :3]
    nar = (c[:, 0] > 0.55) & (c[:, 1] > 0.25) & (c[:, 1] < 0.75) & (c[:, 2] < 0.3)
    if nar.sum() > 20:
        ojo_bueno = Vector(P[nar].mean(0))
        print('[ojos] iris del ojo bueno en %s (%d texels naranjas en %s)' % (tuple(round(a, 4) for a in ojo_bueno),
                                                                           int(nar.sum()), img.name))
        break
assert ojo_bueno is not None, 'no se encuentra el iris del ojo bueno'
centro_malo = np.array((-ojo_bueno.x, ojo_bueno.y, ojo_bueno.z))

# 2. correspondencia: cada punto del ojo malo -> su espejo (-x, y, z) sobre la superficie del ojo bueno.
#    Se lanza un rayo desde fuera, a lo largo de la normal espejada: da el punto VISIBLE (globo o parpado, el
#    que se ve desde fuera), sin depender de que la malla tenga triangulos gemelos exactos
cerca_bueno = [t for t in tris if cent[t.index, 0] * BUENO > 0
               and np.linalg.norm(cent[t.index] - np.array(ojo_bueno)) < R_FUERA + 0.03]
bvh = BVHTree.FromPolygons([Vector(v) for v in V], [tuple(t.vertices) for t in cerca_bueno])
VN = np.array([v.normal[:] for v in me.vertices])
malos = [t for t in tris if t.material_index == cerca_bueno[0].material_index
         and np.linalg.norm(cent[t.index] - centro_malo) < R_FUERA + 0.005]
UVT = {t.index: np.array([uv[l].uv[:] for l in t.loops]) for t in malos + cerca_bueno}


def correspondencia(W, H):
    """texels del ojo malo -> (iy, ix, peso, uv del punto espejo en el ojo bueno)"""
    # texels de los demas triangulos de la piel con UV cerca del ojo: el margen del borde no los pisa
    q = np.array([uv[l].uv[:] for t in malos for l in t.loops])
    u0, u1 = q.min(0) - 4.0 / W, q.max(0) + 4.0 / W
    en_malos = {t.index for t in malos}
    otros = [t for t in tris if t.index not in en_malos and t.material_index == malos[0].material_index
             and all(u0[0] < uv[l].uv[0] < u1[0] and u0[1] < uv[l].uv[1] < u1[1] for l in t.loops)]
    ocupado, _ = rasterizar(W, H, otros)
    tid, bar = rasterizar(W, H, malos, MARGEN, ocupado < 0)
    iy, ix = np.nonzero(tid >= 0)
    b = bar[iy, ix]
    tt = tid[iy, ix]
    P = np.einsum('nk,nkd->nd', b, V[TV[tt]])
    Nn = np.einsum('nk,nkd->nd', b, VN[TV[tt]])
    w = smooth(R_FUERA, R_DENTRO, np.linalg.norm(P - centro_malo, axis=1))
    ok = np.zeros(len(iy), bool)
    uvs = np.zeros((len(iy), 2))
    for k in np.nonzero(w > 0)[0]:
        pe = Vector((-P[k, 0], P[k, 1], P[k, 2]))
        ne = Vector((-Nn[k, 0], Nn[k, 1], Nn[k, 2])).normalized()
        loc, _, idx, _ = bvh.ray_cast(pe + ne * 0.004, -ne, 0.012)
        if loc is None:
            loc, _, idx, _ = bvh.find_nearest(pe)
        if loc is None:
            continue
        tg = cerca_bueno[idx]
        a, bb, c = (Vector(V[v]) for v in tg.vertices)
        bc = np.array(barycentric(loc, a, bb, c))
        uvs[k] = bc @ UVT[tg.index]
        ok[k] = True
    return iy[ok], ix[ok], w[ok][:, None], uvs[ok]


def barycentric(p, a, b, c):
    v0, v1, v2 = b - a, c - a, p - a
    d00, d01, d11, d20, d21 = v0.dot(v0), v0.dot(v1), v1.dot(v1), v2.dot(v0), v2.dot(v1)
    den = d00 * d11 - d01 * d01
    v = (d11 * d20 - d01 * d21) / den
    w = (d00 * d21 - d01 * d20) / den
    return (1 - v - w, v, w)


# 3-4. copia texel a texel en las texturas de la piel (color, rugosidad, metalico). El mapa de normales NO: la
#      malla ya es simetrica y girar sus vectores al otro lado sacaba puntitos de brillo en el borde del parpado
mat_ojo = cerca_bueno[0].material_index
mat = me.materials[mat_ojo]
cache = {}
for img in imagenes(mat):
    W, H = img.size
    if (W, H) not in cache:
        cache[(W, H)] = correspondencia(W, H) + (rasterizar(W, H, cerca_bueno)[0] >= 0,)
    iy, ix, w, uvs, isla_buena = cache[(W, H)]
    px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)
    orig = px.copy()
    src = bilineal(orig[..., :3], uvs[:, 0], uvs[:, 1], isla_buena)
    px[iy, ix, :3] = orig[iy, ix, :3] * (1 - w) + src * w
    img.pixels[:] = px.ravel()   # (sin dilatar: solo estan rasterizados los triangulos del ojo y la dilatacion
                                 #  pisaria islas vecinas de la textura que no son de esta zona)
    img.file_format = 'PNG'      # empaquetada sin perdida en el .blend (la calidad del .glb la pone fase1_pulir.export)
    img.pack()
    print('[ojos] %s: %d texels del ojo copiados de su espejo' % (img.name, len(iy)))

# 5. EL MISMO OJO: las caras del ojo malo pasan a usar las UV del ojo bueno (como un mirror de Blender), asi que
#    leen los MISMOS texels de todas las texturas, el mapa de normales incluido (Godot calcula las tangentes con
#    las UV ya espejadas). Cada vertice del ojo malo tiene su gemelo espejado a menos de 2.5 mm; de las UV del
#    gemelo (puede tener varias si esta en una costura) se elige, cara a cara, la combinacion que forma el
#    triangulo de UV mas pequeno (las tres en la misma isla). Las caras de la franja de fuera siguen con su UV y
#    ven los texels copiados de los pasos 3-4, que son los mismos colores: no hay costura
lado_b = np.nonzero((V[:, 0] * BUENO > 0) & (np.linalg.norm(V - np.array(ojo_bueno), axis=1) < R_UV + 0.03))[0]
kd = KDTree(len(lado_b))
for i in lado_b:
    kd.insert(V[i], int(i))
kd.balance()
uv_de = {}
for p in me.polygons:
    for li in p.loop_indices:
        uv_de.setdefault(me.loops[li].vertex_index, set()).add(tuple(round(c, 7) for c in uv[li].uv))
cambiadas = 0
for p in me.polygons:
    vs = list(p.vertices)
    if p.material_index != mat_ojo or any(np.linalg.norm(V[v] - centro_malo) > R_UV for v in vs):
        continue
    gem = []
    for v in vs:
        _, j, d = kd.find((-V[v, 0], V[v, 1], V[v, 2]))
        assert j is not None and d < TOL_GEMELO, 'vertice %d sin gemelo (%.4f m)' % (v, d if j is not None else -1)
        gem.append(j)
    mejor = min(itertools.product(*[sorted(uv_de[g]) for g in gem]),
                key=lambda c: sum(np.hypot(c[k][0] - c[k - 1][0], c[k][1] - c[k - 1][1]) for k in range(len(c))))
    for li, u in zip(p.loop_indices, mejor):
        uv[li].uv = u
    cambiadas += 1
print('[ojos] %d caras del ojo malo con las UV de su gemelo del ojo bueno' % cambiadas)

if arm and accion:
    arm.animation_data.action = accion
bpy.ops.wm.save_mainfile()
