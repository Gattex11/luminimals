"""(ISOPOD MAX) DIENTES LIMPIOS: los dientes del anillo de la boca venian color hueso con manchas pardas (sobre todo
en la base), y de cerca parecian sucios. Cada diente es una pieza suelta de la malla dentro de la boca; solo su
textura pasa a un marfil limpio. Se conserva un sombreado suave (la luminancia original muy difuminada, asi que
la base queda algo mas oscura que la punta), pero desaparecen las manchas. El resto de la textura no se toca.

Uso: blender --background isopod_max_trabajo.blend --python iso_max_dientes.py -- <salida.blend> [fuerza 0..1]
(la textura de color queda empaquetada dentro de <salida.blend>; despues, iso_max_anim.py exporta el .glb)
"""
import bpy, bmesh, sys
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SALIDA = args[0] if args else None
FUERZA = float(args[1]) if len(args) > 1 else 0.9
MARFIL = np.array([0.95, 0.91, 0.83], np.float32)    # blanco hueso calido (no blanco puro: es un bicho)
RADIO_BOCA = 0.13          # m: piezas sueltas a menos de esto del hueso 'boca'
PIEZA_MAX = 1000           # vertices: lo que sea mas grande es el cuerpo, no un diente
DIFUMINA = 7               # px: radio del difuminado del sombreado (borra las manchas, deja el degradado)
SOMBRA = (0.72, 1.04)      # el sombreado relativo queda entre estos limites

ob = bpy.data.objects['IsoMax']; me = ob.data
boca = bpy.data.objects['IsoMax_rig'].data.bones['boca'].head_local
img = next(n.image for n in ob.active_material.node_tree.nodes
           if n.type == 'TEX_IMAGE' and n.image and n.image.name.endswith('_0'))   # el color base de Tripo
W, H = img.size
px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)

# los dientes: piezas sueltas pequenas junto a la boca
bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
uvl = bm.loops.layers.uv.active
visto = set(); caras = []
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
print('[dientes] %d caras de dientes, %d texeles limpiados (%.1f %% de la textura)' % (len(caras), mask.sum(), 100 * mask.mean()))
if SALIDA:
    bpy.ops.wm.save_as_mainfile(filepath=SALIDA)
else:
    bpy.ops.wm.save_mainfile()
