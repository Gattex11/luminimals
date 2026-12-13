"""(ISOPOD MAX) DIENTES LIMPIOS: los dientes del anillo de la boca venian color hueso con manchas pardas (sobre todo
en la base), y de cerca parecian sucios. Cada diente es una pieza suelta de la malla dentro de la boca; solo su
textura pasa a un marfil limpio. Se conserva un sombreado suave (la luminancia original muy difuminada, asi que
la base queda algo mas oscura que la punta), pero desaparecen las manchas. El resto de la textura no se toca.
Antes quita los dos minidientes de arriba del anillo (ver MINIDIENTES).

Uso: blender --background isopod_max_trabajo.blend --python iso_max_dientes.py -- <salida.blend> [fuerza 0..1]
(la textura de color queda empaquetada dentro de <salida.blend>; despues, iso_max_anim.py exporta el .glb)
"""
import bpy, bmesh, sys
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SALIDA = args[0] if args else None
FUERZA = float(args[1]) if len(args) > 1 else 0.9
MARFIL = np.array([0.95, 0.91, 0.83], np.float32)    # blanco hueso calido (no blanco puro: es un bicho)
RADIO_BOCA = 0.13          # m: piezas sueltas a menos de esto del hueso 'boca'
PIEZA_MAX = 1000           # vertices: lo que sea mas grande es el cuerpo, no un diente
DIFUMINA = 7               # px: radio del difuminado del sombreado (borra las manchas, deja el degradado)
SOMBRA = (0.72, 1.04)      # el sombreado relativo queda entre estos limites
MINI_MAX = 12              # vertices: un "minidiente" suelto (los dientes de verdad tienen 25-30)

ob = bpy.data.objects['IsoMax']; me = ob.data
boca = bpy.data.objects['IsoMax_rig'].data.bones['boca'].head_local
img = next(n.image for n in ob.active_material.node_tree.nodes
           if n.type == 'TEX_IMAGE' and n.image and n.image.name.endswith('_0'))   # el color base de Tripo
W, H = img.size
px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)

def piezas(bm):
    """las piezas sueltas de la malla (listas de vertices)"""
    visto = set(); out = []
    for v in bm.verts:
        if v.index in visto:
            continue
        pila = [v]; comp = []; visto.add(v.index)
        while pila:
            x = pila.pop(); comp.append(x)
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in visto:
                    visto.add(o.index); pila.append(o)
        out.append(comp)
    return out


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

# sus texeles (triangulos de UV rasterizados, con un pelin de margen para no dejar bordes sucios)
mask = np.zeros((H, W), bool)
for f in caras:
    uv = [l[uvl].uv * 1.0 for l in f.loops]
    for i in range(1, len(uv) - 1):
        t = np.array([uv[0], uv[i], uv[i + 1]], np.float32) * np.array([W, H], np.float32)
        x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0)
        x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 1, [W - 1, H - 1])
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        a, b, c = t
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(d) < 1e-9:
            continue
        l1 = ((b[0] - gx) * (c[1] - gy) - (c[0] - gx) * (b[1] - gy)) / d
        l2 = ((c[0] - gx) * (a[1] - gy) - (a[0] - gx) * (c[1] - gy)) / d
        dentro = (l1 >= -0.06) & (l2 >= -0.06) & (1 - l1 - l2 >= -0.06)
        mask[gy[dentro].astype(int), gx[dentro].astype(int)] = True


def caja(a, r):
    """difuminado de caja (2 pasadas = casi gaussiano) con sumas acumuladas"""
    for _ in range(2):
        for eje in (0, 1):
            c = np.cumsum(np.pad(a, [(r + 1, r) if k == eje else (0, 0) for k in range(2)], mode='edge'), axis=eje)
            a = (np.take(c, range(2 * r + 1, c.shape[eje]), axis=eje) - np.take(c, range(0, c.shape[eje] - 2 * r - 1), axis=eje)) / (2 * r + 1)
    return a


lum = px[..., :3].mean(-1)
m = mask.astype(np.float32)
suave = caja(lum * m, DIFUMINA) / np.maximum(caja(m, DIFUMINA), 1e-4)    # sin mezclar con lo de fuera del diente
ref = np.percentile(suave[mask], 85)
sombra = np.clip(suave / max(ref, 1e-3), *SOMBRA)
limpio = MARFIL[None, None, :] * sombra[..., None]
col = px[..., :3]
px[..., :3] = np.where(mask[..., None], np.clip(col * (1 - FUERZA) + limpio * FUERZA, 0, 1), col)
img.pixels = px.ravel()
img.pack()
bm.to_mesh(me); me.update()
print('[dientes] %d caras de dientes, %d texeles limpiados (%.1f %% de la textura)' % (len(caras), mask.sum(), 100 * mask.mean()))
if SALIDA:
    bpy.ops.wm.save_as_mainfile(filepath=SALIDA)
else:
    bpy.ops.wm.save_mainfile()
