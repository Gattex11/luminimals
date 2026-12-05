"""Deja el material del dragon como el del dino para el resto del pipeline:
  - textura de color llamada '<nombre>_albedo'
  - textura de EMISION '<nombre>_emision' con las venas cian (sacadas del albedo), conectada
    a la emision del material: asi las venas brillan de verdad y el visor puede cargarlas.
Uso: blender --background <archivo.blend> --python dragon_material.py
"""
import bpy
import numpy as np

arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm)
mat = ob.active_material
nt = mat.node_tree
tex = next(n for n in nt.nodes if n.type == 'TEX_IMAGE' and not n.image.name.endswith('_emision'))
img = tex.image
nombre = ob.name
if not img.name.endswith('_albedo'):
    img.name = nombre + '_albedo'
W, H = img.size
px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)
r, g, b = px[..., 0], px[..., 1], px[..., 2]
# venas: SOLO el nucleo cian brillante (el halo verdoso de alrededor no: si no, manchas)
def _ss(a, b, t):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)
m = ((b > r * 1.45) & (g > r * 1.3)).astype(np.float32) * _ss(0.62, 0.78, b)
m = (np.roll(m, 1, 0) + 2 * m + np.roll(m, -1, 0)) / 4
m = (np.roll(m, 1, 1) + 2 * m + np.roll(m, -1, 1)) / 4
col = px[..., :3][m > 0.8].mean(0) if (m > 0.8).any() else np.array([0.3, 0.9, 1.0])
emi = bpy.data.images.get(nombre + '_emision') or bpy.data.images.new(nombre + '_emision', W, H, alpha=False)
ep = np.ones((H, W, 4), np.float32)
ep[..., :3] = m[..., None] * col
emi.pixels = ep.ravel()
emi.pack()
img.pack()
bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
te = next((n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image == emi), None) or nt.nodes.new('ShaderNodeTexImage')
te.image = emi
te.location = (tex.location.x, tex.location.y - 320)
nt.links.new(te.outputs[0], bsdf.inputs['Emission Color'])
bsdf.inputs['Emission Strength'].default_value = 1.0
bpy.ops.wm.save_mainfile()
print('[material] venas: %.1f%% de la textura, color' % (100 * (m > 0.5).mean()), np.round(col, 2))
