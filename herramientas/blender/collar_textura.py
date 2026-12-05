"""Repinta la franja del cuello que tapaba el collar clonando la piel de al lado.

Paso 1 (modo 'puntos'): en el .blend con collar, guarda las posiciones del collar.
Paso 2 (modo 'pintar'): en el .blend sin collar, para cada texel de la piel que
estaba bajo el collar, coge el color de un punto de la superficie desplazado
hacia los hombros (+Y) y lo copia, con borde suave. Aplica a color, normal,
rugosidad y metalico para que no quede marca en el relieve.
"""
import bpy, bmesh, sys, json
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from mathutils.geometry import barycentric_transform

args = sys.argv[sys.argv.index('--') + 1:]
mode, pts_json = args[0], args[1]
ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent)
me = ob.data

if mode == 'puntos':
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    seen, pts = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        st, cur = [v], []
        while st:
            x = st.pop()
            if x.index in seen:
                continue
            seen.add(x.index); cur.append(x)
            st.extend(e.other_vert(x) for e in x.link_edges)
        c = sum((x.co for x in cur), Vector()) / len(cur)
        if 80 <= len(cur) <= 200 and -0.80 < c.y < -0.55 and 0.4 < c.z < 0.85:
            # banda: guardamos sus vertices y puntos interpolados en sus aristas
            pts += [list(x.co) for x in cur]
            for x in cur:
                for e in x.link_edges:
                    o = e.other_vert(x)
                    for t in (0.25, 0.5, 0.75):
                        pts.append(list(x.co.lerp(o.co, t)))
    json.dump(pts, open(pts_json, 'w'))
    print('[tex] puntos collar', len(pts))
    sys.exit(0)

# ------------------------------------------------------------- pintar ----
pts = [Vector(p) for p in json.load(open(pts_json))]
kd = KDTree(len(pts))
for i, p in enumerate(pts):
    kd.insert(p, i)
kd.balance()
CORE, FEATHER = 0.06, 0.10
SHIFT = Vector((0, 0.26, 0.0))          # hacia los hombros

bm = bmesh.new(); bm.from_mesh(me)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
uvl = bm.loops.layers.uv.active
bm.faces.ensure_lookup_table()
# solo la isla del cuerpo (la mas grande): asi nunca clonamos un pincho o un diente
bm.verts.ensure_lookup_table()
seen, isl = set(), []
for v in bm.verts:
    if v.index in seen:
        continue
    st, cur = [v], set()
    while st:
        x = st.pop()
        if x.index in seen:
            continue
        seen.add(x.index); cur.add(x.index)
        st.extend(e.other_vert(x) for e in x.link_edges)
    isl.append(cur)
body_ids = max(isl, key=len)
body_faces = [f for f in bm.faces if f.verts[0].index in body_ids]
from mathutils.bvhtree import BVHTree as _B
_verts = [v.co.copy() for v in bm.verts]
_polys = [[v.index for v in f.verts] for f in body_faces]
bvh = _B.FromPolygons(_verts, _polys)
face_of = body_faces
imgs = [i for i in bpy.data.images if i.size[0] > 0 and any(k in i.name.lower() for k in
        ('basecolor', 'normal', 'roughness', 'metallic'))]
W, H = imgs[0].size
arrs = {i.name: np.array(i.pixels[:], dtype=np.float32).reshape(H, W, 4) for i in imgs}
src = {k: a.copy() for k, a in arrs.items()}
base_key = next(k for k in arrs if 'basecolor' in k.lower())
SHIFTS = [Vector((0, s, dz)) for s in (0.26, 0.32, 0.20, 0.40) for dz in (0.0, -0.06)]


def uv_at(p):
    loc, nrm, fi, d = bvh.find_nearest(p)
    f = face_of[fi]
    a, b, c = (l.vert.co for l in f.loops)
    ua, ub, uc = (l[uvl].uv.to_3d() for l in f.loops)
    return barycentric_transform(loc, a, b, c, ua, ub, uc)


count = 0
for f in body_faces:
    vs = [l.vert.co for l in f.loops]
    if min((kd.find(v)[2] for v in vs)) > FEATHER + 0.05:
        continue
    uvs = [l[uvl].uv for l in f.loops]
    xs = [u.x * W for u in uvs]; ys = [u.y * H for u in uvs]
    x0, x1 = max(int(min(xs)), 0), min(int(max(xs)) + 1, W - 1)
    y0, y1 = max(int(min(ys)), 0), min(int(max(ys)) + 1, H - 1)
    (ax, ay), (bx, by), (cx, cy) = zip(xs, ys)
    den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(den) < 1e-9:
        continue
    for py in range(y0, y1 + 1):
        for px in range(x0, x1 + 1):
            X, Y = px + 0.5, py + 0.5
            l1 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / den
            l2 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / den
            l3 = 1 - l1 - l2
            if l1 < -0.01 or l2 < -0.01 or l3 < -0.01:
                continue
            p = vs[0] * l1 + vs[1] * l2 + vs[2] * l3
            d = kd.find(p)[2]
            if d > FEATHER:
                continue
            w = 1.0 if d < CORE else 1.0 - (d - CORE) / (FEATHER - CORE)
            # prueba varios desplazamientos y se queda con el primero que sea piel verde
            for sh in SHIFTS:
                suv = uv_at(p + sh)
                sx = min(max(int(suv.x * W), 0), W - 1); sy = min(max(int(suv.y * H), 0), H - 1)
                r_, g_, b_ = src[base_key][sy, sx][:3]
                if g_ > r_ * 1.06 and g_ > 0.12:
                    break
            for k in arrs:
                arrs[k][py, px] = arrs[k][py, px] * (1 - w) + src[k][sy, sx] * w
            count += 1
for i in imgs:
    i.pixels[:] = arrs[i.name].ravel()
    i.pack()
bm.free()
bpy.ops.wm.save_mainfile()
print('[tex] texels repintados', count, 'en', len(imgs), 'texturas')
