"""Los CUERNOS del Colt van con la cabeza: los vertices que sobresalen de la superficie por encima y
detras de la cabeza (cuernos y pinchos de la nuca) pasan a pesar 'head' (transicion suave en la base).
Antes las puntas, curvadas hacia atras, cogian el peso del cuello y se quedaban quietas.
Uso: blender --background <colt_rig_antes_anim.blend> --python colt_pesos_cuernos.py
"""
import bpy
import numpy as np
ob = bpy.data.objects['LightdrogColt']
me = ob.data
V = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
E = np.array([e.vertices[:] for e in me.edges], dtype=np.int64)
grado = np.bincount(E.ravel(), minlength=len(V)).astype(np.float32)
S = V.copy()
for _ in range(40):
    acc = np.zeros_like(S)
    np.add.at(acc, E[:, 0], S[E[:, 1]]); np.add.at(acc, E[:, 1], S[E[:, 0]])
    S = np.where(grado[:, None] > 0, acc / np.maximum(grado, 1)[:, None], S)
sal = np.linalg.norm(V - S, axis=1)
def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
w = ss(0.012, 0.035, sal) * ss(0.56, 0.62, V[:, 2]) * ss(-0.40, -0.48, V[:, 1]) * (V[:, 1] > -0.95)
head = ob.vertex_groups['head']
n = 0
for i in np.nonzero(w > 0.01)[0]:
    v = me.vertices[int(i)]
    for g in v.groups:
        if ob.vertex_groups[g.group].name != 'head':
            g.weight *= (1 - float(w[i]))
    try:
        hw = head.weight(int(i))
    except RuntimeError:
        hw = 0.0
    head.add([int(i)], hw * (1 - float(w[i])) + float(w[i]), 'REPLACE')
    n += 1
bpy.ops.wm.save_mainfile()
print('[cuernos] vertices pasados a la cabeza:', n)
