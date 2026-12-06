"""(SKYLANCE, pez volador) Esqueleto + pesos por zonas para el pez simetrico (sale de malla_simetrica.py).

Mismos nombres de hueso que el resto de criaturas en el cuerpo (root, hips, spine, neck, head, jaw,
tail1..tail5) para que rayos/anclas funcionen igual; y huesos propios del pez:
  ala1-3.L/R      alas (aletas pectorales gigantes): aleteo
  aleta_pel.L/R   aletas pelvicas (debajo del vientre)
  cola_inf        lobulo inferior de la aleta caudal
Los pesos NO son bone heat: las alas son laminas finas y el calor se escapa al cuerpo. Se reparten
por zonas: el cuerpo es un tubo que se pesa a lo largo de Y (mezcla suave en cada articulacion), las
alas por la distancia al eje (|x|), y la boca con la linea entre el pico de arriba y la mandibula.
Las piezas sueltas (ojos, dientes, lengua) van rigidas a cabeza o mandibula.

Uso: blender --background pez_simetrico.blend --python pez_rig.py -- <salida.blend>
"""
import bpy, bmesh, sys
import numpy as np
from mathutils import Vector

OUT = sys.argv[sys.argv.index('--') + 1]
ob = bpy.data.objects['Pez']
me = ob.data
scn = bpy.context.scene
scn.render.fps = 25

# ------------------------------------------------------------------ huesos ----
# (cabeza mirando a -Y, Z arriba; el cuerpo baja en diagonal de la cabeza a la cola)
BONES = [
    ("root",  (0, 0.10, 0.0),    (0, -0.25, 0.0),   None),
    ("hips",  (0, 0.30, 0.59),   (0, -0.05, 0.66),  "root"),
    ("spine", (0, -0.05, 0.66),  (0, -0.35, 0.74),  "hips"),
    ("neck",  (0, -0.35, 0.74),  (0, -0.48, 0.78),  "spine"),
    ("head",  (0, -0.48, 0.78),  (0, -1.02, 0.88),  "neck"),
    ("jaw",   (0, -0.52, 0.775), (0, -1.00, 0.735), "head"),
    ("tail1", (0, 0.30, 0.59),   (0, 0.43, 0.545),  "hips"),
    ("tail2", (0, 0.43, 0.545),  (0, 0.56, 0.51),   "tail1"),
    ("tail3", (0, 0.56, 0.51),   (0, 0.70, 0.52),   "tail2"),
    ("tail4", (0, 0.70, 0.52),   (0, 0.85, 0.54),   "tail3"),
    ("tail5", (0, 0.85, 0.54),   (0, 1.00, 0.56),   "tail4"),
    ("cola_inf", (0, 0.58, 0.46), (0, 0.76, 0.02),  "tail2"),
]
for side, sx in (("L", 1), ("R", -1)):
    BONES += [
        (f"ala1.{side}", (0.07 * sx, -0.08, 0.78), (0.33 * sx, 0.01, 0.90), "spine"),
        (f"ala2.{side}", (0.33 * sx, 0.01, 0.90), (0.56 * sx, 0.10, 1.04), f"ala1.{side}"),
        (f"ala3.{side}", (0.56 * sx, 0.10, 1.04), (0.78 * sx, 0.20, 1.24), f"ala2.{side}"),
        (f"aleta_pel.{side}", (0.05 * sx, 0.06, 0.56), (0.19 * sx, 0.12, 0.31), "hips"),
    ]

arm_data = bpy.data.armatures.new("Pez_rig")
arm = bpy.data.objects.new("Pez_rig", arm_data)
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
# el pez no tiene patas: sin hueso 'cog' (asi el ragdoll del duelo no intenta montarle patas)
arm['criatura'] = 'pez'

# ------------------------------------------------------------------ islas ----
bm = bmesh.new()
bm.from_mesh(me)
bm.verts.ensure_lookup_table()
seen, islands = set(), []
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
V = np.array([v.co[:] for v in me.vertices])
main = np.zeros(len(V), bool)
main[islands[0]] = True


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ------------------------------------------------- linea de la boca (z por y) ----
# por rodajas del pico: el mayor hueco en z entre el pico de arriba y la mandibula
ys_m, zs_m = [], []
for y in np.arange(-1.0, -0.5, 0.02):
    s = V[main & (np.abs(V[:, 1] - y) < 0.012) & (np.abs(V[:, 0]) < 0.09)][:, 2]
    if len(s) < 6:
        continue
    s = np.sort(s)
    i = int(np.argmax(np.diff(s)))
    if s[i + 1] - s[i] > 0.015:
        ys_m.append(y)
        zs_m.append((s[i] + s[i + 1]) / 2)
ys_m, zs_m = np.array(ys_m), np.array(zs_m)
# detras de la comisura (bajo el ojo) el "hueco" ya no es la boca sino pliegues de la mejilla: fuera
ok = ys_m <= -0.655
ys_m, zs_m = ys_m[ok], zs_m[ok]
print('[pez] linea de la boca:', ' '.join('%.2f:%.3f' % p for p in zip(ys_m, zs_m)))
y_comisura = float(ys_m.max())


