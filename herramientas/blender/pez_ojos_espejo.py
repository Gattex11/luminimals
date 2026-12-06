"""(SKYLANCE MAX) OJOS IGUALES: el ojo de un lado se copia en espejo sobre el otro.

Los dos ojos se pintaron por separado en la textura y quedaron distintos (el del lado x<0 mas pequeno y
deforme). Los dos tienen la misma densidad de textura (~69 texels/cm2), asi que se elige el que esta MEJOR
PINTADO: el de x>0, que es redondo y con la pupila nitida.
La MALLA de los ojos si es simetrica (cada vertice a ~0.5 mm de su espejo), asi que la copia es exacta:
  1. se localiza el iris del ojo bueno (texels naranjas de la textura de color); su espejo es el centro de la
     zona a repintar en el otro lado
  2. cada vertice del ojo malo se empareja con su espejo (-x, y, z) y cada triangulo con su triangulo gemelo
  3. cada texel del ojo malo (triangulo + baricentricas) toma el color del MISMO punto del triangulo gemelo:
     mismas baricentricas -> UV del gemelo -> lectura bilineal de la textura original. Buscar "el texel mas
     cercano en 3D" no vale: dentro de la cuenca el parpado y el globo estan pegados y salian parches
  4. dentro de R_DENTRO se copia entero y hasta R_FUERA se funde con lo que habia (sin costura alrededor).
     En las texturas de color, rugosidad y metalico; el mapa de normales no (sus vectores no se copian en espejo
     tal cual). Se empaquetan en el .blend
Va despues de pez_rig y antes de pez_anim (que exporta el .glb):
  blender --background max_pez_anim.blend --python pez_ojos_espejo.py
"""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

OJO_APROX = Vector((0.0, -0.69, 0.378))   # y, z del ojo en reposo (x se busca en cada lado)
R_DENTRO, R_FUERA = 0.028, 0.042          # m: copia total hasta R_DENTRO, fundido hasta R_FUERA
BUENO = 1                                 # lado fuente: +1 -> x > 0
TOL_ESPEJO = 0.003                        # m: distancia maxima entre un vertice y el espejo de su gemelo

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


def rasterizar(W, H, lista):
    """texel -> (indice de triangulo, baricentricas) para los triangulos dados"""
    tri_id = np.full((H, W), -1, np.int32)
    bar = np.zeros((H, W, 3), np.float32)
    for t in lista:
        q = np.array([uv[l].uv[:] for l in t.loops]) * (W, H) - 0.5
        x0, y0 = np.floor(q.min(0)).astype(int)
        x1, y1 = np.ceil(q.max(0)).astype(int)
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
        dentro = (l0 >= -0.01) & (l1 >= -0.01) & (l2 >= -0.01)
        tri_id[gy[dentro], gx[dentro]] = t.index
        bar[gy[dentro], gx[dentro]] = np.stack([l0, l1, l2], -1)[dentro]
    return tri_id, bar


def bilineal(px, u, v):
    H, W = px.shape[:2]
    x = np.clip(u * W - 0.5, 0, W - 1.001)
    y = np.clip(v * H - 0.5, 0, H - 1.001)
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    fx = (x - x0)[:, None]
    fy = (y - y0)[:, None]
    return (px[y0, x0] * (1 - fx) * (1 - fy) + px[y0, x0 + 1] * fx * (1 - fy)
            + px[y0 + 1, x0] * (1 - fx) * fy + px[y0 + 1, x0 + 1] * fx * fy)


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

# 2. vertices gemelos y triangulos gemelos
lado_b = np.nonzero((V[:, 0] * BUENO > 0) & (np.linalg.norm(V - np.array(ojo_bueno), axis=1) < R_FUERA + 0.03))[0]
kd = KDTree(len(lado_b))
for i in lado_b:
    kd.insert(V[i], int(i))
kd.balance()
gemelo = {}
for i in np.nonzero((V[:, 0] * BUENO < 0) & (np.linalg.norm(V - centro_malo, axis=1) < R_FUERA + 0.02))[0]:
    _, j, d = kd.find((-V[i, 0], V[i, 1], V[i, 2]))
    if j is not None and d < TOL_ESPEJO:
        gemelo[int(i)] = j
en_b = set(int(i) for i in lado_b)
tri_de = {frozenset(t.vertices): t for t in tris if t.vertices[0] in en_b}
malos = [t for t in tris if np.linalg.norm(cent[t.index] - centro_malo) < R_FUERA + 0.005]
pareja = {}
for t in malos:
    g = [gemelo.get(v) for v in t.vertices]
    if None in g:
        continue
    tg = tri_de.get(frozenset(g))
    if tg is not None and tg.material_index == t.material_index:
        uvl = {me.loops[l].vertex_index: uv[l].uv[:] for l in tg.loops}
        pareja[t.index] = np.array([uvl[x] for x in g])          # UV del gemelo, en el orden de t
print('[ojos] %d vertices y %d de %d triangulos del ojo malo con su gemelo' % (len(gemelo), len(pareja), len(malos)))

# 3-4. copia texel a texel, imagen por imagen
por_img = {}
for t in malos:
    if t.index in pareja:
        for img in imagenes(me.materials[t.material_index]):
            por_img.setdefault(img.name, []).append(t)
for nombre, lista in por_img.items():
    img = bpy.data.images[nombre]
    W, H = img.size
    px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)
    orig = px.copy()
    tid, bar = rasterizar(W, H, lista)
    iy, ix = np.nonzero(tid >= 0)
    b = bar[iy, ix]
    P = np.einsum('nk,nkd->nd', b, V[TV[tid[iy, ix]]])
    w = smooth(R_FUERA, R_DENTRO, np.linalg.norm(P - centro_malo, axis=1))[:, None]
    UVg = np.stack([pareja[int(k)] for k in tid[iy, ix]])        # (n, 3, 2)
    uvs = np.einsum('nk,nkd->nd', b, UVg)
    src = bilineal(orig[..., :3], uvs[:, 0], uvs[:, 1])
    px[iy, ix, :3] = orig[iy, ix, :3] * (1 - w) + src * w
    img.pixels[:] = px.ravel()   # (sin dilatar: solo estan rasterizados los triangulos del ojo y la dilatacion
                                 #  pisaria islas vecinas de la textura que no son de esta zona)
    img.file_format = 'PNG'      # empaquetada sin perdida en el .blend (la calidad del .glb la pone fase1_pulir.export)
    img.pack()
    print('[ojos] %s: %d texels del ojo copiados de su gemelo' % (nombre, len(iy)))

if arm and accion:
    arm.animation_data.action = accion
bpy.ops.wm.save_mainfile()
