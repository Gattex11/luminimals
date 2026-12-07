"""(ISOPOD PUP) Esqueleto + pesos simetricos para el isopodo marino (sale de iso_simetrica.py).

Anatomia medida en la malla (Z arriba, mira a -Y, 1 m de largo, el vientre a z ~0.08):
  cuerpo   caparazon de segmentos de y -0.30 a +0.15; la cabeza delante (boca redonda en y -0.50, z 0.32)
  patas    3 pares cortitos debajo del cuerpo: delante y -0.32, en medio y -0.12, detras y +0.08
  antenas  dos varillas finas que salen de la frente (|x| 0.10, y -0.42) y se curvan hacia fuera y atras
  cola     abanico que baja del ultimo segmento hasta el suelo (y +0.50)
Huesos (mismos nombres de cuerpo que el resto de criaturas: root, hips, spine, head, tail1..3):
  root -> hips (tronco) -> spine (segmentos de delante) -> head -> boca (morro: se estira al chupar/escupir)
                                                                -> ant1/ant2.L/R (antenas)
          hips -> tail1 -> tail2 -> tail3 (abanico)
          hips -> pata1..3.L/R -> pie1..3.L/R
Pesos: bone heat sobre una copia remallada por voxeles (la malla de Tripo tiene piezas que se cruzan) y
transferidos por cercania; las antenas (mas finas que el voxel) se pesan aparte a lo largo de su hueso; los
ojos (piezas sueltas) van rigidos a la cabeza. Al final se copian los pesos del lado -X al +X (.L <-> .R):
la malla es simetrica vertice a vertice, asi que el rig y los pesos tambien.
Uso: blender --background isopod_pup_trabajo.blend --python iso_rig.py
"""
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

scn = bpy.context.scene
scn.render.fps = 25
ob = bpy.data.objects['Iso']
me = ob.data

# (nombre, cabeza, punta, padre) solo el lado +X de los huesos pares; el -X se espeja
Y_PATAS = (-0.322, -0.124, 0.081)
HUESOS = [
    ('root', (0, 0.0, 0.0), (0, 0.0, 0.12), None),
    ('hips', (0, 0.05, 0.27), (0, -0.15, 0.29), 'root'),
    ('spine', (0, -0.15, 0.29), (0, -0.30, 0.31), 'hips'),
    ('head', (0, -0.30, 0.31), (0, -0.46, 0.32), 'spine'),
    ('boca', (0, -0.44, 0.318), (0, -0.52, 0.318), 'head'),
    ('tail1', (0, 0.05, 0.27), (0, 0.22, 0.24), 'hips'),
    ('tail2', (0, 0.22, 0.24), (0, 0.36, 0.17), 'tail1'),
    ('tail3', (0, 0.36, 0.17), (0, 0.50, 0.03), 'tail2'),
    ('ant1.L', (0.098, -0.42, 0.40), (0.125, -0.395, 0.445), 'head'),
    ('ant2.L', (0.125, -0.395, 0.445), (0.157, -0.356, 0.468), 'ant1.L'),
]
for i, y in enumerate(Y_PATAS, 1):
    xa, xr, xp = (0.07, 0.11, 0.13) if i == 1 else (0.075, 0.13, 0.165)
    zp = 0.075 if i == 1 else 0.055
    HUESOS += [('pata%d.L' % i, (xa, y, 0.17), (xr, y, 0.115), 'hips' if i > 1 else 'spine'),
               ('pie%d.L' % i, (xr, y, 0.115), (xp, y - 0.01, zp), 'pata%d.L' % i)]


def espejo(n):
    return n[:-2] + '.R' if n.endswith('.L') else n


TODOS = []
for n, h, t, p in HUESOS:
    TODOS.append((n, h, t, p))
    if n.endswith('.L'):
        TODOS.append((espejo(n), (-h[0], h[1], h[2]), (-t[0], t[1], t[2]), espejo(p) if p else None))

# ------------------------------------------------------------------ armadura
for o in [o for o in scn.objects if o.type == 'ARMATURE']:
    bpy.data.objects.remove(o, do_unlink=True)
ad = bpy.data.armatures.new('Iso_rig')
arm = bpy.data.objects.new('Iso_rig', ad)
scn.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
for o in bpy.context.selected_objects:
    o.select_set(False)
arm.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for n, h, t, p in TODOS:
    eb = ad.edit_bones.new(n)
    eb.head, eb.tail = Vector(h), Vector(t)
    d = (Vector(t) - Vector(h)).normalized()
    # huesos horizontales: z local hacia arriba; verticales (patas, antenas): z local hacia delante (-Y)
    eb.align_roll(Vector((0, 0, 1)) if abs(d.z) < 0.7 else Vector((0, -1, 0)))
for n, h, t, p in TODOS:
    if p:
        ad.edit_bones[n].parent = ad.edit_bones[p]
        ad.edit_bones[n].use_connect = (Vector(ad.edit_bones[p].tail) - Vector(h)).length < 1e-6
