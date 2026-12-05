"""Quita el collar (banda + pinchos metalicos del cuello) del modelo de Tripo,
reexporta y renderiza el cuello de cerca para revisar.
Uso: blender --background <archivo.blend> --python collar_quitar.py -- <salida.glb> <dir_renders>
"""
import bpy, bmesh, sys, os, math
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fase1_pulir as P

glb_out, rdir = sys.argv[sys.argv.index('--') + 1:][:2]
scn = bpy.context.scene
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm)
bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
seen, isl = set(), []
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
    isl.append(cur)
isl.sort(key=len, reverse=True)


def is_collar(vs):
    c = sum((v.co for v in vs), Vector()) / len(vs)
    # banda: pieza grande alrededor del cuello / pinchos: piezas pequenas en el anillo del cuello
    if 80 <= len(vs) <= 200 and -0.80 < c.y < -0.55 and 0.4 < c.z < 0.85:
        return True
    return len(vs) <= 8 and -0.80 < c.y < -0.45 and 0.40 < c.z < 0.95
kill = [v for vs in isl[1:] if is_collar(vs) for v in vs]
n_pieces = sum(1 for vs in isl[1:] if is_collar(vs))
bmesh.ops.delete(bm, geom=kill, context='VERTS')
bm.to_mesh(ob.data); bm.free()
ob.data.update()
print('[collar] piezas borradas', n_pieces, 'vertices', len(kill))

# render de control del cuello
scn.render.engine = 'BLENDER_WORKBENCH'
scn.display.shading.light = 'STUDIO'
scn.display.shading.color_type = 'TEXTURE'
scn.render.resolution_x, scn.render.resolution_y = 640, 420
cd = bpy.data.cameras.new("CamCheck")
cam = bpy.data.objects.new("CamCheck", cd)
scn.collection.objects.link(cam)
scn.camera = cam
arm.animation_data.action = bpy.data.actions.get('idle')
scn.frame_set(1)
for name, loc, rot in (('lado', (1.9, -0.9, 0.95), (math.radians(82), 0, math.radians(80))),
                       ('frente', (0.9, -2.4, 0.9), (math.radians(84), 0, math.radians(20)))):
    cam.location = loc
    cam.rotation_euler = rot
    cd.lens = 45
    scn.render.filepath = os.path.join(rdir, f'sincollar_{name}.png')
    bpy.ops.render.render(write_still=True)
bpy.data.objects.remove(cam, do_unlink=True)
P.export(arm, ob, glb_out)
bpy.ops.wm.save_mainfile()
