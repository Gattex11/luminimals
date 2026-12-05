"""Fase 1 v2: version mas fiel al dibujo original del usuario.

Proporciones medidas sobre el dibujo (vista lateral): 1 unidad = 400 px,
la criatura mira hacia -Y y Z es arriba. Cuerpo robusto con chepa en los
hombros, patas gruesas, cola en espiral hacia arriba, cabeza de dino con
hocico largo, mandibula en U muy abierta, cejas de enfado, cuernos, escamas
en relieve en el lomo, collar grueso con pinchos y placa con gema.
"""
import bpy, bmesh, math
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree
import fase1_construir as base

link, skin_chain, cone, sphere, mat_basic = base.link, base.skin_chain, base.cone, base.sphere, base.mat_basic


LIFT = 0.12   # el cuerpo va mas alto que antes: patas mas largas, como en el dibujo
HEAD_SHIFT = Vector((0, -0.04, 0.12 + LIFT))


def up(ch, dz=LIFT):
    return [((p[0], p[1], p[2] + dz), r) for p, r in ch]


# cola gruesa que sube y se enrosca hacia delante (de la base a la punta)
TAIL = up([((0, 0.92, 0.72), 0.23), ((0, 1.12, 0.80), 0.19), ((0, 1.26, 0.98), 0.155),
           ((0, 1.30, 1.20), 0.125), ((0, 1.22, 1.38), 0.095), ((0, 1.06, 1.44), 0.068),
           ((0, 0.95, 1.39), 0.044), ((0, 0.91, 1.31), 0.02)])
TAIL_CENTER = Vector((0, 1.08, 1.17 + LIFT))

L_ = LIFT
# esqueleto ajustado a esta geometria (nombre, cabeza, cola, padre)
BONES = [
    ("root",  (0, 0.10, 0.0),        (0, -0.25, 0.0),        None),
    ("hips",  (0, 0.55, 0.80 + L_),  (0, 0.15, 0.82 + L_),  "root"),
    ("spine", (0, 0.15, 0.82 + L_),  (0, -0.22, 0.81 + L_), "hips"),
    ("neck",  (0, -0.22, 0.81 + L_), (0, -0.50, 1.20 + L_), "spine"),
    ("head",  (0, -0.50, 1.26 + L_), (0, -1.10, 1.32 + L_), "neck"),
    ("jaw",   (0, -0.56, 1.02 + L_), (0, -1.04, 0.81 + L_), "head"),
    ("tail1", (0, 0.55, 0.80 + L_),  (0, 0.92, 0.72 + L_),  "hips"),
    ("tail2", (0, 0.92, 0.72 + L_),  (0, 1.26, 0.98 + L_),  "tail1"),
    ("tail3", (0, 1.26, 0.98 + L_),  (0, 1.22, 1.38 + L_),  "tail2"),
    ("tail4", (0, 1.22, 1.38 + L_),  (0, 1.06, 1.44 + L_),  "tail3"),
    ("tail5", (0, 1.06, 1.44 + L_),  (0, 0.91, 1.31 + L_),  "tail4"),
]
for _side, _sx in (("L", 1), ("R", -1)):
    BONES += [
        (f"thigh.{_side}",   (0.30 * _sx, 0.52, 0.70 + L_),  (0.41 * _sx, 0.58, 0.42),  "hips"),
        (f"shin.{_side}",    (0.41 * _sx, 0.58, 0.42),       (0.41 * _sx, 0.52, 0.17),  f"thigh.{_side}"),
        (f"foot.{_side}",    (0.41 * _sx, 0.52, 0.17),       (0.41 * _sx, 0.30, 0.04),  f"shin.{_side}"),
        (f"arm.{_side}",     (0.28 * _sx, -0.16, 0.70 + L_), (0.35 * _sx, -0.24, 0.38), "spine"),
        (f"forearm.{_side}", (0.35 * _sx, -0.24, 0.38),      (0.35 * _sx, -0.32, 0.17), f"arm.{_side}"),
        (f"hand.{_side}",    (0.35 * _sx, -0.32, 0.17),      (0.35 * _sx, -0.52, 0.04), f"forearm.{_side}"),
    ]


def M(ch):
    return base.mirror_pts(ch)