bpy.ops.object.mode_set(mode='OBJECT')
DEFORMA = [n for n, *_ in TODOS if n != 'root']
ad.bones['root'].use_deform = False

# ------------------------------------------------------------------ pesos (bone heat en un proxy)
for g in list(ob.vertex_groups):
    ob.vertex_groups.remove(g)
for m in list(ob.modifiers):
    ob.modifiers.remove(m)
proxy = ob.copy()
proxy.data = me.copy()
scn.collection.objects.link(proxy)
rm = proxy.modifiers.new('Remesh', 'REMESH')
rm.mode = 'VOXEL'
rm.voxel_size = 0.012
for o in bpy.context.selected_objects:
    o.select_set(False)
bpy.context.view_layer.objects.active = proxy
proxy.select_set(True)
bpy.ops.object.modifier_apply(modifier='Remesh')
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
pm = proxy.data
kd = KDTree(len(pm.vertices))
for v in pm.vertices:
    kd.insert(v.co, v.index)
kd.balance()
pw = [{proxy.vertex_groups[g.group].name: g.weight for g in v.groups} for v in pm.vertices]
bpy.data.objects.remove(proxy, do_unlink=True)

for o in bpy.context.selected_objects:
    o.select_set(False)
ob.select_set(True)
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type='ARMATURE_NAME')
G = {n: (ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)) for n in DEFORMA}
V = np.array([v.co[:] for v in me.vertices])
W = [dict() for _ in me.vertices]
for v in me.vertices:
    acc, tot = {}, 0.0
    for co, idx, dist in kd.find_n(v.co, 4):
        w = 1.0 / max(dist, 1e-4)
        tot += w
        for n, val in pw[idx].items():
            acc[n] = acc.get(n, 0.0) + val * w
    W[v.index] = {n: val / tot for n, val in acc.items() if val / tot > 0.01 and n in G}


# antenas: los vertices a menos de 1.4 cm de la linea de la antena y por encima de la frente
def dist_seg(p, a, b):
    a, b = np.array(a), np.array(b)
    t = np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(p - (a + np.outer(t, b - a)), axis=1), t


n_ant = 0
for lado in ('L', 'R'):
    s = 1 if lado == 'L' else -1
    a0, a1, a2 = (0.098 * s, -0.42, 0.40), (0.125 * s, -0.395, 0.445), (0.157 * s, -0.356, 0.468)
    d1, t1 = dist_seg(V, a0, a1)
    d2, t2 = dist_seg(V, a1, a2)
    for i in np.nonzero((np.minimum(d1, d2) < 0.014) & (V[:, 2] > 0.395) & (V[:, 0] * s > 0.08))[0]:
        if d2[i] < d1[i] or t1[i] > 0.6:
            W[i] = {'ant2.' + lado: min(1.0, 0.5 + t2[i]), 'ant1.' + lado: max(0.0, 0.5 - t2[i])}
        else:
            W[i] = {'ant1.' + lado: min(1.0, 0.5 + t1[i]), 'head': max(0.0, 0.5 - t1[i])}
        n_ant += 1

# piezas sueltas (ojos): rigidas a la cabeza
bm = bmesh.new()
bm.from_mesh(me)
bm.verts.ensure_lookup_table()
visto, islas = set(), []
for v in bm.verts:
    if v.index in visto:
        continue
    pila, isla = [v], []
    visto.add(v.index)
    while pila:
        x = pila.pop()
        isla.append(x.index)
        for e in x.link_edges:
            o = e.other_vert(x)
            if o.index not in visto:
                visto.add(o.index)
                pila.append(o)
    islas.append(isla)
bm.free()
islas.sort(key=len, reverse=True)
for isla in islas[1:]:
    for i in isla:
        W[i] = {'head': 1.0}

# simetria: el lado +X copia los pesos de su gemelo -X con .L <-> .R
kdm = KDTree(len(V))
for i, p in enumerate(V):
    kdm.insert(p, i)
kdm.balance()
for i in np.nonzero(V[:, 0] > 1e-6)[0]:
    _, j, d = kdm.find((-V[i, 0], V[i, 1], V[i, 2]))
    assert d < 1e-5
    W[i] = {espejo(n) if n.endswith('.L') else (n[:-2] + '.L' if n.endswith('.R') else n): w for n, w in W[j].items()}

sin_peso = 0
for i, w in enumerate(W):
    tot = sum(w.values())
    if tot <= 0:
        w = {'hips': 1.0}
        tot = 1.0
        sin_peso += 1
    for n, val in w.items():
        G[n].add([i], val / tot, 'REPLACE')
print('[iso_rig] %d huesos, antenas %d vertices, ojos %d islas, sin peso %d' % (len(ad.bones), n_ant, len(islas) - 1, sin_peso))
bpy.ops.wm.save_mainfile()
