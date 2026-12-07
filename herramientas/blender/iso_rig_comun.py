"""Esqueleto + pesos SIMETRICOS para los isopodos (Pup, Colt...): lo comun a todos.

Cada criatura pone sus datos (huesos del lado +X, antenas, a que hueso van sus piezas sueltas) y llama a
riggear(). Pasos:
  1. armadura: los huesos .L se espejan a .R. Roll: huesos horizontales con z local hacia arriba; los casi
     verticales (patas, antenas) con z local hacia delante (-Y)
  2. pesos por bone heat sobre una copia remallada por voxeles (las mallas de Tripo tienen piezas que se
     cruzan) y transferidos por cercania (4 vecinos)
  3. patas exclusivas: un vertice de pata solo se queda con los huesos de SU pata (la mas cercana); asi dos
     patas juntas no se arrastran la una a la otra
  4. antenas: los vertices cerca de la linea de la antena se pesan a lo largo de sus dos huesos
  5. piezas sueltas (ojos, pinzas, abanico...): rigidas al hueso que diga pieza_suelta(centro)
  6. simetria: el lado +X copia los pesos de su gemelo -X con .L <-> .R (la malla es simetrica vertice a vertice)
"""
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree


def espejo(n):
    if n.endswith('.L'):
        return n[:-2] + '.R'
    if n.endswith('.R'):
        return n[:-2] + '.L'
    return n


def _dist_seg(p, a, b):
    a, b = np.array(a), np.array(b)
    t = np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(p - (a + np.outer(t, b - a)), axis=1), t


def _islas(me):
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
    return islas


