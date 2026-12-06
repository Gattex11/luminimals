"""Centra la LINEA MEDIA del pez (cabeza, cuerpo y cola) en x = 0 antes de espejarlo.
Por rodajas a lo largo de Y se mide el centro del NUCLEO del cuerpo (sin alas: |x| pequeno y altura media)
y se ajusta una curva suave (polinomio de grado 3); cada vertice se desplaza en x lo que marca la curva.
Uso: blender --background pez_preparado.blend --python pez_centrar.py -- <salida.blend>
"""
import bpy, sys
import numpy as np

OUT = sys.argv[sys.argv.index('--') + 1]
ob = bpy.data.objects['Pez']; me = ob.data
V = np.array([v.co[:] for v in me.vertices])
ys, cs, ws = [], [], []
for y in np.arange(V[:, 1].min() + 0.05, V[:, 1].max() - 0.05, 0.05):
    s = V[np.abs(V[:, 1] - y) < 0.025]
    core = s[np.abs(s[:, 0]) < 0.2]
    if len(core) < 12:
        continue
    zlo, zhi = np.percentile(core[:, 2], [25, 75])
    b = core[(core[:, 2] > zlo) & (core[:, 2] < zhi)]
    if len(b) < 6:
        continue
    ys.append(y); cs.append((b[:, 0].min() + b[:, 0].max()) / 2); ws.append(len(b))
ys, cs = np.array(ys), np.array(cs)
coef = np.polyfit(ys, cs, 3, w=np.sqrt(ws))
curva = np.polyval(coef, V[:, 1])
for v, d in zip(me.vertices, curva):
    v.co.x -= float(d)
me.update()
print('[pez] linea media: desvio max %.3f (cabeza %.3f, cola %.3f)' % (float(np.abs(np.polyval(coef, ys)).max()),
      float(np.polyval(coef, V[:, 1].min())), float(np.polyval(coef, V[:, 1].max()))))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
