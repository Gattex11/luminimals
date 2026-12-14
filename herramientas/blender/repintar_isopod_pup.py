# Retoque de textura del ISOPOD PUP (se paso una vez sobre el glb original de Tripo):
#   ojos de estilo anime (iris magenta/cian con contorno negro) -> ojo de bicho oscuro y brillante, con borde suave
#   antenas grises con rayas negras -> lila del cuerpo
# Repinta el color base y la rugosidad y los vuelve a meter en el glb sin tocar malla, rig ni animaciones.
# Uso: python repintar_isopod_pup.py <entrada.glb> <salida.glb>
import io, json, struct, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as nd

src, dst = sys.argv[1], sys.argv[2]
b = open(src, 'rb').read()
L = struct.unpack('<I', b[12:16])[0]
j = json.loads(b[20:20 + L])
bin0 = 20 + L + 8
blob = bytearray(b[bin0:bin0 + j['buffers'][0]['byteLength']])
def vista(i):
    v = j['bufferViews'][i]; o = v.get('byteOffset', 0); return bytes(blob[o:o + v['byteLength']])

alb_im = j['images'][1]; rgh_im = j['images'][2]
a = np.asarray(Image.open(io.BytesIO(vista(alb_im['bufferView']))).convert('RGB')).astype(float) / 255
mr = np.asarray(Image.open(io.BytesIO(vista(rgh_im['bufferView']))).convert('RGB')).astype(float) / 255
H, W, _ = a.shape
lum = a @ [0.3, 0.59, 0.11]
mx = a.max(2); mn = a.min(2); sat = (mx - mn) / (mx + 1e-5)
yy, xx = np.mgrid[0:H, 0:W]

# ---- OJOS: las islas oscuras y saturadas (con su iris dentro) -> ojo de bicho oscuro y brillante
lab, n = nd.label(lum < 0.3)
ojo = np.zeros((H, W), bool)
for i, sl in enumerate(nd.find_objects(lab)):
    m = lab[sl] == i + 1
    if m.sum() > 3000 and sat[sl][m].mean() > 0.55:
        ojo[sl] |= nd.binary_fill_holes(m)
ojo = nd.binary_dilation(ojo, iterations=3)
d = nd.distance_transform_edt(ojo)                     # distancia al borde del ojo (px)
ruido = nd.gaussian_filter(np.random.default_rng(3).random((H, W)), 9)
ruido = (ruido - ruido.min()) / (ruido.max() - ruido.min())
base = np.array([0.07, 0.06, 0.11])
brillo = np.array([0.20, 0.24, 0.34])
k = (0.35 + 0.65 * ruido)[..., None] * np.clip(d / 18.0, 0, 1)[..., None]
col = base + (brillo - base) * k * 0.6
# facetas: puntitos claros muy suaves
fac = ((xx % 6 < 2) & (yy % 6 < 2)).astype(float)[..., None] * 0.035
col = col + fac
# borde: transicion suave al color de la piel (nada de contorno negro duro)
borde = np.clip(d / 6.0, 0, 1)[..., None]
piel = nd.gaussian_filter(a * (~ojo)[..., None], (8, 8, 0)) / (nd.gaussian_filter((~ojo).astype(float), 8)[..., None] + 1e-4)
rim = piel * 0.55 + base * 0.45
nuevo_ojo = rim * (1 - borde) + col * borde
a = np.where(ojo[..., None], nuevo_ojo, a)

# ---- ANTENAS: tiras grises (borde izquierdo de la textura) -> lila del cuerpo, sin rayas negras
zona = ((xx < 128) & (yy > 690) & (yy < 892)) | ((xx < 114) & (yy > 1198) & (yy < 1416))   # las dos islas de las antenas
gris = zona & (a[..., 0] - a[..., 1] < 0.05)          # gris / azulado / negro (el lila y el rosa tienen mas rojo)
gris = nd.binary_closing(gris, iterations=3) & zona
gris = nd.binary_fill_holes(gris)
cuerpo = np.array([0.80, 0.76, 0.88])
l2 = nd.gaussian_filter(lum, 2.0)
t = np.clip((l2 - 0.15) / 0.6, 0, 1)[..., None]
ant = cuerpo * (0.72 + 0.32 * t)
mg = nd.gaussian_filter(gris.astype(float), 1.5)[..., None]
a = a * (1 - mg) + ant * mg

# ---- rugosidad: ojos muy brillantes (canal G = roughness en glTF)
mr2 = mr.copy()
mr2[..., 1] = np.where(ojo, 0.12, mr2[..., 1])

def jpg(arr):
    o = io.BytesIO(); Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).save(o, 'JPEG', quality=93); return o.getvalue()
def png(arr):
    o = io.BytesIO(); Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).save(o, 'PNG', optimize=True); return o.getvalue()
nuevos = {alb_im['bufferView']: jpg(a), rgh_im['bufferView']: png(mr2)}

# reconstruir el buffer: mismas vistas, en el mismo orden, con 4 bytes de alineacion
out = bytearray(); orden = sorted(range(len(j['bufferViews'])), key=lambda i: j['bufferViews'][i].get('byteOffset', 0))
for i in orden:
    v = j['bufferViews'][i]
    datos = nuevos.get(i, vista(i))
    while len(out) % 4: out.append(0)
    v['byteOffset'] = len(out); v['byteLength'] = len(datos); out += datos
while len(out) % 4: out.append(0)
j['buffers'][0]['byteLength'] = len(out)
js = json.dumps(j, separators=(',', ':')).encode()
while len(js) % 4: js += b' '
total = 12 + 8 + len(js) + 8 + len(out)
res = struct.pack('<III', 0x46546C67, 2, total) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(out), 0x004E4942) + out
open(dst, 'wb').write(res)
print('ojo px', int(ojo.sum()), 'antena px', int(gris.sum()), 'glb', len(b), '->', len(res))
