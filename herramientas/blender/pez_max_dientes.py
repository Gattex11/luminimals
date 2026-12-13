"""(SKYLANCE MAX) DIENTES LIMPIOS: las dos filas de dientes del pico (24 por lado) venian grises y pardos, con la
base oscura, y de cerca parecian sucios. Cada diente es una pieza suelta de la malla (15-45 vertices) por delante
de los ojos; solo su textura pasa al mismo marfil limpio que los del Isopod Max (dientes_comun.py).

Uso: blender --background max_pez_anim.blend --python pez_max_dientes.py -- <salida.blend> [fuerza 0..1]
(la textura de color queda empaquetada dentro de <salida.blend>; despues, pez_anim.py ... max exporta el .glb)
"""
import bpy, bmesh, sys, os
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dientes_comun import piezas, limpiar

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SALIDA = args[0] if args else None
FUERZA = float(args[1]) if len(args) > 1 else 0.9
DIENTE = (15, 45)          # vertices de cada diente suelto
Y_MAX = -0.7               # m: el centro del diente, por delante de esto (el pico; los ojos estan en y ~ -0.55)

ob = bpy.data.objects['Pez']; me = ob.data
img = bpy.data.images['Pez_albedo']        # el color base (empaquetado)

bm = bmesh.new(); bm.from_mesh(me)
uvl = bm.loops.layers.uv.active
caras = []
n_d = 0
for comp in piezas(bm):
    if DIENTE[0] <= len(comp) <= DIENTE[1] and (sum((x.co for x in comp), Vector()) / len(comp)).y < Y_MAX:
        caras += list({f for x in comp for f in x.link_faces})
        n_d += 1
n = limpiar(img, caras, uvl, FUERZA)
print('[dientes] %d dientes (%d caras), %d texeles limpiados' % (n_d, len(caras), n))
if SALIDA:
    bpy.ops.wm.save_as_mainfile(filepath=SALIDA)
else:
    bpy.ops.wm.save_mainfile()
