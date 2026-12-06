"""Convierte la Fase 1 construida por codigo en una criatura de juego:
esqueleto de cuadrupedo + pesos, malla unica con UVs, textura horneada
(color + emision de las venas), animaciones y exportacion a .glb.

Uso en Blender (con la escena "Criatura Fase 1" ya construida):
    import fase1_pulir as p; p.run(r"...\\criaturas\\propias\\dino_electrico1.glb")
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix

SCENE = "Criatura Fase 1"
NAME = "DinoElectrico_F1"
TEX_SIZE = 1024
FPS = 25

# ------------------------------------------------------------ esqueleto ----
# (nombre, cabeza, cola, padre)   Z arriba, la criatura mira hacia -Y
BONES = [
    ("root",      (0, 0.10, 0.0),   (0, -0.25, 0.0),  None),
    ("hips",      (0, 0.42, 0.55),  (0, 0.10, 0.58),  "root"),
    ("spine",     (0, 0.10, 0.58),  (0, -0.24, 0.64), "hips"),
    ("neck",      (0, -0.24, 0.64), (0, -0.48, 0.90), "spine"),
    ("head",      (0, -0.48, 0.98), (0, -1.05, 1.12), "neck"),
    ("jaw",       (0, -0.64, 0.92), (0, -1.18, 0.70), "head"),
    ("tail1",     (0, 0.42, 0.55),  (0, 0.74, 0.48),  "hips"),
    ("tail2",     (0, 0.74, 0.48),  (0, 1.02, 0.54),  "tail1"),
    ("tail3",     (0, 1.02, 0.54),  (0, 1.22, 0.74),  "tail2"),
    ("tail4",     (0, 1.22, 0.74),  (0, 1.24, 0.98),  "tail3"),
    ("tail5",     (0, 1.24, 0.98),  (0, 1.10, 1.12),  "tail4"),
]
for side, sx in (("L", 1), ("R", -1)):
    BONES += [
        (f"thigh.{side}", (0.29 * sx, 0.40, 0.46), (0.35 * sx, 0.36, 0.27), "hips"),
        (f"shin.{side}",  (0.35 * sx, 0.36, 0.27), (0.35 * sx, 0.42, 0.12), f"thigh.{side}"),
        (f"foot.{side}",  (0.35 * sx, 0.42, 0.12), (0.35 * sx, 0.24, 0.04), f"shin.{side}"),
        (f"arm.{side}",   (0.28 * sx, -0.26, 0.50), (0.33 * sx, -0.32, 0.30), "spine"),
        (f"forearm.{side}", (0.33 * sx, -0.32, 0.30), (0.33 * sx, -0.36, 0.11), f"arm.{side}"),
        (f"hand.{side}",  (0.33 * sx, -0.36, 0.11), (0.33 * sx, -0.56, 0.04), f"forearm.{side}"),
    ]

HEAD_PARTS = ("F1_Cabeza", "F1_Ojo", "F1_Iris", "F1_Pupila", "F1_Brillo", "F1_Cuerno",
              "F1_Mejilla", "F1_DienteS", "F1_Boca")
JAW_PARTS = ("F1_Mandibula", "F1_DienteI", "F1_Lengua")
NECK_PARTS = ("F1_Collar", "F1_PinchoCollar", "F1_Gema")
CLAWS = {"F1_Garra0": "foot.L", "F1_Garra1": "foot.R", "F1_Garra2": "hand.L", "F1_Garra3": "hand.R"}


def _ctx_scene():
    scn = bpy.data.scenes[SCENE]
    bpy.context.window.scene = scn
    return scn


def _seg_dist(p, a, b):
    a, b = Vector(a), Vector(b)
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (a + ab * t - p).length


def _nearest_bone(p, allowed=None):
    best, bd = None, 1e9
    for n, h, t, _ in BONES:
        if n == "root" or (allowed and n not in allowed):
            continue
        d = _seg_dist(p, h, t)
        if d < bd:
            best, bd = n, d
    return best


# ------------------------------------------------------- 1. mallas fijas ----
def bake_meshes(scn):
    """Aplica modificadores y transformaciones: cada pieza queda en espacio mundo."""
    dg = bpy.context.evaluated_depsgraph_get()
    meshes = [o for o in scn.objects if o.type == 'MESH']
    for ob in meshes:
        ev = ob.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev)
        me.transform(ob.matrix_world)
        old = ob.data
        ob.modifiers.clear()
        ob.data = me
        ob.parent = None
        ob.matrix_world = Matrix.Identity(4)
        if old.users == 0:
            bpy.data.meshes.remove(old)
    for o in list(scn.objects):
        if o.type == 'EMPTY':
            bpy.data.objects.remove(o, do_unlink=True)
    return meshes


# ------------------------------------------------------------ 2. rig ----
def build_rig(scn):
    arm_data = bpy.data.armatures.new(NAME + "_rig")
    arm = bpy.data.objects.new(NAME + "_rig", arm_data)
    scn.collection.objects.link(arm)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    ebs = {}
    for n, h, t, par in BONES:
        eb = arm_data.edit_bones.new(n)
        eb.head, eb.tail = Vector(h), Vector(t)
        eb.roll = 0.0
        ebs[n] = eb
    for n, h, t, par in BONES:
        if par:
            ebs[n].parent = ebs[par]
            ebs[n].use_connect = (Vector(ebs[par].tail) - Vector(h)).length < 1e-4
    bpy.ops.object.mode_set(mode='OBJECT')
    arm.show_in_front = True
    arm_data.display_type = 'STICK'
    return arm


def weight_and_join(scn, arm, meshes):
    body = next(o for o in meshes if o.name == "F1_Cuerpo")
    # pesos automaticos (bone heat) solo para el cuerpo, que es una malla continua
    for o in bpy.context.selected_objects:
        o.select_set(False)
    body.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    # piezas rigidas: todo a un hueso segun la pieza
    for ob in meshes:
        if ob is body:
            continue
        nm = ob.name
        if nm.startswith(JAW_PARTS):
            bone = "jaw"
        elif nm.startswith(HEAD_PARTS):
            bone = "head"
        elif nm.startswith(NECK_PARTS):
            bone = "neck"
        elif nm[:9] in CLAWS:
            bone = CLAWS[nm[:9]]
        else:
            c = sum((v.co for v in ob.data.vertices), Vector()) / max(len(ob.data.vertices), 1)
            bone = _nearest_bone(c, allowed=[b[0] for b in BONES if not b[0].startswith(("thigh", "shin", "foot", "arm", "forearm", "hand", "head", "jaw"))])
        vg = ob.vertex_groups.new(name=bone)
        vg.add(list(range(len(ob.data.vertices))), 1.0, 'REPLACE')
    # unir todo en el cuerpo
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for ob in meshes:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = NAME
    body.data.name = NAME
    return body


# ---------------------------------------------------- 3. UVs y horneado ----
def uv_and_bake(scn, ob):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if not ob.data.uv_layers:
        ob.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01)
    bpy.ops.object.mode_set(mode='OBJECT')

    col_img = bpy.data.images.new(NAME + "_color", TEX_SIZE, TEX_SIZE, alpha=False)
    emi_img = bpy.data.images.new(NAME + "_emision", TEX_SIZE, TEX_SIZE, alpha=False)
    mats = [s.material for s in ob.material_slots if s.material]
    nodes = []
    for m in mats:
        n = m.node_tree.nodes.new('ShaderNodeTexImage')
        m.node_tree.nodes.active = n
        nodes.append((m, n))

    scn.render.engine = 'CYCLES'
    scn.cycles.samples = 4
    scn.cycles.device = 'CPU'
    scn.render.bake.margin = 6
    for m, n in nodes:
        n.image = col_img
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=6)
    for m, n in nodes:
        n.image = emi_img
    bpy.ops.object.bake(type='EMIT', margin=6)
    for m, n in nodes:
        m.node_tree.nodes.remove(n)
    col_img.pack()
    emi_img.pack()

    # material final unico: textura de color + emision (las venas y la gema brillan)
    fm = bpy.data.materials.new(NAME + "_mat")
    fm.use_nodes = True
    nt = fm.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value = 0.9
    bsdf.inputs['Specular IOR Level'].default_value = 0.0
    tc = nt.nodes.new('ShaderNodeTexImage')
    tc.image = col_img
    te = nt.nodes.new('ShaderNodeTexImage')
    te.image = emi_img
    nt.links.new(tc.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(te.outputs['Color'], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = 1.0
    ob.data.materials.clear()
    ob.data.materials.append(fm)
    scn.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE'


# --------------------------------------------------------- 4. animaciones ----
def _key(pb, frame, rot=None, loc=None):
    if rot is not None:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = [math.radians(a) for a in rot]
        pb.keyframe_insert('rotation_euler', frame=frame)
    if loc is not None:
        pb.location = loc
        pb.keyframe_insert('location', frame=frame)


def _new_action(arm, name):
    ad = arm.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    ad.action = act
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
    return act


def _wave(arm, frames, spec):
    """spec: {hueso: [(eje, amplitud_grados, fase_ciclos)], ...}  -> ciclo senoidal en bucle."""
    for f in range(0, frames + 1, 2):
        t = f / frames
        for bone, comps in spec.items():
            pb = arm.pose.bones[bone]
            rot = [0.0, 0.0, 0.0]
            loc = None
            for c in comps:
                axis, amp, ph = c
                val = amp * math.sin(2 * math.pi * (t + ph))
                if axis.startswith('loc'):
                    loc = loc or [0.0, 0.0, 0.0]
                    loc['xyz'.index(axis[-1])] += val
                else:
                    rot['xyz'.index(axis)] += val
            _key(pb, f + 1, rot=rot, loc=loc)


def animate(arm):
    acts = {}
    # idle: respira, cabeza y cola se mecen, la boca se mueve un poco
    acts['idle'] = _new_action(arm, 'idle')
    _wave(arm, 48, {
        'hips':  [('locy', 0.015, 0.0)],
        'spine': [('x', 2.5, 0.0)],
        'neck':  [('x', -3.0, 0.1)],
        'head':  [('x', 4.0, 0.2), ('z', 3.0, 0.0)],
        'jaw':   [('x', 5.0, 0.3)],
        'tail1': [('z', 6.0, 0.0)], 'tail2': [('z', 8.0, 0.1)],
        'tail3': [('z', 10.0, 0.2)], 'tail4': [('z', 12.0, 0.3)], 'tail5': [('z', 14.0, 0.4)],
    })
    # walk: patas en diagonal, la cadera rebota, la cola acompana
    acts['walk'] = _new_action(arm, 'walk')
    _wave(arm, 24, {
        'hips': [('locy', 0.03, 0.25), ('z', 3.0, 0.0)],
        'thigh.L': [('x', 28.0, 0.0)], 'shin.L': [('x', -18.0, 0.15)],
        'thigh.R': [('x', 28.0, 0.5)], 'shin.R': [('x', -18.0, 0.65)],
        'arm.L': [('x', 24.0, 0.5)], 'forearm.L': [('x', -15.0, 0.65)],
        'arm.R': [('x', 24.0, 0.0)], 'forearm.R': [('x', -15.0, 0.15)],
        'head': [('x', 4.0, 0.5)],
        'tail1': [('z', 8.0, 0.0)], 'tail2': [('z', 10.0, 0.1)], 'tail3': [('z', 12.0, 0.2)],
        'tail4': [('z', 12.0, 0.3)], 'tail5': [('z', 12.0, 0.4)],
    })
    # attack0: se encoge, salta hacia delante con la boca abierta y muerde
    acts['attack0'] = _new_action(arm, 'attack0')
    P = arm.pose.bones
    for f, root_y, neck, head, jaw, hips_x in [
            (1, 0.0, 0, 0, 0, 0), (8, -0.10, -12, -12, 25, -6), (14, 0.35, 16, 12, 40, 4),
            (17, 0.40, 12, 8, -2, 2), (22, 0.38, 6, 4, 15, 0), (32, 0.0, 0, 0, 0, 0)]:
        _key(P['root'], f, rot=(0, 0, 0), loc=(0, root_y, 0.08 if 12 <= f <= 17 else 0))
        _key(P['neck'], f, rot=(neck, 0, 0))
        _key(P['head'], f, rot=(head, 0, 0))
        _key(P['jaw'], f, rot=(jaw, 0, 0))
        _key(P['hips'], f, rot=(hips_x, 0, 0))
        for t, k in (('tail1', 0.6), ('tail2', 0.8), ('tail3', 1.0)):
            _key(P[t], f, rot=(-hips_x * 3 * k, 0, 0))
    # impact: retrocede de golpe y se recupera
    acts['impact'] = _new_action(arm, 'impact')
    for f, root_y, sp, head, jaw in [(1, 0, 0, 0, 0), (4, -0.18, -8, -22, 20), (10, -0.12, -5, -10, 8), (18, 0, 0, 0, 0)]:
        _key(P['root'], f, loc=(0, root_y, 0))
        _key(P['spine'], f, rot=(sp, 0, 0))
        _key(P['head'], f, rot=(head, 0, 0))
        _key(P['jaw'], f, rot=(jaw, 0, 0))
    # victory: salto con rugido y cola arriba
    acts['victory'] = _new_action(arm, 'victory')
    for f, z, head, jaw, tail in [(1, 0, 0, 0, 0), (8, -0.05, 6, 5, 5), (14, 0.35, -25, 35, -25),
                                  (20, 0.0, -20, 35, -20), (30, 0.0, -22, 30, -22), (40, 0, 0, 0, 0)]:
        _key(P['root'], f, loc=(0, 0, z))
        _key(P['head'], f, rot=(head, 0, 0))
        _key(P['neck'], f, rot=(head * 0.5, 0, 0))
        _key(P['jaw'], f, rot=(jaw, 0, 0))
        for t, k in (('tail1', 0.5), ('tail2', 0.8), ('tail3', 1.0), ('tail4', 1.0)):
            _key(P[t], f, rot=(tail * k, 0, 0))
    arm.animation_data.action = acts['idle']
    return acts


# ---------------------------------------------------------- 5. exportar ----
def export(arm, ob, path):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    arm.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = arm
    # las texturas sin tocar se copian tal cual; las retocadas en Blender (p. ej. pez_ojos_espejo) se vuelven a
    # comprimir en JPEG: calidad alta, que la de serie (75) emborrona toda la piel.
    # Las TANGENTES van en el .glb: sin ellas Godot las calcula por su cuenta y, en las islas de UV en espejo (un
    # lado de la cara usa la textura del otro), el mapa de normales sale con manchas cuadradas
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True,
                              export_animation_mode='ACTIONS', export_animations=True,
                              export_skins=True, export_yup=True, export_image_quality=95,
                              export_tangents=True)


def run(glb_path=None, steps=("mesh", "rig", "bake", "anim", "export"), bones=None):
    global BONES
    if bones:
        BONES = bones
    scn = _ctx_scene()
    scn.render.fps = FPS
    info = {}
    meshes = bake_meshes(scn)
    arm = build_rig(scn)
    ob = weight_and_join(scn, arm, meshes)
    info['triangulos'] = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    info['grupos'] = len(ob.vertex_groups)
    if "bake" in steps:
        uv_and_bake(scn, ob)
    if "anim" in steps:
        info['animaciones'] = list(animate(arm).keys())
    if "export" in steps and glb_path:
        export(arm, ob, glb_path)
        info['glb'] = glb_path
    return info
