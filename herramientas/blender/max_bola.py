"""BOLA DE PINCHOS de la cola del Max: la simetria la dejo cuadrada, con pinchos cortados por la mitad y
trocitos flotando. Se rehace a partir del modelo ANTES de la simetria (max_cola.blend):
  1. la piel de la bola se redondea (esfera ajustada a la bola original, centrada en x = 0)
  2. se quitan todas las piezas sueltas de la bola (pinchos rotos y trocitos)
  3. se traen los pinchos originales enteros, y cada uno se apoya en la piel nueva por su base
Uso: blender --background max_rig.blend --python max_bola.py -- <max_cola.blend>
"""
import bpy, bmesh, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

COLA = sys.argv[sys.argv.index('--') + 1]
ESC = 2.0                                   # max_preparar: x2 (y el suelo ya estaba en z = 0)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def islas(me):
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    visto, res = set(), []
    for v in bm.verts:
        if v.index in visto: continue
        pila, isl = [v], []
        visto.add(v.index)
        while pila:
            x = pila.pop(); isl.append(x.index)
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in visto: visto.add(o.index); pila.append(o)
        res.append(isl)
    bm.free()
    res.sort(key=len, reverse=True)
    return res


def en_bola(P):                              # zona de la bola (coordenadas del Max preparado)
    return (P[..., 1] > 0.78) & (P[..., 2] > 0.50)


# ---------- modelo original (antes de la simetria)
with bpy.data.libraries.load(COLA) as (src, dst):
    dst.objects = [n for n in src.objects]
orig = max((o for o in dst.objects if o and o.type == 'MESH'), key=lambda o: len(o.data.vertices))
mo = orig.data
Vo = np.array([v.co[:] for v in mo.vertices]) * ESC
io = islas(mo)
cuerpo_o = np.array(io[0])
# esfera de la bola: piel del cuerpo por encima del cuello
B = Vo[cuerpo_o]; B = B[(B[:, 1] > 0.80) & (B[:, 2] > 0.58)]
A = np.c_[2 * B, np.ones(len(B))]; sol = np.linalg.lstsq(A, (B ** 2).sum(1), rcond=None)[0]
C0 = sol[:3]; R = float(np.sqrt(sol[3] + (C0 ** 2).sum()))
print('[bola] esfera original C', np.round(C0, 3), 'R %.3f' % R)
C = np.array([0.0, C0[1], C0[2]])
desp = C - C0                                # la bola original va un poco ladeada: se centra

# ---------- modelo final
ob = bpy.data.objects['LightdrogMax']; me = ob.data
V = np.array([v.co[:] for v in me.vertices])
isf = islas(me)
cuerpo = np.array(isf[0])
# 1. piel de la bola -> esfera (en degradado desde el cuello)
P = V[cuerpo]
d = P - C; r = np.linalg.norm(d, axis=1)
w = ss(C[2] - R - 0.02, C[2] - R + 0.03, P[:, 2]) * en_bola(P) * (r < R * 2.2)
nuevo = C + d / np.maximum(r, 1e-6)[:, None] * R
P2 = P + (nuevo - P) * w[:, None]
for k, i in enumerate(cuerpo):
    me.vertices[int(i)].co = P2[k]
print('[bola] piel redondeada:', int((w > 0).sum()), 'vertices')

# 2. fuera las piezas sueltas de la bola
quitar = [i for isl in isf[1:] if en_bola(V[isl].mean(0)) for i in isl]
n_quit = sum(1 for isl in isf[1:] if en_bola(V[isl].mean(0)))
bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
bmesh.ops.delete(bm, geom=[bm.verts[i] for i in quitar], context='VERTS')
bm.to_mesh(me); bm.free(); me.update()
print('[bola] piezas quitadas:', n_quit)

