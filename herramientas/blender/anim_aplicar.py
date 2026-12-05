"""Aplica anim_v2 al rig de la criatura, renderiza fotogramas de control y exporta .glb.
Uso: blender --background <archivo.blend> --python anim_aplicar.py -- <salida.glb> <dir_renders>
"""
import bpy, sys, os, math, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim_v2, fase1_pulir as P
importlib.reload(anim_v2)

glb_out, render_dir = sys.argv[sys.argv.index('--') + 1:][:2]
scn = bpy.context.scene
scn.render.fps = 25
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
mesh = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm)
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)

# --- piezas sueltas (pinchos, garras...): copian el peso de la piel mas cercana,
#     asi se mueven pegadas al cuerpo aunque la cola se doble mucho.
#     Los dientes mantienen su regla (mandibula / cabeza).
import bmesh
from mathutils.kdtree import KDTree
from mathutils import Vector
bm = bmesh.new(); bm.from_mesh(mesh.data); bm.verts.ensure_lookup_table()
seen, islands = set(), []
for v in bm.verts:
    if v.index in seen:
        continue
    stack, isl = [v], []
    while stack:
        x = stack.pop()
        if x.index in seen:
            continue
        seen.add(x.index); isl.append(x.index)
        stack.extend(e.other_vert(x) for e in x.link_edges)
    islands.append(isl)
bm.free()
islands.sort(key=len, reverse=True)
body = islands[0]
me = mesh.data
kd = KDTree(len(body))
for i in body:
    kd.insert(me.vertices[i].co, i)
kd.balance()
gname = {g.index: g.name for g in mesh.vertex_groups}
fixed = 0
cejas_ = [arm.data.bones[b].head_local for b in ('brow.L', 'brow.R') if b in arm.data.bones]
for isl in islands[1:]:
    c = sum((me.vertices[i].co for i in isl), Vector()) / len(isl)
    # OJOS (la pieza justo debajo del hueso de la ceja): rigidos a la cabeza. Copiando la piel de
    # alrededor, al Colt se le pegaba el ojo izquierdo a la ceja y al fruncirla se le hundia
    if any((c - b_).length < 0.08 and c.z < b_.z for b_ in cejas_):
        for g in mesh.vertex_groups:
            g.remove(isl)
        mesh.vertex_groups['head'].add(isl, 1.0, 'REPLACE')
        fixed += 1
        continue
    # boca: se queda como estaba (dientes). Cada criatura puede definir su zona en la
    # propiedad 'boca' de la malla = [y_max, z_min, z_max] (por defecto la del dino)
    by, bz0, bz1 = mesh.get('boca', (-0.60, -1e9, 0.95))
    if c.y < by and bz0 < c.z < bz1:
        if mesh.get('dientes_orientacion'):
            # diente RIGIDO segun hacia donde apunta: la base (el extremo ancho) arriba -> cuelga
            # de la cabeza; abajo -> sale de la mandibula. Con la boca cerrada las dos encias
            # se tocan y el peso de la piel no basta para decidir (dientes que se despegaban)
            import numpy as np
            Pd = np.array([me.vertices[i].co[:] for i in isl]); Qd = Pd - Pd.mean(0)
            ev, evec = np.linalg.eigh(Qd.T @ Qd); ax_ = evec[:, -1]; td = Qd @ ax_
            ea, eb = td <= np.percentile(td, 15), td >= np.percentile(td, 85)
            sp_ = lambda m: np.linalg.norm(Qd[m] - np.outer(td[m], ax_), axis=1).mean()
            if sp_(ea) < sp_(eb):
                ea, eb = eb, ea
            bz_, tz_ = Pd[ea, 2].mean(), Pd[eb, 2].mean()
            if abs(ax_[2]) < 0.5:
                hueso_ = 'jaw'                       # pieza tumbada (la lengua): con la mandibula
            elif c.y > mesh.get('dientes_fondo_y', 9.0):
                # dientes del FONDO (junto a la comisura): ahi las encias ya no se tocan y la base es
                # el extremo pegado a la piel; el mas ancho engana (el ultimo de arriba se iba abajo)
                dpiel = np.array([kd.find(me.vertices[i].co)[2] for i in isl])
                b0 = Pd[int(np.argmin(dpiel))]
                t0 = Pd[int(np.argmax(np.linalg.norm(Pd - b0, axis=1)))]
                hueso_ = 'head' if b0[2] > t0[2] else 'jaw'
            elif abs(bz_ - tz_) > 0.01:
                hueso_ = 'head' if bz_ > tz_ else 'jaw'
            else:                                    # pieza plana: por altura
                hueso_ = 'jaw' if c.z < mesh.get('dientes_z_corte', 0.565) else 'head'
            for g in mesh.vertex_groups:
                g.remove(isl)
            mesh.vertex_groups[hueso_].add(isl, 1.0, 'REPLACE')
            fixed += 1
            continue
        if mesh.get('dientes_encia'):
            # diente RIGIDO al hueso de su encia: el de mas peso en la piel donde nace
            base = min(isl, key=lambda i: kd.find(me.vertices[i].co)[2])
            _, near, _ = kd.find(me.vertices[base].co)
            ws = {gname[g.group]: g.weight for g in me.vertices[near].groups}
            hueso_ = max(ws, key=ws.get) if ws else 'head'
            for g in mesh.vertex_groups:
                g.remove(isl)
            mesh.vertex_groups[hueso_].add(isl, 1.0, 'REPLACE')
            fixed += 1
        continue
    if mesh.get('piezas_rigidas'):
        # pieza RIGIDA: toda entera con los pesos de la piel donde nace (su vertice mas pegado al
        # cuerpo). Copiando vertice a vertice, una pieza larga (los cuernos del Max, que van hacia
        # atras por encima del cuello) cogia peso del cuello en la punta y se estiraba.
        if len(isl) >= mesh.get('cuerno_min_verts', 10 ** 9) and c.y < -0.4:
            src = {'head': 1.0}                      # cuernos: 100 % cabeza
        else:
            base = min(isl, key=lambda i: kd.find(me.vertices[i].co)[2])
            _, near, _ = kd.find(me.vertices[base].co)
            src = {gname[g.group]: g.weight for g in me.vertices[near].groups}
        for g in mesh.vertex_groups:
            g.remove(isl)
        for n, w in src.items():
            mesh.vertex_groups[n].add(isl, w, 'REPLACE')
        fixed += 1
        continue
    for i in isl:
        _, near, _ = kd.find(me.vertices[i].co)
        src = {gname[g.group]: g.weight for g in me.vertices[near].groups}
        for g in mesh.vertex_groups:
            g.remove([i])
        for n, w in src.items():
            mesh.vertex_groups[n].add([i], w, 'REPLACE')
    fixed += 1
