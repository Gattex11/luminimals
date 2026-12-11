"""(LIGHTDROG OSCURO, copia del rig del Max) Esqueleto limpio de cuadrupedo para el modelo de Tripo + pesos + animaciones + .glb

Huesos colocados a partir de las vistas ortograficas del modelo preparado
(Z arriba, mira a -Y, 2.5 unidades de largo). Mismos nombres de hueso que nuestro
pipeline, asi reutilizamos las animaciones de fase1_pulir.

Uso: blender --background <copia.blend> --python tripo_rig.py -- <salida.glb> <dir_renders>
"""
import bpy, bmesh, sys, os, math
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fase1_pulir as P
import dark_cfg as CFG                 # la cabeza esta agrandada (dark_simetria_total): huesos y zonas, igual

glb_out, render_dir = sys.argv[sys.argv.index('--') + 1:][:2]

BONES = [
    # medidos en las vistas ortograficas del Oscuro preparado (x2, Z arriba, mira a -Y). Casi como el Max,
    # pero mas ancho de patas y con la boca abierta en reposo
    ("root",  (0, 0.10, 0.0),    (0, -0.25, 0.0),   None),
    ("hips",  (0, 0.05, 0.52),   (0, -0.15, 0.55),  "root"),
    ("spine", (0, -0.15, 0.55),  (0, -0.50, 0.60),  "hips"),
    ("neck",  (0, -0.50, 0.60),  (0, -0.72, 0.64),  "spine"),
    ("head",  tuple(CFG.cab((0, -0.73, 0.64))),  tuple(CFG.cab((0, -1.00, 0.56))),  "neck"),
    ("jaw",   tuple(CFG.cab((0, -0.78, 0.52))),  tuple(CFG.cab((0, -0.95, 0.39))),  "head"),
    ("tail1", (0, 0.05, 0.52),   (0, 0.35, 0.45),   "hips"),
    ("tail2", (0, 0.35, 0.45),   (0, 0.65, 0.30),   "tail1"),
    ("tail3", (0, 0.65, 0.30),   (0, 0.88, 0.28),   "tail2"),
    ("tail4", (0, 0.88, 0.28),   (0, 0.97, 0.48),   "tail3"),
    ("tail5", (0, 0.97, 0.48),   (0, 0.88, 0.74),   "tail4"),
]
for side, sx in (("L", 1), ("R", -1)):
    BONES += [
        (f"thigh.{side}",   (0.20 * sx, 0.02, 0.48),  (0.25 * sx, -0.04, 0.28), "hips"),
        (f"shin.{side}",    (0.25 * sx, -0.04, 0.28), (0.28 * sx, 0.17, 0.17),  f"thigh.{side}"),
        (f"foot.{side}",    (0.28 * sx, 0.17, 0.17),  (0.35 * sx, 0.05, 0.02),  f"shin.{side}"),
        (f"arm.{side}",     (0.24 * sx, -0.50, 0.48), (0.31 * sx, -0.52, 0.29), "spine"),
        (f"forearm.{side}", (0.31 * sx, -0.52, 0.29), (0.35 * sx, -0.62, 0.10), f"arm.{side}"),
        (f"hand.{side}",    (0.35 * sx, -0.62, 0.10), (0.38 * sx, -0.74, 0.02), f"forearm.{side}"),
    ]

scn = bpy.context.scene
scn.render.fps = 25
ob = bpy.data.objects['LightdrogDark']
P.BONES = BONES
P.NAME = "LightdrogDark"
arm = P.build_rig(scn)

# --- pesos: bone heat sobre una copia remallada por voxeles (cerrada y sin cruces),
#     y transferencia al modelo original por cercania. La malla de Tripo tiene
#     bordes abiertos y piezas que se cruzan, y ahi el bone heat directo falla.
from mathutils.kdtree import KDTree
proxy = ob.copy()
proxy.data = ob.data.copy()
proxy.name = "_proxy_pesos"
scn.collection.objects.link(proxy)
rm = proxy.modifiers.new("Remesh", 'REMESH')
rm.mode = 'VOXEL'
rm.voxel_size = 0.025
for o in bpy.context.selected_objects:
    o.select_set(False)
bpy.context.view_layer.objects.active = proxy
proxy.select_set(True)
bpy.ops.object.modifier_apply(modifier="Remesh")
proxy.select_set(True)
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
pm = proxy.data
proxy_unw = sum(1 for v in pm.vertices if not v.groups)
names = [g.name for g in proxy.vertex_groups]
kd = KDTree(len(pm.vertices))
for v in pm.vertices:
    kd.insert(v.co, v.index)
kd.balance()
pw = [{proxy.vertex_groups[g.group].name: g.weight for g in v.groups} for v in pm.vertices]
# el original queda emparentado al rig con su modificador Armature y los mismos grupos
for o in bpy.context.selected_objects:
    o.select_set(False)
ob.select_set(True)
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type='ARMATURE_NAME')
for n in names:
    if n not in ob.vertex_groups:
        ob.vertex_groups.new(name=n)