# 3. pinchos originales: se copian, se centran con la bola y se apoyan en la piel por su base
bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
arbol = BVHTree.FromBMesh(bm)
bm.free()
def base_de(Pk):                             # el extremo ANCHO del pincho (por donde nace)
    c = Pk.mean(0); Q = Pk - c
    ev, evec = np.linalg.eigh(Q.T @ Q); ax = evec[:, -1]; t = Q @ ax
    a_, b_ = t <= np.percentile(t, 15), t >= np.percentile(t, 85)
    sp = lambda m: np.linalg.norm(Q[m] - np.outer(t[m], ax), axis=1).mean()
    return (Pk[a_] if sp(a_) > sp(b_) else Pk[b_]).mean(0)


# SIMETRIA: los pinchos de un lado (x < 0) se quedan y se copian en espejo al otro; los del centro se
# centran en x = 0; los del lado x > 0 se descartan
CENTRO = 0.015
todas = [isl for isl in io[1:] if en_bola(Vo[isl].mean(0))]
bases = {id(isl): base_de(Vo[isl] + desp) for isl in todas}
lado = [isl for isl in todas if bases[id(isl)][0] < -CENTRO]
centro = [isl for isl in todas if abs(bases[id(isl)][0]) <= CENTRO]
guardar = lado + centro
print('[bola] pinchos: lado', len(lado), ' centro', len(centro), ' descartados', len(todas) - len(guardar))
sel = set(i for isl in guardar for i in isl)
tmp = mo.copy()
bt = bmesh.new(); bt.from_mesh(tmp); bt.verts.ensure_lookup_table()
bmesh.ops.delete(bt, geom=[v for v in bt.verts if v.index not in sel], context='VERTS')
bt.to_mesh(tmp); bt.free()
for nom in ('sharp_face', 'sharp_edge', 'custom_normal'):      # suave, con las normales automaticas
    if nom in tmp.attributes:
        tmp.attributes.remove(tmp.attributes[nom])
# mapa de indices antiguos -> nuevos (bmesh conserva el orden de los que quedan)
viejo = sorted(sel); nidx = {o: k for k, o in enumerate(viejo)}
Vt = Vo[viejo] + desp
for isl in guardar:
    k = [nidx[i] for i in isl]
    Pk = Vt[k]
    if isl in centro:
        # pincho del centro: se endereza sobre el plano x = 0 (algunos nacian en el centro pero se
        # inclinaban hacia un lado) girandolo sobre su base
        b0 = base_de(Pk); punta = Pk.mean(0) * 2 - b0
        dir_ = Vector(punta - b0).normalized()
        obj_ = Vector((0.0, dir_.y, dir_.z)).normalized()
        rot = np.array(dir_.rotation_difference(obj_).to_matrix())
        Pk = (Pk - b0) @ rot.T + b0
        Pk = Pk - np.array([b0[0], 0, 0])
    base = base_de(Pk)
    if isl in centro:
        base[0] = 0.0
    co, nrm, _, _ = arbol.find_nearest(Vector(base))
    mover = np.array(co) - np.array(nrm) * 0.004 - base      # un poco hundido en la piel
    if isl in centro:
        mover[0] = 0.0
    Vt[k] = Pk + mover
for k in range(len(Vt)):
    tmp.vertices[k].co = Vt[k]
# copia en espejo de los del lado
espejo = set(nidx[i] for isl in lado for i in isl)
bt = bmesh.new(); bt.from_mesh(tmp); bt.verts.ensure_lookup_table()
dup = bmesh.ops.duplicate(bt, geom=[v for v in bt.verts if v.index in espejo] +
                          [f for f in bt.faces if all(v.index in espejo for v in f.verts)] +
                          [e for e in bt.edges if all(v.index in espejo for v in e.verts)])
vs = [g for g in dup['geom'] if isinstance(g, bmesh.types.BMVert)]
for v in vs:
    v.co.x = -v.co.x
