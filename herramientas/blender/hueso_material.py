"""Separa CUERNOS y PINCHOS (color hueso) en su propio material 'dino_hueso' para que el
visor pueda tenirlos (p. ej. de azul al cargarse de rayos). Dientes y garras se quedan
en el cuerpo. Va despues de repintar.py (usa el albedo ya pintado).

Uso: blender --background <archivo.blend> --python hueso_material.py
"""
import bpy
import numpy as np

ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.type == 'ARMATURE')
me = ob.data
base = me.materials[0]
alb = next(n.image for n in base.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image.name.endswith('albedo'))
W, H = alb.size
px = np.array(alb.pixels[:], dtype=np.float32).reshape(H, W, 4)

mat = bpy.data.materials.get('dino_hueso') or base.copy()
mat.name = 'dino_hueso'
for n in mat.node_tree.nodes:
    if n.type == 'TEX_IMAGE' and n.image and not n.image.name.endswith('albedo'):
        for l in list(n.outputs[0].links):
            mat.node_tree.links.remove(l)
    if n.type == 'BSDF_PRINCIPLED':
        n.inputs['Emission Color'].default_value = (0, 0, 0, 1)
        n.inputs['Emission Strength'].default_value = 0.0
if 'dino_hueso' not in [m.name for m in me.materials]:
    me.materials.append(mat)
idx = [m.name for m in me.materials].index('dino_hueso')


def hueso(q):
    return q[0] >= q[1] >= q[2] and q[0] - q[2] > 0.06 and q[1] > 0.75 * q[0] and q[0] > 0.3


_hc = dict(ob.get('hueso_cfg', {}))                       # ajustes por criatura (por defecto: dino)
GARRA_Z = float(_hc.get('GARRA_Z', 0.16))
DY, DZ, DX = (list(_hc['DIENTES']) if 'DIENTES' in _hc else [-0.82, 0.86, 0.32])
uv = me.uv_layers.active.data
n = 0
for poly in me.polygons:
    if poly.material_index != 0:
        continue
    c = poly.center
    if c.z < GARRA_Z:                                         # garras
        continue
    if c.y < DY and c.z < DZ and abs(c.x) < DX:              # dientes / boca
        continue
    cols = [px[int(uv[li].uv[1] * H) % H, int(uv[li].uv[0] * W) % W] for li in poly.loop_indices]
    u = sum(uv[li].uv[0] for li in poly.loop_indices) / poly.loop_total
    v = sum(uv[li].uv[1] for li in poly.loop_indices) / poly.loop_total
    cols.append(px[int(v * H) % H, int(u * W) % W])
    if sum(hueso(q) for q in cols) >= len(cols) - 1:
        poly.material_index = idx
        n += 1
bpy.ops.wm.save_mainfile()
print('[hueso_material] caras de cuernos/pinchos:', n)