print('[anim] piezas pegadas a la piel:', fixed)

# --- patas RIGIDAS (perro): la planta y los dedos van enteros con su hueso de pata,
#     asi la muneca/tobillo no arrastra la planta al doblarse el antebrazo
if arm.get('ik_plano'):
    pat = {n: arm.data.bones[n].head_local for n in ('hand.L', 'hand.R', 'foot.L', 'foot.R') if n in arm.data.bones}
    for v in me.vertices:
        if v.co.z > 0.20:
            continue
        n = min(pat, key=lambda k: (Vector((v.co.x, v.co.y)) - Vector((pat[k].x, pat[k].y))).length)
        if (Vector((v.co.x, v.co.y)) - Vector((pat[n].x, pat[n].y))).length > 0.30:
            continue
        w = min(1.0, max(0.0, (0.19 - v.co.z) / 0.07))
        w = w * w * (3 - 2 * w)
        if w <= 0:
            continue
        old_w = {gname[g.group]: g.weight for g in v.groups}
        tot = sum(old_w.values()) or 1.0
        for g in mesh.vertex_groups:
            g.remove([v.index])
        for k, val in old_w.items():
            if val * (1 - w) / tot > 0.005:
                mesh.vertex_groups[k].add([v.index], val * (1 - w) / tot, 'REPLACE')
        mesh.vertex_groups[n].add([v.index], w + (old_w.get(n, 0.0) / tot) * (1 - w), 'REPLACE')
    print('[anim] patas rigidas')

import rig_ik
print('[anim] IK anadido:', rig_ik.add_ik(arm))
acts = anim_v2.build_all(arm)

# fotogramas de control
scn.render.engine = 'BLENDER_WORKBENCH'
scn.display.shading.light = 'STUDIO'
scn.display.shading.color_type = 'TEXTURE'
scn.render.resolution_x, scn.render.resolution_y = 640, 420
cd = bpy.data.cameras.new("CamCheck")
cam = bpy.data.objects.new("CamCheck", cd)
scn.collection.objects.link(cam)
scn.camera = cam
cam.location = (3.4, -2.2, 1.35)
cam.rotation_euler = (math.radians(76), 0, math.radians(57))
cd.lens = 36
if '--cola' in sys.argv:
    cam.location = (0, 0.2, 5.0)
    cam.rotation_euler = (0, 0, 0)
    cd.lens = 40
checks = {'idle': (1, 75) if 'idle_action' in acts else (1, 75, 175, 190, 205, 225), 'walk': (1, 8, 16), 'attack0': (1, 11, 18, 27),
          'impact': (4, 26, 30), 'victory': (16, 22, 58)}
if '--cola' in sys.argv:   # vista cenital para ver el meneo de la cola
    cam_top = True
else:
    cam_top = False
if 'idle_action' in acts:
    checks['idle_action'] = (1, 40, 62, 70, 86, 100)
for name, frames in checks.items():
    arm.animation_data.action = acts[name]
    for fr in frames:
        scn.frame_set(fr)
        scn.render.filepath = os.path.join(render_dir, f'v2_{name}_{fr:02d}.png')
        bpy.ops.render.render(write_still=True)
bpy.data.objects.remove(cam, do_unlink=True)
arm.animation_data.action = acts['idle']
scn.frame_set(1)
P.export(arm, mesh, glb_out)
bpy.ops.wm.save_mainfile()
print('[anim] ok', {k: int(v.frame_range[1]) for k, v in acts.items()})
