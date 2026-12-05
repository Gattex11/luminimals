"""Da al OJO su propia UV y su propia textura (512 px): las caras de la cuenca se
proyectan de frente en el plano del ojo. Asi el ojo pintado sale nitido aunque la UV
original de Tripo este estirada ahi. Los dos ojos comparten textura (malla simetrica).

Uso (despues de ojos_planos.py, antes de repintar.py):
  blender --background <archivo.blend> --python ojos_material.py
"""
import bpy, math
from mathutils import Vector

SEL_N = 0.15
SEL_RX, SEL_RY = 0.118, 0.078   # elipse del ojo + margen del borde claro
R_SEL = 0.095     # caras cuyo centro esta a menos de esto del centro del ojo
R_UV = 0.15       # medio ancho del cuadro de UV (unidades del objeto)
RES = 512

ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.type == 'ARMATURE')
me = ob.data
assert 'ojos_planos' in ob.keys(), 'ejecuta antes ojos_planos.py'
ojos = []
for e in ob['ojos_planos']:
    c = Vector(e[0:3]); ax = Vector(e[3:6])
    up = (Vector((0, 0, 1)) - ax * ax.z).normalized()
    lado = up.cross(ax)
    f = 1.0 if Vector((0, -1, 0)).dot(lado) > 0 else -1.0
    ojos.append((c, ax, up, lado, f))

base = ob.active_material
mat = bpy.data.materials.get('dino_ojo') or base.copy()
mat.name = 'dino_ojo'
img = bpy.data.images.get('dino_ojo') or bpy.data.images.new('dino_ojo', RES, RES, alpha=False)
for n in mat.node_tree.nodes:
    if n.type == 'TEX_IMAGE' and n.image and n.image.name.endswith('albedo'):
        n.image = img
    elif n.type == 'TEX_IMAGE':
        for l in list(n.outputs[0].links):           # sin venas en el ojo
            mat.node_tree.links.remove(l)
for n in mat.node_tree.nodes:                           # sin emision (si no, glTF la exporta blanca)
    if n.type == 'BSDF_PRINCIPLED':
        n.inputs['Emission Color'].default_value = (0, 0, 0, 1)
        n.inputs['Emission Strength'].default_value = 0.0
if mat.name not in [m.name for m in me.materials]:
    me.materials.append(mat)
idx = [m.name for m in me.materials].index(mat.name)

# misma GOTA que repintar.py (mantener los valores iguales)
GOTA_RXB, GOTA_RXF, GOTA_RY, GOTA_SUBE = 0.098, 0.100, 0.064, 0.012
OJO_ADEL, OJO_BAJA = 0.008, 0.002
MARGEN = 0.010      # borde claro (0.006) + un poco


def gota(s_, t_):
    tc = GOTA_SUBE * max(s_, 0.0) / GOTA_RXF
    if s_ <= 0:
        q = s_ / GOTA_RXB
        h = GOTA_RY * math.sqrt(max(0.0, 1 - q * q)) if q > -1 else -1.0
    else:
        q = s_ / GOTA_RXF
        h = GOTA_RY * (1 - q * q) if q < 1 else -1.0
    return (abs(t_ - tc) - h) * 0.85 if h >= 0 else 0.02 + abs(t_)


uvl = me.uv_layers.active.data
n_sel = 0
for poly in me.polygons:
    cen = poly.center
    for c, ax, up, lado, f in ojos:
        dd = cen - c
        su, tu = dd.dot(lado) * f, dd.dot(up)
        # toda cara que toque el ojo (elipse con margen para el borde claro) y mire hacia fuera
        dentro = max(math.hypot(v_.co.x - 0, 0) * 0 for v_ in []) if False else None
        # solo caras que el ojo (o su borde claro) toca de verdad: muestreo la cara
        ok = False
        P_ = [me.vertices[i].co for i in poly.vertices]
        pts = list(P_) + [cen] + [(P_[k] + P_[(k + 1) % len(P_)]) / 2 for k in range(len(P_))]
        pts += [(cen + q) / 2 for q in P_]
        for q in pts:
            dv = q - c
            if abs(dv.dot(ax)) > 0.11:
                continue
            su_, tu_ = dv.dot(lado) * f - OJO_ADEL, dv.dot(up) - OJO_BAJA
            # arriba el ojo puede subir hasta la ceja: zona ampliada (las caras de la ceja que
            # miran hacia abajo no entran por SEL_N)
            arriba = tu_ > 0 and su_ < GOTA_RXF * 0.55 and math.hypot(su_ / 0.125, tu_ / 0.105) < 1.0                 and poly.normal.dot(ax) > 0.55
            if gota(su_, tu_) < MARGEN or arriba:
                ok = True
                break
        if ok and poly.normal.dot(ax) > SEL_N:   # solo caras de frente: sin solapes en la proyeccion
            poly.material_index = idx
            for li in poly.loop_indices:
                d = me.vertices[me.loops[li].vertex_index].co - c
                uvl[li].uv = (0.5 + d.dot(lado) * f / (2 * R_UV), 0.5 + d.dot(up) / (2 * R_UV))
            n_sel += 1
            break
img.pack()
bpy.ops.wm.save_mainfile()
print('[ojos_material] caras del ojo:', n_sel, 'material', idx)