og = {g.name: g for g in ob.vertex_groups}
for v in ob.data.vertices:
    acc = {}
    tot = 0.0
    for co, idx, dist in kd.find_n(v.co, 4):
        w = 1.0 / max(dist, 1e-4)
        tot += w
        for n, val in pw[idx].items():
            acc[n] = acc.get(n, 0.0) + val * w
    for n, val in acc.items():
        if val / tot > 0.01:
            og[n].add([v.index], val / tot, 'REPLACE')
bpy.data.objects.remove(proxy, do_unlink=True)
print('[tripo] proxy sin peso', proxy_unw)

# --- islas sueltas (dientes, pinchos, garras...): rigidas a un hueso
bm = bmesh.new()
bm.from_mesh(ob.data)
bm.verts.ensure_lookup_table()
seen = set()
islands = []
for v in bm.verts:
    if v.index in seen:
        continue
    stack, isl = [v], []
    while stack:
        x = stack.pop()
        if x.index in seen:
            continue
        seen.add(x.index)
        isl.append(x.index)
        stack.extend(e.other_vert(x) for e in x.link_edges)
    islands.append(isl)
bm.free()
islands.sort(key=len, reverse=True)
groups = {g.name: g for g in ob.vertex_groups}
me = ob.data
limbs = ("thigh", "shin", "foot", "arm", "forearm", "hand")
fixed = 0
for isl in islands[1:]:                       # la mayor es el cuerpo: se queda con bone heat
    c = sum((me.vertices[i].co for i in isl), Vector()) / len(isl)
    c0 = CFG.cab_inv(c)                        # las reglas, sobre el modelo sin agrandar la cabeza
    # zona de la boca: dientes de abajo -> mandibula, de arriba -> cabeza
    if c0.y < -0.78 and 0.33 < c0.z < 0.62:
        bone = "jaw" if c0.z < 0.47 else "head"
    elif c0.y < -0.66 and c0.z >= 0.62:
        bone = "head"                                # cuernos y pinchos de la cabeza
    elif c.z < 0.16:
        bone = min((b for b in BONES if b[0].startswith(("foot", "hand"))),
                   key=lambda b: P._seg_dist(c, b[1], b[2]))[0]
    else:
        bone = P._nearest_bone(c)
    for g in ob.vertex_groups:
        g.remove(isl)
    groups[bone].add(isl, 1.0, 'REPLACE')
    fixed += 1
unweighted = [v.index for v in me.vertices if not v.groups]
for i in unweighted:
    groups[P._nearest_bone(me.vertices[i].co)].add([i], 1.0, 'REPLACE')

# --- animaciones (las de nuestro pipeline, mismos nombres de hueso)
acts = P.animate(arm)
# mismo caracter de animacion que el Max (anim_v2 lee estas propiedades del rig); la boca ya esta
# muy abierta en reposo: la mandibula se abre menos
for k, v in {'balanceo': 0.25, 'ik_plano': True, 'agacha': 0.3, 'olfato': 0.55, 'idle_action': True, 'columna': 0.25,
             'ataques_extra': True, 'mandibula_cierre_max': 3.0, 'idle_action_tipo': 'colt', 'cola_suelo': True,
             'curva_giro': 0.45, 'erguir': 0.6, 'mandibula_abre': 0.8, 'ik_alcance': 0.936}.items():
    arm[k] = v
ob['boca'] = [CFG.cab((0, -0.78, 0.5)).y, CFG.cab((0, -0.9, 0.33)).z, CFG.cab((0, -0.9, 0.62)).z]           # zona de dientes (y_max, z_min, z_max) para anim_aplicar
ob['dientes_encia'] = True
ob['piezas_rigidas'] = True

# --- comprobacion: renders de algunas poses
scn.render.engine = 'BLENDER_WORKBENCH'
scn.display.shading.light = 'STUDIO'
scn.display.shading.color_type = 'TEXTURE'
scn.render.resolution_x, scn.render.resolution_y = 900, 560
cd = bpy.data.cameras.new("CamCheck")
cam = bpy.data.objects.new("CamCheck", cd)
scn.collection.objects.link(cam)
scn.camera = cam
cam.location = (3.2, -2.6, 1.5)
cam.rotation_euler = (math.radians(72), 0, math.radians(51))
cd.lens = 40
for name, frame in (('idle', 1), ('attack0', 14), ('victory', 16), ('walk', 7)):
    arm.animation_data.action = acts[name]
    scn.frame_set(frame)
    scn.render.filepath = os.path.join(render_dir, f'dark_pose_{name}.png')
    bpy.ops.render.render(write_still=True)
bpy.data.objects.remove(cam, do_unlink=True)
arm.animation_data.action = acts['idle']
scn.frame_set(1)

P.export(arm, ob, glb_out)
bpy.ops.wm.save_mainfile()
print('[tripo] islas rigidas', fixed, 'sin peso tras bone heat', len(unweighted), 'huesos', len(arm.data.bones))
