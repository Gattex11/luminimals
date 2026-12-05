"""Construye la Fase 1 (cria) de nuestra criatura electrica original en Blender.

Low-poly hecho por codigo: el cuerpo, cola, patas, cuello y mandibulas se generan
con el modificador Skin a partir de cadenas de vertices con radio; luego se le
anaden cuernos, pinchos, collar con gema, ojos, dientes y garras.
Crea (o rehace) la escena "Criatura Fase 1" sin tocar las demas escenas.
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix

SCENE = "Criatura Fase 1"
COL = "Fase1"


# ----------------------------------------------------------------- escena ---
def fresh_scene():
    old = bpy.data.scenes.get(SCENE)
    if old:
        for ob in list(old.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(old)
    scn = bpy.data.scenes.new(SCENE)
    bpy.context.window.scene = scn
    col = bpy.data.collections.new(COL)
    scn.collection.children.link(col)
    return scn, col


# -------------------------------------------------------------- materiales ---
def mat_basic(name, color, rough=0.8, emit=None, strength=0.0, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = strength
    return m


def mat_skin():
    """Verde con barriga clara, escamas en relieve y venas cian luminosas."""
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
    bsdf.inputs['Roughness'].default_value = 0.75
    L.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    tc = N.new('ShaderNodeTexCoord')
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(tc.outputs['Object'], sep.inputs['Vector'])
    # barriga clara: superficies que miran hacia abajo (no por altura, asi las patas siguen verdes)
    geo = N.new('ShaderNodeNewGeometry')
    nsep = N.new('ShaderNodeSeparateXYZ')
    L.new(geo.outputs['Normal'], nsep.inputs['Vector'])
    belly = N.new('ShaderNodeMapRange')
    belly.inputs['From Min'].default_value = -0.55
    belly.inputs['From Max'].default_value = -0.15
    L.new(nsep.outputs['Z'], belly.inputs['Value'])
    ramp = N.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.50, 0.62, 0.20, 1)   # barriga
    ramp.color_ramp.elements[1].color = (0.06, 0.36, 0.05, 1)   # lomo
    L.new(belly.outputs['Result'], ramp.inputs['Fac'])
    # escamas: voronoi para variar el tono y dar relieve
    vor = N.new('ShaderNodeTexVoronoi')
    vor.inputs['Scale'].default_value = 18.0
    L.new(tc.outputs['Object'], vor.inputs['Vector'])
    mix = N.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = 0.25
    L.new(ramp.outputs['Color'], mix.inputs['A'])
    L.new(vor.outputs['Color'], mix.inputs['B'])
    edge = N.new('ShaderNodeTexVoronoi')
    edge.feature = 'DISTANCE_TO_EDGE'
    edge.inputs['Scale'].default_value = 18.0
    L.new(tc.outputs['Object'], edge.inputs['Vector'])
    bump = N.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.35
    L.new(edge.outputs['Distance'], bump.inputs['Height'])
    L.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    # venas: bordes de un voronoi grande, recortados con ruido
    veins = N.new('ShaderNodeTexVoronoi')
    veins.feature = 'DISTANCE_TO_EDGE'
    veins.inputs['Scale'].default_value = 3.2
    noise = N.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 2.0
    L.new(tc.outputs['Object'], noise.inputs['Vector'])
    warp = N.new('ShaderNodeVectorMath')
    warp.operation = 'ADD'
    L.new(tc.outputs['Object'], warp.inputs[0])
    wsc = N.new('ShaderNodeVectorMath')
    wsc.operation = 'SCALE'
    wsc.inputs['Scale'].default_value = 0.15
    L.new(noise.outputs['Color'], wsc.inputs[0])
    L.new(wsc.outputs['Vector'], warp.inputs[1])
    L.new(warp.outputs['Vector'], veins.inputs['Vector'])
    line = N.new('ShaderNodeMapRange')
    line.inputs['From Min'].default_value = 0.018
    line.inputs['From Max'].default_value = 0.004
    L.new(veins.outputs['Distance'], line.inputs['Value'])
    mask = N.new('ShaderNodeTexNoise')
    mask.inputs['Scale'].default_value = 1.4
    L.new(tc.outputs['Object'], mask.inputs['Vector'])
    mr = N.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.52
    mr.inputs['From Max'].default_value = 0.58
    L.new(mask.outputs['Fac'], mr.inputs['Value'])
    vmul = N.new('ShaderNodeMath')
    vmul.operation = 'MULTIPLY'
    L.new(line.outputs['Result'], vmul.inputs[0])
    L.new(mr.outputs['Result'], vmul.inputs[1])
    # solo venas en el lomo/costados, no en la barriga
    top = N.new('ShaderNodeMath')
    top.operation = 'MULTIPLY'
    L.new(vmul.outputs['Value'], top.inputs[0])
    L.new(belly.outputs['Result'], top.inputs[1])
    cyan = (0.05, 0.75, 1.0, 1)
    fin = N.new('ShaderNodeMix')
    fin.data_type = 'RGBA'
    L.new(top.outputs['Value'], fin.inputs['Factor'])
    L.new(mix.outputs['Result'], fin.inputs['A'])
    fin.inputs['B'].default_value = cyan
    L.new(fin.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Emission Color'].default_value = cyan
    es = N.new('ShaderNodeMath')
    es.operation = 'MULTIPLY'
    es.inputs[1].default_value = 1.6
    L.new(top.outputs['Value'], es.inputs[0])
    L.new(es.outputs['Value'], bsdf.inputs['Emission Strength'])
    return m


# -------------------------------------------------------------- utilidades ---
def link(col, ob):
    col.objects.link(ob)
    return ob


def skin_chain(col, name, chains, mat, subsurf=1):
    """chains: lista de cadenas [(pos, radio), ...]; los puntos repetidos se fusionan."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    verts = {}
    radii = {}

    def v_of(p, r):
        key = tuple(round(c, 4) for c in p)
        if key not in verts:
            verts[key] = bm.verts.new(p)
            radii[key] = r
        return verts[key]
    for ch in chains:
        prev = None
        for p, r in ch:
            v = v_of(p, r)
            if prev is not None and prev is not v:
                if not bm.edges.get((prev, v)):
                    bm.edges.new((prev, v))
            prev = v
    bm.to_mesh(me)
    bm.free()
    ob = link(col, bpy.data.objects.new(name, me))
    sk = ob.modifiers.new('Skin', 'SKIN')
    sk.use_smooth_shade = True
    sk.branch_smoothing = 0.6
    layer = me.skin_vertices[''].data
    keys = list(verts.keys())
    for i, v in enumerate(me.vertices):
        key = tuple(round(c, 4) for c in v.co)
        r = radii.get(key, 0.05)
        if isinstance(r, (int, float)):
            r = (r, r)
        layer[i].radius = r
    layer[0].use_root = True
    if subsurf:
        ss = ob.modifiers.new('Subsurf', 'SUBSURF')
        ss.levels = subsurf
        ss.render_levels = subsurf
    ob.data.materials.append(mat)
    return ob


