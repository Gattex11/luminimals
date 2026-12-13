"""(ISOPOD MAX) DIENTES LIMPIOS: los dientes del anillo de la boca venian color hueso con manchas pardas (sobre todo
en la base), y de cerca parecian sucios. Cada diente es una pieza suelta de la malla dentro de la boca; solo su
textura pasa a un marfil limpio. Se conserva un sombreado suave (la luminancia original muy difuminada, asi que
la base queda algo mas oscura que la punta), pero desaparecen las manchas. El resto de la textura no se toca.
Antes quita los dos minidientes de arriba del anillo (ver MINIDIENTES).

Uso: blender --background isopod_max_trabajo.blend --python iso_max_dientes.py -- <salida.blend> [fuerza 0..1]
(la textura de color queda empaquetada dentro de <salida.blend>; despues, iso_max_anim.py exporta el .glb)
"""
import bpy, bmesh, sys, os
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dientes_comun import piezas, limpiar

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SALIDA = args[0] if args else None
FUERZA = float(args[1]) if len(args) > 1 else 0.9
RADIO_BOCA = 0.13          # m: piezas sueltas a menos de esto del hueso 'boca'
PIEZA_MAX = 1000           # vertices: lo que sea mas grande es el cuerpo, no un diente
DIFUMINA = 7               # px: radio del difuminado del sombreado (borra las manchas, deja el degradado)
SOMBRA = (0.72, 1.04)      # el sombreado relativo queda entre estos limites
MINI_MAX = 12              # vertices: un "minidiente" suelto (los dientes de verdad tienen 25-30)

ob = bpy.data.objects['IsoMax']; me = ob.data
boca = bpy.data.objects['IsoMax_rig'].data.bones['boca'].head_local
img = next(n.image for n in ob.active_material.node_tree.nodes
           if n.type == 'TEX_IMAGE' and n.image and n.image.name.endswith('_0'))   # el color base de Tripo

bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()

# MINIDIENTES: arriba en el centro del anillo hay dos dientecitos de 1.5 cm que no pegan con los demas. El de la
# izquierda es una pieza suelta (se borra); el de la derecha es su espejo pero soldado a la encia por un par de
# vertices: se funde en un punto en esa union (borrarlo abriria un agujerito en la encia).
n_mini = 0
for comp in piezas(bm):
    cen = sum((x.co for x in comp), Vector()) / len(comp)
    d = cen - boca
    if len(comp) <= MINI_MAX and abs(d.x) < 0.01 and d.z > 0.035:
        pin = set()
        for x in comp:                                 # su gemelo soldado: los vertices del espejo
            p = Vector((-x.co.x, x.co.y, x.co.z))
            w = min((v for v in bm.verts if v not in comp and (v.co - p).length < 0.002),
                    key=lambda v: (v.co - p).length, default=None)
            if w is not None:
                pin.add(w)
        bmesh.ops.delete(bm, geom=list(comp), context='VERTS')
        n_mini += 1
        anillo = {e.other_vert(v) for v in pin for e in v.link_edges} - pin
        if pin and anillo:
            bmesh.ops.pointmerge(bm, verts=list(pin), merge_co=sum((v.co for v in anillo), Vector()) / len(anillo))
            n_mini += 1
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
print('[dientes] minidientes quitados: %d' % n_mini)

# los dientes: piezas sueltas pequenas junto a la boca
uvl = bm.loops.layers.uv.active
caras = []
for comp in piezas(bm):
    if len(comp) < PIEZA_MAX and min((x.co - boca).length for x in comp) < RADIO_BOCA:
        caras += list({f for x in comp for f in x.link_faces})

n = limpiar(img, caras, uvl, FUERZA, DIFUMINA, SOMBRA)
bm.to_mesh(me); me.update()
print('[dientes] %d caras de dientes, %d texeles limpiados' % (len(caras), n))
if SALIDA:
    bpy.ops.wm.save_as_mainfile(filepath=SALIDA)
else:
    bpy.ops.wm.save_mainfile()
