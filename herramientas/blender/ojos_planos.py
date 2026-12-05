"""Quita los globos oculares y RELLENA la cuenca para que el ojo pintado quede al ras
(estilo Invizimals). Guarda centro/eje/radio de cada ojo en ob['ojos_planos'] para que
repintar.py pinte el ojo encima de la superficie ya aplanada.

Uso: blender --background <archivo.blend> --python ojos_planos.py
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector

CUENCA_R = 1.05    # radio (en radios del globo) de la zona que se alisa
CUENCA_IT = 40

ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.type == 'ARMATURE')
me = ob.data
alb = next(n.image for n in ob.active_material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image.name.endswith('albedo'))
W, H = alb.size
px = np.array(alb.pixels[:], dtype=np.float32).reshape(H, W, 4)

bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
uvl = bm.loops.layers.uv.active
visto, islas = set(), []
for v in bm.verts:
    if v.index in visto:
        continue
    pila, isla = [v], []
    visto.add(v.index)
    while pila:
        x = pila.pop(); isla.append(x)
        for e in x.link_edges:
            o = e.other_vert(x)
            if o.index not in visto:
                visto.add(o.index); pila.append(o)
    islas.append(isla)

ss = lambda a, b, t: (lambda u: u * u * (3 - 2 * u))(min(max((t - a) / (b - a), 0.0), 1.0))
ojos, quitar = [], []
for isla in islas:
    if len(isla) > 200:
        continue
    cols = []
    for v in isla:
        for l in v.link_loops:
            u = l[uvl].uv
            cols.append(px[int(u.y * H) % H, int(u.x * W) % W, :3])
    if not cols:
        continue                       # vertices sueltos sin caras
    med = np.median(cols, 0)
    C_ = np.array(cols)
    frac_rojo = float(((C_[:, 0] > 0.35) & (C_[:, 0] > 1.8 * C_[:, 1])).mean())
    # globo ocular: rojo en la mediana (dino) o una buena parte roja (dragon: la parte de
    # atras del globo esta pintada de verde)
    if len(isla) > 60: print("[ojos_planos] isla", len(isla), "rojo %.2f" % frac_rojo)
    if not ((med[0] > 0.35 and med[0] > 1.8 * med[1]) or frac_rojo > 0.10):
        continue
    P = np.array([v.co[:] for v in isla])
    sol = np.linalg.lstsq(np.c_[2 * P, np.ones(len(P))], (P ** 2).sum(1), rcond=None)[0]
    c = Vector(sol[:3].tolist())
    rad = math.sqrt(max(sol[3] + c.dot(c), 1e-8))
    ax = Vector()
    for v in isla:
        for l in v.link_loops:
            u = l[uvl].uv
            q = px[int(u.y * H) % H, int(u.x * W) % W]
            ax += (v.co - c).normalized() * max(0.0, float(q[0] - q[1]) - 0.2)
    ax.normalize()
    ojos.append([c, ax, rad, isla])
    quitar += isla


# --- forma del ojo = abertura de los parpados: la parte del globo que asoma fuera de la piel
from mathutils.bvhtree import BVHTree
islas_ojo = {id(v) for o_ in ojos for v in o_[3]}
cuerpo_v = [v for v in bm.verts if id(v) not in islas_ojo]
idx_c = {v.index: k for k, v in enumerate(cuerpo_v)}
caras_c = [[idx_c[v.index] for v in f.verts] for f in bm.faces if all(v.index in idx_c for v in f.verts)]
bvh_c = BVHTree.FromPolygons([v.co.copy() for v in cuerpo_v], caras_c)
NB = 48
for o_ in ojos:
    c, ax, rad, isla = o_
    up = (Vector((0, 0, 1)) - ax * ax.z).normalized()
    lado = up.cross(ax)
    caras = {f for v in isla for f in v.link_faces}
    rmax = [0.0] * NB
    for f in caras:
        P = [v.co for v in f.verts]
        for a_ in range(9):
            for b_ in range(9 - a_):
                l1, l2 = a_ / 8, b_ / 8
                q = P[0] * l1 + P[1] * l2 + P[2] * (1 - l1 - l2)
                if (q - c).dot(ax) <= 0:
                    continue
                loc, nrm, _, _ = bvh_c.find_nearest(q)
                if loc is not None and (q - loc).dot(nrm) < 0.002:
                    continue                                  # tapado por el parpado
                d = q - c
                u, w = d.dot(lado), d.dot(up)
                k = int((math.atan2(w, u) + math.pi) / (2 * math.pi) * NB) % NB
                rmax[k] = max(rmax[k], math.hypot(u, w))
    # rellenar huecos y suavizar el contorno
    for _ in range(NB):
        if all(rmax):
            break
        rmax = [r_ if r_ else max(rmax[(k - 1) % NB], rmax[(k + 1) % NB]) for k, r_ in enumerate(rmax)]
    for _ in range(2):
        rmax = [(rmax[(k - 1) % NB] + 2 * rmax[k] + rmax[(k + 1) % NB]) / 4 for k in range(NB)]
    o_[3] = rmax
    print('[ojos_planos] abertura: min %.3f max %.3f (radio globo %.3f)' % (min(rmax), max(rmax), rad))

bmesh.ops.delete(bm, geom=quitar, context='VERTS')
bm.verts.ensure_lookup_table()
zona = []
for v in bm.verts:
    for c, ax, rad, _ in ojos:
        dd = (v.co - c).length
        if dd < rad * CUENCA_R:
            zona.append((v, ss(rad * CUENCA_R, rad * 0.9, dd)))
            break
for _ in range(CUENCA_IT):
    nuevo = []
    for v, wgt in zona:
        m = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
        nuevo.append(v.co.lerp(m, 0.5 * wgt))
    for (v, _), co in zip(zona, nuevo):
        v.co = co
bm.to_mesh(me); bm.free(); me.update()
ob['ojos_planos'] = [list(c) + list(ax) + [rad] + list(rm) for c, ax, rad, rm in ojos]
bpy.ops.wm.save_mainfile()
print('[ojos_planos] globos quitados:', len(ojos), 'cuenca alisada:', len(zona), 'vertices')