def riggear(ob, nombre_rig, huesos, antenas=(), patas=(), pieza_suelta=None, voxel=0.012, tag='iso_rig', tol_espejo=1e-5):
    """huesos: [(nombre, cabeza, punta, padre)] solo los del lado +X (y los centrales).
    antenas: [(hueso_base, hueso_punta, padre, a0, a1, a2, radio, filtro(V)->mascara)] del lado L (+X).
    patas: [[huesos de una pata .L], ...] para que cada vertice de pata se quede solo con la suya.
    pieza_suelta(centro: Vector) -> hueso (o None = dejar los pesos del bone heat).
    tol_espejo: distancia maxima a la pareja reflejada de cada vertice (exacto en mallas espejadas por
    script; algo mas en una malla que ya vino simetrica a mano: el lado +X copia los pesos de su pareja)."""
    scn = bpy.context.scene
    scn.render.fps = 25
    me = ob.data
    todos = []
    for n, h, t, p in huesos:
        todos.append((n, h, t, p))
        if n.endswith('.L'):
            todos.append((espejo(n), (-h[0], h[1], h[2]), (-t[0], t[1], t[2]), espejo(p) if p else None))

    # ------------------------------------------------------------ armadura
    for o in [o for o in scn.objects if o.type == 'ARMATURE']:
        bpy.data.objects.remove(o, do_unlink=True)
    ad = bpy.data.armatures.new(nombre_rig)
    arm = bpy.data.objects.new(nombre_rig, ad)
    scn.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    for o in bpy.context.selected_objects:
        o.select_set(False)
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for n, h, t, p in todos:
        eb = ad.edit_bones.new(n)
        eb.head, eb.tail = Vector(h), Vector(t)
        d = (Vector(t) - Vector(h)).normalized()
        eb.align_roll(Vector((0, 0, 1)) if abs(d.z) < 0.7 else Vector((0, -1, 0)))
    for n, h, t, p in todos:
        if p:
            ad.edit_bones[n].parent = ad.edit_bones[p]
            ad.edit_bones[n].use_connect = (Vector(ad.edit_bones[p].tail) - Vector(h)).length < 1e-6
    bpy.ops.object.mode_set(mode='OBJECT')
    deforma = [n for n, *_ in todos if n != 'root']
    ad.bones['root'].use_deform = False

    # ------------------------------------------------------------ bone heat en un proxy remallado
    for g in list(ob.vertex_groups):
        ob.vertex_groups.remove(g)
    for m in list(ob.modifiers):
        ob.modifiers.remove(m)
    proxy = ob.copy()
    proxy.data = me.copy()
    scn.collection.objects.link(proxy)
    rm = proxy.modifiers.new('Remesh', 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = voxel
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
    G = {n: (ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)) for n in deforma}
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

    # ------------------------------------------------------------ patas exclusivas
    n_patas = 0
    if patas:
        segs = []                                   # (indice de pata, lado, a, b)
        cabeza = {n: h for n, h, t, p in todos}
        punta = {n: t for n, h, t, p in todos}
        for k, pata in enumerate(patas):
            for lado in ('L', 'R'):
                for hb in pata:
                    nb = hb if lado == 'L' else espejo(hb)
                    segs.append((k, lado, cabeza[nb], punta[nb]))
        D = np.stack([_dist_seg(V, a, b)[0] for _, _, a, b in segs], axis=1)
        cerca = np.argmin(D, axis=1)
        for i in range(len(V)):
            k, lado = segs[cerca[i]][0], segs[cerca[i]][1]
            suyos = {hb if lado == 'L' else espejo(hb) for hb in patas[k]}
            de_patas = {n for n in W[i] if any(n == (hb if l == 'L' else espejo(hb)) for pt in patas for hb in pt for l in 'LR')}
            if de_patas - suyos:
                W[i] = {n: w for n, w in W[i].items() if n in suyos or n not in de_patas}
                n_patas += 1

    # ------------------------------------------------------------ antenas
    n_ant = 0
    for base, pta, padre, a0, a1, a2, radio, filtro in antenas:
        for lado in ('L', 'R'):
            s = 1 if lado == 'L' else -1
            p0, p1, p2 = [(c[0] * s, c[1], c[2]) for c in (a0, a1, a2)]
            d1, t1 = _dist_seg(V, p0, p1)
            d2, t2 = _dist_seg(V, p1, p2)
            mask = (np.minimum(d1, d2) < radio) & (V[:, 0] * s > 0) & filtro(V)
            b = base[:-2] + '.' + lado
            t = pta[:-2] + '.' + lado
            for i in np.nonzero(mask)[0]:
                if d2[i] < d1[i] or t1[i] > 0.6:
                    W[i] = {t: min(1.0, 0.5 + t2[i]), b: max(0.0, 0.5 - t2[i])}
                else:
                    W[i] = {b: min(1.0, 0.5 + t1[i]), padre: max(0.0, 0.5 - t1[i])}
                n_ant += 1

    # ------------------------------------------------------------ piezas sueltas
    islas = _islas(me)
    n_sueltas = 0
    for isla in islas[1:]:
        c = Vector(V[isla].mean(axis=0))
        hb = pieza_suelta(c) if pieza_suelta else 'head'
        if hb:
            if c.x < 0 and hb.endswith('.L'):
                hb = espejo(hb)
            for i in isla:
                W[i] = {hb: 1.0}
            n_sueltas += 1

    # ------------------------------------------------------------ huecos del bone heat
    # (pinchos o aletas finas que el proxy remallado no llega a cubrir): el peso del vertice pesado mas cercano
    con = [i for i, w in enumerate(W) if sum(w.values()) > 0]
    n_huecos = len(W) - len(con)
    if n_huecos and con:
        kdc = KDTree(len(con))
        for k, i in enumerate(con):
            kdc.insert(V[i], k)
        kdc.balance()
        for i, w in enumerate(W):
            if sum(w.values()) <= 0:
                W[i] = dict(W[con[kdc.find(V[i])[1]]])

    # ------------------------------------------------------------ simetria
    kdm = KDTree(len(V))
    for i, p in enumerate(V):
        kdm.insert(p, i)
    kdm.balance()
    for i in np.nonzero(V[:, 0] > 1e-6)[0]:
        _, j, d = kdm.find((-V[i, 0], V[i, 1], V[i, 2]))
        assert d < tol_espejo, (i, d)
        W[i] = {espejo(n): w for n, w in W[j].items()}

    sin_peso = 0
    for i, w in enumerate(W):
        tot = sum(w.values())
        if tot <= 0:
            w = {'hips': 1.0}
            tot = 1.0
            sin_peso += 1
        for n, val in w.items():
            G[n].add([i], val / tot, 'REPLACE')
    print('[%s] %d huesos, antenas %d vertices, piezas sueltas %d de %d, patas corregidas %d, huecos rellenados %d, sin peso %d' % (
        tag, len(ad.bones), n_ant, n_sueltas, len(islas) - 1, n_patas, n_huecos, sin_peso))
    return arm
