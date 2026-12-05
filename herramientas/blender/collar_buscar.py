"""Lista las islas de la malla con su centro, tamano y color medio de textura."""
import bpy, bmesh, sys, json
from mathutils import Vector
out = sys.argv[sys.argv.index('--') + 1]
ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent)
me = ob.data
img = next(i for i in bpy.data.images if 'basecolor' in i.name.lower())
W, H = img.size
px = list(img.pixels)
uv = me.uv_layers.active.data
vuv = {}
for l in me.loops:
    vuv.setdefault(l.vertex_index, uv[l.index].uv.copy())
bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
seen, isl = set(), []
for v in bm.verts:
    if v.index in seen: continue
    st, cur = [v], []
    while st:
        x = st.pop()
        if x.index in seen: continue
        seen.add(x.index); cur.append(x.index)
        st.extend(e.other_vert(x) for e in x.link_edges)
    isl.append(cur)
bm.free()
res = []
for k, ids in enumerate(sorted(isl, key=len, reverse=True)):
    cs = [me.vertices[i].co for i in ids]
    c = sum(cs, Vector()) / len(cs)
    mn = [min(p[a] for p in cs) for a in range(3)]; mx = [max(p[a] for p in cs) for a in range(3)]
    col = [0, 0, 0]
    for i in ids[::max(1, len(ids)//50)]:
        u, v = vuv.get(i, (0, 0))
        x = min(W - 1, max(0, int(u * W))); y = min(H - 1, max(0, int(v * H)))
        p = (y * W + x) * 4
        for a in range(3): col[a] += px[p + a]
    n = len(ids[::max(1, len(ids)//50)])
    res.append({'i': k, 'verts': len(ids), 'c': [round(x, 2) for x in c],
                'size': [round(mx[a] - mn[a], 2) for a in range(3)], 'rgb': [round(x / n, 2) for x in col]})
json.dump(res, open(out, 'w'), indent=0)