def mat_skin_v2():
    """Verde bosque con escamas de contorno oscuro, placas claras en la barriga
    y venas cian gruesas y brillantes, como en el dibujo."""
    name = "F1_Piel"
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        if n.type != 'OUTPUT_MATERIAL':
            N.remove(n)
    out = next(n for n in N if n.type == 'OUTPUT_MATERIAL')
    bsdf = N.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.85
    L.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    tc = N.new('ShaderNodeTexCoord')
    geo = N.new('ShaderNodeNewGeometry')

    def node(t, **inp):
        n = N.new(t)
        for k, v in inp.items():
            n.inputs[k].default_value = v
        return n

    def math_(op, a, b=None, v=None):
        n = N.new('ShaderNodeMath')
        n.operation = op
        L.new(a, n.inputs[0])
        if b is not None:
            L.new(b, n.inputs[1])
        elif v is not None:
            n.inputs[1].default_value = v
        return n.outputs[0]

    # mascara de barriga: superficies que miran abajo
    nsep = N.new('ShaderNodeSeparateXYZ')
    L.new(geo.outputs['Normal'], nsep.inputs['Vector'])
    bm = node('ShaderNodeMapRange', **{'From Min': -0.25, 'From Max': -0.55})
    L.new(nsep.outputs['Z'], bm.inputs['Value'])
    belly = bm.outputs['Result']                       # 1 en la barriga
    # escamas: celdas voronoi con borde oscuro
    cells = node('ShaderNodeTexVoronoi', Scale=14.0)
    cells.feature = 'DISTANCE_TO_EDGE'
    L.new(tc.outputs['Object'], cells.inputs['Vector'])
    edge = node('ShaderNodeMapRange', **{'From Min': 0.0, 'From Max': 0.06})
    L.new(cells.outputs['Distance'], edge.inputs['Value'])   # 0 en el borde, 1 dentro
    cellc = node('ShaderNodeTexVoronoi', Scale=14.0)
    L.new(tc.outputs['Object'], cellc.inputs['Vector'])
    tone = node('ShaderNodeMapRange', **{'To Min': 0.85, 'To Max': 1.12})
    L.new(cellc.outputs['Distance'], tone.inputs['Value'])
    # placas de la barriga: bandas transversales
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(tc.outputs['Object'], sep.inputs['Vector'])
    band = math_('SINE', math_('MULTIPLY', sep.outputs['Y'], v=34.0))
    bandm = node('ShaderNodeMapRange', **{'From Min': 0.75, 'From Max': 1.0, 'To Min': 1.0, 'To Max': 0.55})
    L.new(band, bandm.inputs['Value'])
    # color base: verde bosque / barriga clara
    mixc = N.new('ShaderNodeMix')
    mixc.data_type = 'RGBA'
    L.new(belly, mixc.inputs['Factor'])
    mixc.inputs['A'].default_value = (0.032, 0.15, 0.028, 1)   # verde bosque (Godot ilumina mas)
    mixc.inputs['B'].default_value = (0.26, 0.36, 0.11, 1)
    # oscurecer bordes de escamas (en el lomo) y lineas de placas (en la barriga)
    edge_dark = node('ShaderNodeMapRange', **{'To Min': 0.45, 'To Max': 1.0})
    L.new(edge.outputs['Result'], edge_dark.inputs['Value'])
    shade_back = math_('MULTIPLY', edge_dark.outputs['Result'], tone.outputs['Result'])
    shade = N.new('ShaderNodeMix')
    shade.data_type = 'FLOAT'
    L.new(belly, shade.inputs['Factor'])
    L.new(shade_back, shade.inputs['A'])
    L.new(bandm.outputs['Result'], shade.inputs['B'])
    col = N.new('ShaderNodeMix')
    col.data_type = 'RGBA'
    col.blend_type = 'MULTIPLY'
    col.inputs['Factor'].default_value = 1.0
    L.new(mixc.outputs['Result'], col.inputs['A'])
    shade_rgb = N.new('ShaderNodeCombineColor')
    for ch in ('Red', 'Green', 'Blue'):
        L.new(shade.outputs['Result'], shade_rgb.inputs[ch])
    L.new(shade_rgb.outputs['Color'], col.inputs['B'])
    # relieve de escamas
    bump = node('ShaderNodeBump', Strength=0.45)
    L.new(edge.outputs['Result'], bump.inputs['Height'])
    L.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    # venas: grietas grandes deformadas con ruido, gruesas, solo fuera de la barriga
    noise = node('ShaderNodeTexNoise', Scale=2.2)
    L.new(tc.outputs['Object'], noise.inputs['Vector'])
    warp = N.new('ShaderNodeVectorMath')
    warp.operation = 'MULTIPLY_ADD'
    L.new(noise.outputs['Color'], warp.inputs[0])
    warp.inputs[1].default_value = (0.18, 0.18, 0.18)
    L.new(tc.outputs['Object'], warp.inputs[2])
    veins = node('ShaderNodeTexVoronoi', Scale=2.6)
    veins.feature = 'DISTANCE_TO_EDGE'
    L.new(warp.outputs['Vector'], veins.inputs['Vector'])
    line = node('ShaderNodeMapRange', **{'From Min': 0.02, 'From Max': 0.006})
    L.new(veins.outputs['Distance'], line.inputs['Value'])
    mask = node('ShaderNodeTexNoise', Scale=1.2)
    L.new(tc.outputs['Object'], mask.inputs['Vector'])
    mr = node('ShaderNodeMapRange', **{'From Min': 0.50, 'From Max': 0.57})
    L.new(mask.outputs['Fac'], mr.inputs['Value'])
    notbelly = math_('SUBTRACT', math_('ADD', belly, v=0.0), v=1.0)
    notbelly = math_('ABSOLUTE', notbelly)
    vein = math_('MULTIPLY', math_('MULTIPLY', line.outputs['Result'], mr.outputs['Result']), notbelly)
    cyan = (0.0, 0.62, 1.0, 1)
    fin = N.new('ShaderNodeMix')
    fin.data_type = 'RGBA'
    L.new(vein, fin.inputs['Factor'])
    L.new(col.outputs['Result'], fin.inputs['A'])
    fin.inputs['B'].default_value = cyan
    L.new(fin.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Emission Color'].default_value = cyan
    L.new(math_('MULTIPLY', vein, v=1.8), bsdf.inputs['Emission Strength'])
    return m


def blob(col, name, chains, mat, k=1.25, step=0.035, res=0.03, ratio=None, extra=()):
    """Cuerpo organico con metaballs: bolas densas a lo largo de cadenas (pos, radio)
    que se funden entre si. extra: bolas sueltas [(pos, radio)]. Se convierte a malla."""
    mb = bpy.data.metaballs.new(name + "_mb")
    mb.resolution = res
    mb.render_resolution = res
    mb.threshold = 0.6
    mob = bpy.data.objects.new(name + "_mb", mb)
    col.objects.link(mob)

    def ball(p, r):
        e = mb.elements.new(type='BALL')
        e.co = p
        e.radius = r * k
        e.stiffness = 2.0
    for ch in chains:
        for (a, ra), (b, rb) in zip(ch, ch[1:]):
            a, b = Vector(a), Vector(b)
            n = max(1, int((b - a).length / step))
            for i in range(n):
                t = i / n
                ball(a.lerp(b, t), ra + (rb - ra) * t)
        ball(Vector(ch[-1][0]), ch[-1][1])
    for p, r in extra:
        ball(Vector(p), r)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mob.evaluated_get(dg))
    bpy.data.objects.remove(mob, do_unlink=True)
    bpy.data.metaballs.remove(mb)
    me.name = name
    ob = link(col, bpy.data.objects.new(name, me))
    for p in me.polygons:
        p.use_smooth = True
    me.materials.clear()
    me.materials.append(mat)
    if ratio:
        ob.modifiers.new("Decimate", 'DECIMATE').ratio = ratio
    return ob


