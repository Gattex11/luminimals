"""DIENTES UNIDOS punta con punta (reloj de arena: uno de arriba y otro de abajo hechos UNA sola pieza en
el modelo de Tripo). Asi no se pueden repartir entre cabeza y mandibula sin estirarse: se corta la
malla por la cintura (se borran las caras que la cruzan) y quedan dos dientes sueltos.
Uso: blender --background max_rig.blend --python max_separar_dientes.py
"""
import bpy, bmesh
import numpy as np
ob = bpy.data.objects['LightdrogMax']; me = ob.data
bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
vis, islas = set(), []
for v in bm.verts:
    if v.index in vis: continue
    p, s = [v], []; vis.add(v.index)
    while p:
        x = p.pop(); s.append(x.index)
        for e in x.link_edges:
            o = e.other_vert(x)
            if o.index not in vis: vis.add(o.index); p.append(o)
    islas.append(s)
islas.sort(key=len, reverse=True)
by, bz0, bz1 = ob['boca']
borrar = set(); n = 0; cortadas = {}
for isl in islas[1:]:
    P = np.array([bm.verts[i].co[:] for i in isl]); c = P.mean(0)
    if not (c[1] < by and bz0 < c[2] < bz1) or len(isl) < 30:
        continue
    Q = P - c; ev, evec = np.linalg.eigh(Q.T @ Q); ax = evec[:, -1]; t = Q @ ax
    if abs(ax[2]) < 0.7 or ev[-1] < 6.0 * ev[-2]:     # vertical y ALARGADA (dos dientes en fila)
        continue
    cortes = np.linspace(t.min(), t.max(), 13)
    an = []
    for k in range(12):
        m = (t >= cortes[k]) & (t <= cortes[k + 1])
        an.append(np.linalg.norm(Q[m] - np.outer(t[m], ax), axis=1).mean() if m.sum() >= 3 else 0.0)
    an = np.array(an); k = 3 + int(np.argmin(an[3:9]))
    if not (min(an[0], an[-1]) > 0.55 * an.max() and an[k] < 0.4 * an[:k].max() and an[k] < 0.4 * an[k + 1:].max()):
        continue
    cint = (cortes[k] + cortes[k + 1]) / 2
    lado = {i: (t[j] > cint) for j, i in enumerate(isl)}
    cortadas.update(lado)
    for i in isl:
        for f in bm.verts[i].link_faces:
            if len({lado[v.index] for v in f.verts}) > 1:
                borrar.add(f)
    n += 1
    print('[separar] dientes unidos en', np.round(c, 3))
bmesh.ops.delete(bm, geom=list(borrar), context='FACES_ONLY')
# y las aristas que aun crucen la cintura (sueltas, sin cara): si no, las dos mitades siguen unidas
bm.edges.ensure_lookup_table()
cruzan = [e for e in bm.edges if e.verts[0].index in cortadas and e.verts[1].index in cortadas
          and cortadas[e.verts[0].index] != cortadas[e.verts[1].index]]
bmesh.ops.delete(bm, geom=cruzan, context='EDGES')
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
bm.to_mesh(me); bm.free(); me.update()
bpy.ops.wm.save_mainfile()
print('[separar] piezas cortadas:', n, ' caras borradas:', len(borrar), ' aristas sueltas:', len(cruzan))
