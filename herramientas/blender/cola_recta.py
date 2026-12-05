"""Endereza la cola del dino: centra cada rodaja del tramo inicial en x=0
(donde estan los huesos de la cola) para que el cuerpo quede simetrico y la
textura espejada encaje. La punta enroscada se desplaza entera sin deformarla.

Uso: blender --background <archivo.blend> --python cola_recta.py -- [y_ini] [y_fin]
"""
import bpy, sys
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
Y0 = float(args[0]) if args else 0.33      # aqui empieza la cola (detras de los muslos)
Y1 = float(args[1]) if len(args) > 1 else 1.02  # a partir de aqui empieza el enroscado
PASO = 0.05

ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.type == 'ARMATURE')
me = ob.data
assert not me.shape_keys, 'la malla tiene shape keys: habria que moverlas tambien'
co = np.array([v.co for v in me.vertices])

# centro de cada rodaja
ys = np.arange(Y0, Y1 + 1e-6, PASO)
cx = []
for y in ys:
    m = (co[:, 1] > y - PASO) & (co[:, 1] <= y + PASO)
    cx.append((co[m, 0].min() + co[m, 0].max()) / 2 if m.sum() > 3 else 0.0)
cx = np.array(cx)
cx = np.convolve(np.pad(cx, 1, mode='edge'), np.ones(3) / 3, 'valid')   # suavizado
print('[cola] centros', np.round(cx, 3).tolist())


def desplaz(y):
    # entra suave desde 0 en Y0 (sin escalon con la cadera) y se queda fijo tras Y1
    yc = np.clip(y, Y0, Y1)
    d = np.interp(yc, ys, cx)
    t = np.clip((y - Y0) / 0.1, 0, 1)
    return d * (t * t * (3 - 2 * t))


for v in me.vertices:
    if v.co.y > Y0:
        v.co.x -= float(desplaz(v.co.y))
me.update()
bpy.ops.wm.save_mainfile()
print('[cola] enderezada y guardada')