def oriented(ob, normal, up_hint=Vector((0, 0, 1))):
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(normal.normalized())


def build():
    scn, col = base.fresh_scene()
    piel = mat_skin_v2()
    hueso = mat_basic("F1_Hueso", (0.86, 0.80, 0.62), 0.6)
    boca = mat_basic("F1_Boca", (0.45, 0.08, 0.10), 0.6)
    lengua = mat_basic("F1_Lengua", (0.90, 0.42, 0.45), 0.4)
    metal = mat_basic("F1_Metal", (0.40, 0.44, 0.50), 0.35, metal=0.8)
    metal_osc = mat_basic("F1_MetalOscuro", (0.22, 0.24, 0.28), 0.4, metal=0.8)
    gema = mat_basic("F1_Gema", (0.2, 0.9, 1.0), 0.1, emit=(0.15, 0.9, 1.0), strength=6.0)
    ojo_r = mat_basic("F1_OjoRojo", (0.80, 0.04, 0.03), 0.2, emit=(0.5, 0.02, 0.0), strength=0.8)
    pupila = mat_basic("F1_Pupila", (0.02, 0.02, 0.02), 0.2)
    brillo = mat_basic("F1_OjoBrillo", (1, 1, 1), 0.1, emit=(1, 1, 1), strength=1.0)
    escama = mat_basic("F1_EscamaRelieve", (0.20, 0.42, 0.08), 0.8)   # lima, como en el dibujo
    oscuro = mat_basic("F1_Nariz", (0.05, 0.12, 0.05), 0.6)

    # ---------------------------------------------------------- cuerpo ----
    spine = TAIL[::-1] + up([
             ((0, 0.70, 0.75), 0.27), ((0, 0.55, 0.80), 0.36), ((0, 0.30, 0.80), 0.40),
             ((0, 0.05, 0.83), 0.42), ((0, -0.22, 0.81), 0.40), ((0, -0.38, 0.95), 0.31),
             ((0, -0.48, 1.10), 0.28), ((0, -0.52, 1.20), 0.25)])
    # patas mas largas: el cuerpo sube LIFT y la rodilla/codo quedan marcados;
    # los pies siguen en el suelo
    leg_b = [((0, 0.55, 0.80 + LIFT), 0.36), ((0.22, 0.52, 0.74 + LIFT), 0.32),
             ((0.33, 0.54, 0.58 + LIFT * 0.8), 0.26), ((0.39, 0.58, 0.42), 0.17),
             ((0.38, 0.52, 0.17), 0.115), ((0.38, 0.34, 0.07), 0.11)]
    leg_f = [((0, -0.22, 0.81 + LIFT), 0.40), ((0.22, -0.16, 0.74 + LIFT), 0.26),
             ((0.30, -0.20, 0.54 + LIFT * 0.8), 0.20), ((0.33, -0.24, 0.38), 0.15),
             ((0.32, -0.32, 0.17), 0.115), ((0.32, -0.48, 0.07), 0.11)]
    # musculatura extra: chepa de hombros, pecho, ancas y antebrazos gruesos
    muscles = up([((0, 0.02, 0.95), 0.30), ((0, -0.20, 0.93), 0.30), ((0, -0.30, 0.66), 0.28),
                  ((0, 0.25, 0.64), 0.30)])
    for s in (1, -1):
        muscles += [((0.26 * s, 0.50, 0.66 + LIFT), 0.27), ((0.30 * s, 0.56, 0.50 + LIFT * 0.7), 0.20),
                    ((0.25 * s, -0.16, 0.66 + LIFT), 0.22), ((0.31 * s, -0.22, 0.44 + LIFT * 0.5), 0.15)]
    body = blob(col, "F1_Cuerpo", [spine, leg_b, M(leg_b), leg_f, M(leg_f)], piel, extra=muscles, ratio=0.10)
    body.scale = (1.08, 1.0, 1.0)   # un poco mas ancho: el dibujo es robusto

    # ---------------------------------------------------------- cabeza ----
    # craneo alto y hocico corto, alto y bulboso (como el dibujo, no un cocodrilo)
    skull = [((0, -0.44, 1.20), 0.29), ((0, -0.62, 1.27), 0.30), ((0, -0.80, 1.25), 0.255),
             ((0, -0.93, 1.21), 0.215), ((0, -1.03, 1.20), 0.185)]
    brows = []
    for s in (1, -1):
        brows += [((0.17 * s, -0.64, 1.44), 0.095), ((0.14 * s, -0.76, 1.40), 0.075),  # cejas grandes
                  ((0.07 * s, -1.05, 1.31), 0.065),                                       # bultos nasales
                  ((0.23 * s, -0.58, 1.15), 0.15), ((0.20 * s, -0.78, 1.10), 0.12)]       # carrillos
    head = blob(col, "F1_Cabeza", [skull], piel, extra=brows, step=0.03, res=0.025, k=1.0)
    head.scale = (1.12, 1.0, 1.0)
    head.modifiers.new("Decimate", 'DECIMATE').ratio = 0.16
    bpy.context.view_layer.update()
    head_bvh = BVHTree.FromObject(head, bpy.context.evaluated_depsgraph_get())
    hmw, hmwi = head.matrix_world, head.matrix_world.inverted()

    def on_head(outside, inside):
        """Punto de la superficie de la cabeza en la linea outside->inside (y su normal)."""
        o = hmwi @ Vector(outside)
        d = (hmwi @ Vector(inside) - o).normalized()
        hit = head_bvh.ray_cast(o, d)
        if hit[0] is None:
            return Vector(inside), Vector((0, 0, 1))
        return hmw @ hit[0], (hmw.to_3x3() @ hit[1]).normalized()
    # mandibula en U: dos ramas que se juntan en la barbilla + garganta
    # mandibula inferior grande y redonda, muy abierta
    jaw_l = [((0.21, -0.56, 0.88), 0.13), ((0.18, -0.76, 0.74), 0.12), ((0.11, -0.93, 0.69), 0.11),
             ((0, -0.99, 0.69), 0.11)]
    throat = [((0, -0.52, 0.94), 0.20), ((0, -0.70, 0.78), 0.17), ((0, -0.88, 0.71), 0.13),
              ((0, -0.99, 0.69), 0.11)]
    jaw = blob(col, "F1_Mandibula", [jaw_l, M(jaw_l), throat], piel, step=0.03, res=0.025, k=1.05, ratio=0.25)
    # interior de la boca y lengua
    sphere(col, "F1_Boca", (0, -0.76, 0.92), (0.19, 0.26, 0.15), boca)
    sphere(col, "F1_Lengua", (0, -0.80, 0.80), (0.12, 0.18, 0.05), lengua)
    # fosas nasales arriba del hocico
    for s in (1, -1):
        sphere(col, f"F1_CabezaNariz{s}", (0.07 * s, -1.11, 1.33), (0.025, 0.028, 0.018), oscuro, 8, 6)

    # ojos rojos con pupila de reptil, brillo y ceja de enfado
    for s in (1, -1):
        # el ojo se coloca sobre la superficie real de la cabeza (mirando de lado y algo al frente)
        sp, nrm = on_head((0.8 * s, -0.92, 1.36), (0.0, -0.66, 1.30))
        ec = sp - nrm * 0.02
        out = nrm
        iris = sphere(col, f"F1_Iris{s}", ec, (0.092, 0.092, 0.06), ojo_r)
        oriented(iris, out)
        sphere(col, f"F1_Pupila{s}", ec + out * 0.055, (0.014, 0.014, 0.065), pupila, 8, 6)  # rendija vertical
        sphere(col, f"F1_Brillo{s}", ec + out * 0.056 + Vector((0, -0.025, 0.042)), (0.017, 0.017, 0.017), brillo, 6, 4)
        brow = sphere(col, f"F1_CabezaCeja{s}", ec + out * 0.01 + Vector((0, -0.01, 0.07)), (0.085, 0.13, 0.04), piel)
        brow.rotation_euler = (math.radians(-22), math.radians(-14 * s), 0)
        # cuernos: suben y se curvan hacia atras
        skin_chain(col, f"F1_Cuerno{s}", [[((0.17 * s, -0.54, 1.38), 0.08), ((0.20 * s, -0.50, 1.54), 0.06),
                                          ((0.21 * s, -0.42, 1.69), 0.04), ((0.19 * s, -0.33, 1.79), 0.02),
                                          ((0.17 * s, -0.27, 1.83), 0.004)]], hueso)
        # pinchos detras del ojo / mejilla
        cone(col, f"F1_Mejilla{s}a", (0.26 * s, -0.55, 1.20), (0.36 * s, -0.40, 1.22), 0.05, hueso)
        cone(col, f"F1_Mejilla{s}b", (0.24 * s, -0.47, 1.33), (0.30 * s, -0.33, 1.42), 0.045, hueso)
        cone(col, f"F1_Mejilla{s}c", (0.27 * s, -0.66, 1.07), (0.38 * s, -0.56, 1.03), 0.035, hueso)

    # dientes: arriba 7 por lado (colmillos delante), abajo 6 por lado
    # dientes: siguen el borde de las mandibulas (arriba 7 por lado, abajo 6)
    for i in range(7):
        t = i / 6
        y = -0.64 - t * 0.40
        x = 0.20 - t * 0.13
        z = 1.03 - t * 0.02
        h = 0.08 + (0.035 if i in (4, 5) else 0)
        for s in (1, -1):
            cone(col, f"F1_DienteS{i}{s}", (x * s, y, z), (x * s, y - 0.01, z - h), 0.026, hueso, 5)
    for i in range(6):
        t = i / 5
        y = -0.62 - t * 0.34
        x = 0.21 - t * 0.12
        z = 0.92 - t * 0.12
        h = 0.07 + (0.03 if i in (3, 4) else 0)
        for s in (1, -1):
            cone(col, f"F1_DienteI{i}{s}", (x * s, y, z), (x * s, y - 0.01, z + h), 0.024, hueso, 5)

    # ------------------------------------------------- pinchos del lomo ----
    back = [(-0.18, 1.20, 0.20), (0.02, 1.22, 0.27), (0.22, 1.18, 0.22), (0.40, 1.12, 0.16),
            (0.58, 1.08, 0.13), (0.76, 0.98, 0.11)]
    back = [(y, z + LIFT, h) for y, z, h in back]
    for i, (y, z, h) in enumerate(back):
        cone(col, f"F1_PinchoLomo{i}", (0, y, z - 0.06), (0, y + h * 0.45, z + h), h * 0.42, hueso)
    # pinchos por fuera de la curva de la cola, cada vez mas pequenos
    for i, ((a, ra), (b, rb)) in enumerate(zip(TAIL, TAIL[1:])):
        if i >= len(TAIL) - 2:
            break
        p = (Vector(a) + Vector(b)) / 2
        r = (ra + rb) / 2
        out = (p - TAIL_CENTER)
        out.x = 0
        out.normalize()
        tang = (Vector(b) - Vector(a)).normalized()
        h = 0.05 + r * 0.45
        base_p = p + out * (r * 0.75)
        cone(col, f"F1_PinchoLomo{len(back) + i}", base_p, base_p + out * h - tang * h * 0.35, h * 0.4, hueso)

    # --------------------------------------------- escamas en relieve ----
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()

    def scatter(target, prefix, xs, ys, scale, min_nz=0.35, jitter=0.0):
        bvh = BVHTree.FromObject(target, dg)
        n = 0
        mw = target.matrix_world
        mwi = mw.inverted()
        for yi, y in enumerate(ys):
            for x in xs:
                xo = x + (0.04 if yi % 2 else 0.0)
                o = mwi @ Vector((xo, y, 3.0))
                d = (mwi.to_3x3() @ Vector((0, 0, -1))).normalized()
                hit = bvh.ray_cast(o, d)
                if hit[0] is None:
                    continue
                p = mw @ hit[0]
                nrm = (mw.to_3x3() @ hit[1]).normalized()
                if nrm.z < min_nz:
                    continue
                b = sphere(col, f"{prefix}{n}", p - nrm * 0.008, scale, escama, 6, 4)
                oriented(b, nrm)
                n += 1
        return n
    nb = scatter(body, "F1_Escama", [x * 0.13 for x in range(-2, 3)], [-0.18 + i * 0.12 for i in range(8)],
                 (0.055, 0.065, 0.02))
    nh = scatter(head, "F1_CabezaEscama", [-0.13, -0.045, 0.045, 0.13], [-0.98, -0.88, -0.78, -0.62, -0.52],
                 (0.035, 0.045, 0.014))

    # ------------------------------------------------------------ collar ----
    neck_c = Vector((0, -0.46, 1.04 + LIFT))
    neck_dir = Vector((0, -0.30, 0.70)).normalized()
    # radio del collar = grosor real del cuello (rayos desde el centro hacia fuera)
    q0 = Vector((0, 0, 1)).rotation_difference(neck_dir)
    bvh_body = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    bmw, bmwi = body.matrix_world, body.matrix_world.inverted()
    # rayos desde DENTRO del cuello hacia fuera: el primer impacto es la piel del cuello
    dists = []
    for i in range(16):
        a = 2 * math.pi * i / 16
        d = q0 @ Vector((math.cos(a), math.sin(a), 0))
        hit = bvh_body.ray_cast(bmwi @ neck_c, (bmwi.to_3x3() @ d).normalized(), 1.0)
        if hit[0] is not None:
            dists.append(((bmw @ hit[0]) - neck_c).length)
    dists.sort()
    neck_r = dists[len(dists) // 2] if dists else 0.3       # mediana del grosor del cuello
    major = min(neck_r + 0.01, 0.36)
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=0.075, major_segments=24,
                                     minor_segments=6, location=neck_c)
    collar = bpy.context.active_object
    for c in collar.users_collection:
        c.objects.unlink(collar)
    col.objects.link(collar)
    collar.name = "F1_Collar"
    collar.rotation_mode = 'QUATERNION'
    q = Vector((0, 0, 1)).rotation_difference(neck_dir)
    collar.rotation_quaternion = q
    collar.scale = (1.0, 1.0, 1.3)       # banda ancha como en el dibujo
    collar.data.materials.append(metal)
    for p in collar.data.polygons:
        p.use_smooth = True
    for i in range(10):
        a = 2 * math.pi * i / 10 + math.pi / 2
        if abs(math.sin(a) + 1) < 0.25:       # delante-abajo va la placa con la gema
            continue
        loc = Vector((math.cos(a) * (major + 0.04), math.sin(a) * (major + 0.04), 0))
        tip = Vector((math.cos(a) * (major + 0.19), math.sin(a) * (major + 0.19), 0))
        cone(col, f"F1_PinchoCollar{i}", neck_c + q @ loc, neck_c + q @ tip, 0.045, hueso, 6)
    plate_pos = neck_c + q @ Vector((0, -(major + 0.06), 0))
    bpy.ops.mesh.primitive_cube_add(size=1, location=plate_pos)
    plate = bpy.context.active_object
    for c in plate.users_collection:
        c.objects.unlink(plate)
    col.objects.link(plate)
    plate.name = "F1_CollarPlaca"
    plate.rotation_mode = 'QUATERNION'
    plate.rotation_quaternion = q
    plate.scale = (0.24, 0.06, 0.18)
    bv = plate.modifiers.new("Bevel", 'BEVEL')
    bv.width = 0.25
    bv.segments = 1
    plate.data.materials.append(metal_osc)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.09, location=plate_pos + q @ Vector((0, -0.05, 0)))
    g = bpy.context.active_object
    for c in g.users_collection:
        c.objects.unlink(g)
    col.objects.link(g)
    g.name = "F1_Gema"
    g.scale = (1.0, 0.6, 0.8)
    g.rotation_mode = 'QUATERNION'
    g.rotation_quaternion = q
    g.data.materials.append(gema)

    # ------------------------------------------------------------ garras ----
    # pies grandes: 3 dedos gorditos hacia delante con su garra, y un esp
    # olon detras
    feet = [(0.41, 0.31, 0.05), (-0.41, 0.31, 0.05), (0.35, -0.52, 0.05), (-0.35, -0.52, 0.05)]
    for j, (x, y, z) in enumerate(feet):
        for k in (-1, 0, 1):
            toe = Vector((x + k * 0.075, y - 0.03 + abs(k) * 0.03, z))
            sphere(col, f"F1_Garra{j}Dedo{k}", toe, (0.06, 0.085, 0.05), piel, 8, 6)
            b = toe + Vector((k * 0.01, -0.07, 0.0))
            cone(col, f"F1_Garra{j}{k}", b, b + Vector((k * 0.02, -0.12, -0.045)), 0.034, hueso, 6)
        b = Vector((x, y + 0.14, z + 0.04))
        cone(col, f"F1_Garra{j}Talon", b, b + Vector((0, 0.08, -0.04)), 0.025, hueso, 5)

    # cabeza mas alta y un poco adelantada que el cuello, como en el dibujo
    head_parts = ("F1_Cabeza", "F1_Mandibula", "F1_Boca", "F1_Lengua", "F1_Iris", "F1_Pupila",
                  "F1_Brillo", "F1_Cuerno", "F1_Mejilla", "F1_Diente")
    for ob in col.objects:
        if ob.name.startswith(head_parts):
            ob.location += HEAD_SHIFT

    # ------------------------------------------------------------- final ----
    root = link(col, bpy.data.objects.new("Fase1_Cria", None))
    for ob in col.objects:
        if ob is not root and ob.parent is None:
            ob.parent = root
    sun = link(col, bpy.data.objects.new("Sol", bpy.data.lights.new("Sol", 'SUN')))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
    scn.world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")

    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    tris = 0
    for ob in col.objects:
        if ob.type == 'MESH':
            ev = ob.evaluated_get(dg)
            m = ev.to_mesh()
            m.calc_loop_triangles()
            tris += len(m.loop_triangles)
            ev.to_mesh_clear()
    return {'objetos': len(col.objects), 'triangulos': tris, 'escamas': nb + nh}