def cone(col, name, base, tip, r, mat, verts=6):
    base, tip = Vector(base), Vector(tip)
    d = tip - base
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=0.0, depth=d.length)
    bm.to_mesh(me)
    bm.free()
    ob = link(col, bpy.data.objects.new(name, me))
    ob.location = (base + tip) / 2
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    ob.data.materials.append(mat)
    return ob


def sphere(col, name, loc, scale, mat, seg=12, rings=8):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    bm.to_mesh(me)
    bm.free()
    ob = link(col, bpy.data.objects.new(name, me))
    ob.location = loc
    ob.scale = scale
    for p in me.polygons:
        p.use_smooth = True
    ob.data.materials.append(mat)
    return ob


def mirror_pts(ch):
    return [((-p[0], p[1], p[2]), r) for p, r in ch]


# ------------------------------------------------------------------ build ---
def build():
    scn, col = fresh_scene()
    piel = mat_skin()
    hueso = mat_basic("F1_Hueso", (0.86, 0.80, 0.62), 0.6)
    boca = mat_basic("F1_Boca", (0.75, 0.25, 0.28), 0.5)
    lengua = mat_basic("F1_Lengua", (0.92, 0.45, 0.48), 0.4)
    metal = mat_basic("F1_Metal", (0.42, 0.46, 0.52), 0.35, metal=0.8)
    gema = mat_basic("F1_Gema", (0.2, 0.9, 1.0), 0.1, emit=(0.15, 0.9, 1.0), strength=6.0)
    ojo_b = mat_basic("F1_OjoBlanco", (0.95, 0.95, 0.92), 0.2)
    ojo_r = mat_basic("F1_OjoRojo", (0.85, 0.05, 0.03), 0.25, emit=(0.6, 0.02, 0.0), strength=0.6)
    pupila = mat_basic("F1_Pupila", (0.02, 0.02, 0.02), 0.2)

    # --- cuerpo + cola + cuello (cria rechoncha, cabeza grande)
    spine = [((0, 1.10, 1.10), 0.035), ((0, 1.24, 0.98), 0.065), ((0, 1.22, 0.74), 0.10),
             ((0, 1.02, 0.54), 0.15), ((0, 0.74, 0.48), 0.22), ((0, 0.42, 0.55), 0.37),
             ((0, 0.08, 0.58), 0.46), ((0, -0.24, 0.64), 0.43), ((0, -0.44, 0.82), 0.31),
             ((0, -0.52, 0.96), 0.28)]
    leg_b = [((0, 0.42, 0.55), 0.37), ((0.29, 0.40, 0.46), 0.25), ((0.35, 0.36, 0.27), 0.18),
             ((0.35, 0.42, 0.12), 0.11), ((0.35, 0.30, 0.06), 0.12)]
    leg_f = [((0, -0.24, 0.64), 0.43), ((0.28, -0.26, 0.50), 0.21), ((0.33, -0.32, 0.30), 0.15),
             ((0.33, -0.36, 0.11), 0.10), ((0.33, -0.48, 0.06), 0.11)]
    body = skin_chain(col, "F1_Cuerpo", [spine, leg_b, mirror_pts(leg_b), leg_f, mirror_pts(leg_f)], piel)

    # --- cabeza: craneo + hocico superior, mandibula inferior abierta
    upper = [((0, -0.56, 1.10), 0.31), ((0, -0.80, 1.10), 0.25), ((0, -1.02, 1.06), 0.17),
             ((0, -1.12, 1.04), 0.12)]
    lower = [((0, -0.62, 0.92), 0.20), ((0, -0.86, 0.80), 0.14), ((0, -1.04, 0.74), 0.10)]
    head = skin_chain(col, "F1_Cabeza", [upper], piel)
    jaw = skin_chain(col, "F1_Mandibula", [lower], piel)
    mouth = sphere(col, "F1_Boca", (0, -0.86, 0.94), (0.16, 0.22, 0.08), boca)
    tongue = sphere(col, "F1_Lengua", (0, -0.90, 0.86), (0.10, 0.16, 0.04), lengua)

    # --- ojos grandes, rojos, con brillo
    for s in (1, -1):
        sphere(col, f"F1_Ojo{s}", (0.17 * s, -0.84, 1.21), (0.085, 0.075, 0.095), ojo_b)
        sphere(col, f"F1_Iris{s}", (0.20 * s, -0.885, 1.215), (0.062, 0.045, 0.075), ojo_r)
        sphere(col, f"F1_Pupila{s}", (0.215 * s, -0.915, 1.22), (0.02, 0.02, 0.05), pupila)
        sphere(col, f"F1_Brillo{s}", (0.205 * s, -0.925, 1.255), (0.014, 0.012, 0.014), ojo_b, 6, 4)
        # cuernos curvados hacia atras
        skin_chain(col, f"F1_Cuerno{s}", [[((0.14 * s, -0.62, 1.24), 0.07),
                                          ((0.18 * s, -0.56, 1.42), 0.05),
                                          ((0.18 * s, -0.44, 1.56), 0.028),
                                          ((0.15 * s, -0.32, 1.62), 0.006)]], hueso)
        # pinchos de la mejilla
        cone(col, f"F1_Mejilla{s}", (0.28 * s, -0.60, 1.02), (0.42 * s, -0.52, 1.04), 0.045, hueso)

    # --- dientes arriba y abajo
    for i, y in enumerate((-0.74, -0.84, -0.94, -1.02, -1.08)):
        for s in (1, -1):
            x = (0.13 - i * 0.017) * s
            cone(col, f"F1_DienteS{i}{s}", (x, y, 1.00 - i * 0.008), (x, y - 0.01, 0.92 - i * 0.008), 0.022, hueso, 4)
            if i < 4:
                cone(col, f"F1_DienteI{i}{s}", (x * 0.85, y - 0.02, 0.83 - i * 0.02), (x * 0.85, y - 0.03, 0.90 - i * 0.02), 0.018, hueso, 4)

    # --- pinchos del lomo y la cola (decrecen hacia la cola)
    back = [(-0.30, 1.04, 0.11), (-0.10, 1.03, 0.14), (0.10, 1.02, 0.16), (0.32, 0.92, 0.13),
            (0.52, 0.84, 0.11), (0.72, 0.70, 0.085), (0.92, 0.64, 0.07), (1.12, 0.68, 0.06),
            (1.24, 0.86, 0.05), (1.26, 1.04, 0.04)]
    for i, (y, z, h) in enumerate(back):
        cone(col, f"F1_PinchoLomo{i}", (0, y, z - 0.04), (0, y + h * 0.4, z + h), h * 0.45, hueso)
    # escamas-pincho pequenas en los costados
    for i, (y, z) in enumerate([(-0.06, 0.92), (0.24, 0.88), (0.50, 0.80)]):
        for s in (1, -1):
            cone(col, f"F1_PinchoLado{i}{s}", (0.34 * s, y, z), (0.41 * s, y + 0.04, z + 0.09), 0.04, hueso, 5)

    # --- collar metalico con pinchos y gema
    neck_c = Vector((0, -0.47, 0.82))
    neck_dir = Vector((0, -0.35, 0.55)).normalized()
    bpy.ops.mesh.primitive_torus_add(major_radius=0.30, minor_radius=0.055, major_segments=20,
                                     minor_segments=6, location=neck_c)
    collar = bpy.context.active_object
    for c in collar.users_collection:
        c.objects.unlink(collar)
    col.objects.link(collar)
    collar.name = "F1_Collar"
    collar.rotation_mode = 'QUATERNION'
    collar.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(neck_dir)
    collar.scale = (1.0, 0.85, 1.0)
    collar.data.materials.append(metal)
    q = collar.rotation_quaternion
    for i in range(7):
        a = math.pi * (0.25 + i * 0.25)
        loc = Vector((math.cos(a) * 0.32, math.sin(a) * 0.30 * 0.85, 0))
        tip = Vector((math.cos(a) * 0.46, math.sin(a) * 0.44 * 0.85, 0))
        if abs(math.cos(a)) > 0.95 and math.sin(a) < 0:
            continue
        cone(col, f"F1_PinchoCollar{i}", neck_c + q @ loc, neck_c + q @ tip, 0.04, hueso, 5)
    # la gema va en el punto mas adelantado del collar, ligeramente por fuera
    bpy.context.view_layer.update()
    mw = collar.matrix_world
    front = min((mw @ v.co for v in collar.data.vertices), key=lambda p: p.y - 0.3 * p.z)
    gem_pos = front + Vector((0, -0.035, 0.0))
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.065, location=gem_pos)
    g = bpy.context.active_object
    for c in g.users_collection:
        c.objects.unlink(g)
    col.objects.link(g)
    g.name = "F1_Gema"
    g.data.materials.append(gema)

    # --- garras: 3 por pata
    feet = [(0.35, 0.24, 0.03), (-0.35, 0.24, 0.03), (0.33, -0.55, 0.03), (-0.33, -0.55, 0.03)]
    for j, (x, y, z) in enumerate(feet):
        for k in (-1, 0, 1):
            b = (x + k * 0.05, y, z + 0.02)
            cone(col, f"F1_Garra{j}{k}", b, (b[0] + k * 0.02, y - 0.10, 0.0), 0.022, hueso, 5)

    # --- cabeza grande de cria: escalamos todas sus piezas desde la base del cuello
    head_parts = ("Cabeza", "Mandibula", "Boca", "Lengua", "Ojo", "Iris", "Pupila", "Brillo",
                  "Cuerno", "Mejilla", "Diente")
    pivot = Vector((0, -0.50, 0.96))
    shift = Vector((0, 0.02, 0.02))
    k = 1.32
    for ob in list(col.objects):
        if any(ob.name.startswith("F1_" + p) for p in head_parts):
            ob.location = pivot + (ob.location - pivot) * k + shift
            ob.scale = ob.scale * k

    # --- agrupar en un empty
    root = link(col, bpy.data.objects.new("Fase1_Cria", None))
    for ob in col.objects:
        if ob is not root and ob.parent is None:
            ob.parent = root

    # --- luz y mundo para verlo bonito
    sun = link(col, bpy.data.objects.new("Sol", bpy.data.lights.new("Sol", 'SUN')))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
    scn.world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")

    # recuento de triangulos tras modificadores
    dg = bpy.context.evaluated_depsgraph_get()
    tris = 0
    for ob in col.objects:
        if ob.type == 'MESH':
            ev = ob.evaluated_get(dg)
            m = ev.to_mesh()
            m.calc_loop_triangles()
            tris += len(m.loop_triangles)
            ev.to_mesh_clear()
    return {'objetos': len(col.objects), 'triangulos': tris}


if __name__ == "__main__":
    print(build())
