"""Prepara el PEZ VOLADOR (Tripo) para el pipeline: endereza el giro (yaw), lo pone mirando a -Y como el
resto de criaturas, escala x2 (como el Lightdrog), lo apoya en z=0 y le pone nombre fijo.
Uso: blender --background <copia.blend> --python pez_preparar.py -- <salida.blend> [yaw_grados]
"""
import bpy, sys, math
import numpy as np
from mathutils import Matrix

a = sys.argv[sys.argv.index('--') + 1:]
OUT = a[0]
ob = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
for o in list(bpy.data.objects):
    if o.type in ('CAMERA', 'LIGHT'):
        bpy.data.objects.remove(o, do_unlink=True)
me = ob.data
V = np.array([v.co[:] for v in me.vertices])
if len(a) > 1:
    yaw = math.radians(float(a[1]))
else:
    # eje del cuerpo: centro (en y) del nucleo del cuerpo cerca de la cola y cerca de la cabeza
    def centro(x0):
        s = V[np.abs(V[:, 0] - x0) < 0.03]
        zlo, zhi = np.percentile(s[:, 2], [30, 70])
        b = s[(s[:, 2] > zlo) & (s[:, 2] < zhi)]
        return float(np.median(b[:, 1]))
    xc, xh = -0.3, 0.35
    yaw = -math.atan2(centro(xh) - centro(xc), xh - xc)
print('[pez] giro para enderezar: %.1f grados' % math.degrees(yaw))
# enderezar (yaw) y despues -90 grados: la cabeza (+X) pasa a mirar a -Y
me.transform(Matrix.Rotation(yaw - math.pi / 2, 4, 'Z'))
s = 2.0
me.transform(Matrix.Scale(s, 4))
V = np.array([v.co[:] for v in me.vertices])
me.transform(Matrix.Translation((-(V[:, 0].min() + V[:, 0].max()) / 2, -(V[:, 1].min() + V[:, 1].max()) / 2, -V[:, 2].min())))
ob.name = me.name = "Pez"
mat = ob.active_material
mat.name = "pez_piel"
img = next(n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image)
img.name = "Pez_albedo"
img.pack()
ob['escala_prep'] = s
V = np.array([v.co[:] for v in me.vertices])
print('[pez] caja', np.round(V.min(0), 3), np.round(V.max(0), 3))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