def z_boca(y):
    return np.interp(y, ys_m, zs_m)


# --------------------------------------------------------------- pesos ----
NB = [b[0] for b in BONES]
W = np.zeros((len(V), len(NB)))
col = {n: i for i, n in enumerate(NB)}
x, y, z = V[:, 0], V[:, 1], V[:, 2]
s = np.abs(x)

# 1) cuerpo: tubo pesado a lo largo de Y con mezcla suave en las articulaciones
CADENA = ["head", "neck", "spine", "hips", "tail1", "tail2", "tail3", "tail4", "tail5"]
JUNTAS = [-0.48, -0.35, -0.05, 0.30, 0.43, 0.56, 0.70, 0.85]
ANCHO = [0.05, 0.05, 0.08, 0.08, 0.05, 0.05, 0.05, 0.05]
cuerpo = np.zeros((len(V), len(CADENA)))
prev = np.ones(len(V))
for k, (j, a) in enumerate(zip(JUNTAS, ANCHO)):
    t = smooth(j - a, j + a, y)                  # 0 antes de la junta, 1 despues
    cuerpo[:, k] = prev * (1 - t)
    prev = prev * t
cuerpo[:, -1] = prev
cuerpo /= cuerpo.sum(1, keepdims=True)

# 2) mandibula: por debajo de la linea de la boca. Detras de la comisura solo la garganta (lo bajo),
#    que se desvanece hacia el cuello; la mejilla y el ojo se quedan en la cabeza
zb = z_boca(np.clip(y, ys_m.min(), ys_m.max()))
z_com = float(zs_m[np.argmax(ys_m)])
f_jaw = smooth(zb + 0.012, zb - 0.012, z) * smooth(y_comisura + 0.04, y_comisura, y)
gar = smooth(z_com - 0.01, z_com - 0.08, z) * smooth(-0.46, y_comisura + 0.02, y) * (y >= y_comisura)
f_jaw = np.maximum(f_jaw, gar)
# 3) alas: lejos del eje y por encima del centro del cuerpo, en la zona de los hombros
zc = np.interp(y, [-0.5, -0.05, 0.30, 0.6], [0.78, 0.66, 0.59, 0.5])
f_ala = smooth(0.085, 0.17, s) * smooth(zc - 0.06, zc + 0.02, z) * smooth(-0.45, -0.35, y) * smooth(0.42, 0.32, y)
ala = np.stack([1 - smooth(0.30, 0.36, s), smooth(0.30, 0.36, s) * (1 - smooth(0.53, 0.59, s)), smooth(0.53, 0.59, s)], 1)
# 4) aletas pelvicas: por debajo del vientre, a los lados, en el centro del cuerpo
f_pel = smooth(0.035, 0.07, s) * smooth(0.555, 0.50, z) * smooth(-0.06, 0.0, y) * smooth(0.26, 0.2, y) * (1 - f_ala)
# 5) lobulo inferior de la cola
f_cinf = smooth(0.475, 0.42, z) * smooth(0.50, 0.56, y)

resto = np.clip(1 - f_jaw - f_ala - f_pel - f_cinf, 0, 1)
for k, n in enumerate(CADENA):
    W[:, col[n]] += cuerpo[:, k] * resto
W[:, col["jaw"]] += f_jaw
izq = x >= 0
for k in range(3):
    W[:, col[f"ala{k + 1}.L"]] += f_ala * ala[:, k] * izq
    W[:, col[f"ala{k + 1}.R"]] += f_ala * ala[:, k] * ~izq
W[:, col["aleta_pel.L"]] += f_pel * izq
W[:, col["aleta_pel.R"]] += f_pel * ~izq
W[:, col["cola_inf"]] += f_cinf

# 6) piezas sueltas rigidas: ojos -> cabeza, lengua/dientes de abajo -> mandibula
rig_n = {"head": 0, "jaw": 0}
for isl in islands[1:]:
    c = V[isl].mean(0)
    if len(isl) == 114 or c[1] > y_comisura + 0.02:
        b = "head"
    else:
        b = "jaw" if c[2] < z_boca(c[1]) else "head"
    W[isl] = 0.0
    W[isl, col[b]] = 1.0
    rig_n[b] += 1
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
print('[pez] piezas rigidas', rig_n)

# --------------------------------------------------- volcar a vertex groups ----
for g in list(ob.vertex_groups):
    ob.vertex_groups.remove(g)
grupos = {n: ob.vertex_groups.new(name=n) for n in NB if n != "root"}
for n, g in grupos.items():
    w = W[:, col[n]]
    for i in np.nonzero(w > 0.005)[0]:
        g.add([int(i)], float(w[i]), 'REPLACE')
ob.parent = arm
mod = ob.modifiers.new("Armature", 'ARMATURE')
mod.object = arm
print('[pez] huesos %d, sin peso %d' % (len(NB), int((W.sum(1) < 0.5).sum())))
for n in NB:
    print('   %-12s %5d verts' % (n, int((W[:, col[n]] > 0.5).sum())))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