bmesh.ops.reverse_faces(bt, faces=[g for g in dup['geom'] if isinstance(g, bmesh.types.BMFace)])
bt.to_mesh(tmp); bt.free()
nuevo_ob = bpy.data.objects.new('_pinchos_bola', tmp)
bpy.context.scene.collection.objects.link(nuevo_ob)
nuevo_ob.data.materials.clear(); nuevo_ob.data.materials.append(me.materials[0])
for p in tmp.polygons: p.material_index = 0
for o in bpy.context.selected_objects: o.select_set(False)
nuevo_ob.select_set(True); ob.select_set(True)
bpy.context.view_layer.objects.active = ob
bpy.ops.object.join()
# pesos: rigidos a la punta de la cola (anim_aplicar los vuelve a pegar a la piel mas cercana)
g = ob.vertex_groups['tail5']
nuevos = [v.index for v in me.vertices if not v.groups]
g.add(nuevos, 1.0, 'REPLACE')
for o in list(dst.objects):
    if o and o.name in bpy.data.objects and o != ob:
        bpy.data.objects.remove(o, do_unlink=True)
# 4. textura: en la piel de la bola quedaban manchas claras (las bases de los pinchos rotos de antes).
#    Se rellenan con el verde de alrededor (difusion), solo dentro de los triangulos de la bola.
img = next(n.image for n in me.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE' and n.image and 'albedo' in n.image.name)
IW, IH = img.size
px = np.array(img.pixels[:], dtype=np.float32).reshape(IH, IW, 4)
cuerpo_f = set(islas(me)[0])
uvd = me.uv_layers[0].data
me.calc_loop_triangles()
mask = np.zeros((IH, IW), bool)
for tri in me.loop_triangles:
    if not all(v in cuerpo_f for v in tri.vertices): continue
    P_ = np.array([me.vertices[v].co[:] for v in tri.vertices]).mean(0)
    if not (en_bola(P_) and np.linalg.norm(P_ - C) < R * 1.25 and P_[2] > C[2] - R * 0.8): continue
    T = np.array([uvd[l].uv[:] for l in tri.loops]) * [IW, IH]
    x0, y0 = np.floor(T.min(0)).astype(int); x1, y1 = np.ceil(T.max(0)).astype(int)
    xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
    p_ = np.stack([xs + 0.5, ys + 0.5], -1)
    a, b, c_ = T
    d = (b[1] - c_[1]) * (a[0] - c_[0]) + (c_[0] - b[0]) * (a[1] - c_[1])
    if abs(d) < 1e-9: continue
    l1 = ((b[1] - c_[1]) * (p_[..., 0] - c_[0]) + (c_[0] - b[0]) * (p_[..., 1] - c_[1])) / d
    l2 = ((c_[1] - a[1]) * (p_[..., 0] - c_[0]) + (a[0] - c_[0]) * (p_[..., 1] - c_[1])) / d
    dentro = (l1 >= -0.02) & (l2 >= -0.02) & (1 - l1 - l2 >= -0.02)
    yy, xx = ys[dentro] % IH, xs[dentro] % IW
    mask[yy, xx] = True
rgb = px[..., :3]
lum = rgb.mean(-1); sat = rgb.max(-1) - rgb.min(-1)
claro = mask & (lum > np.percentile(lum[mask], 50) + 0.12) & (sat < 0.18)
# un poco mas grande para no dejar borde
from functools import reduce
for _ in range(3):
    claro = claro | (np.roll(claro, 1, 0) | np.roll(claro, -1, 0) | np.roll(claro, 1, 1) | np.roll(claro, -1, 1)) & mask
print('[bola] textura: pixeles de la bola', int(mask.sum()), ' manchas claras', int(claro.sum()))
if claro.any():
    ys_, xs_ = np.nonzero(mask)
    y0, y1, x0, x1 = ys_.min(), ys_.max() + 1, xs_.min(), xs_.max() + 1
    sub = rgb[y0:y1, x0:x1].copy(); cl = claro[y0:y1, x0:x1]
    sub[cl] = np.median(rgb[mask & ~claro], axis=0)
    for _ in range(300):
        m = (np.roll(sub, 1, 0) + np.roll(sub, -1, 0) + np.roll(sub, 1, 1) + np.roll(sub, -1, 1)) / 4
        sub[cl] = m[cl]
    rgb[y0:y1, x0:x1] = sub
    px[..., :3] = rgb
    img.pixels.foreach_set(px.ravel())
    img.pack()
bpy.ops.wm.save_mainfile()
print('[bola] pinchos originales puestos:', len(guardar), ' vertices nuevos', len(nuevos))
