# Retoque de textura del ISOPOD PUP (se paso una vez sobre el glb original de Tripo):
#   ojos de estilo anime (iris magenta/cian con contorno negro) -> se queda el iris (magenta y cian, pupila
#   negra) y el negro grueso de alrededor pasa a ojo de bicho cian con reflejos violeta, como los del Colt y el Max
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
# profundidad relativa dentro de cada ojo: 0 en el borde, 1 en el centro
labo, no = nd.label(ojo)
dmax = nd.maximum(d, labo, index=np.arange(1, no + 1))
u = np.clip(d / (np.concatenate([[1.0], dmax])[labo] + 1e-5), 0, 1)[..., None]
ruido = nd.gaussian_filter(np.random.default_rng(3).random((H, W)), 6)
ruido = ((ruido - ruido.min()) / (ruido.max() - ruido.min()))[..., None]
# los ojos de la familia (Colt, Max): cian brillante con reflejos violeta, de bicho, sin iris de dibujo
hondo = np.array([0.03, 0.16, 0.20])
cian = np.array([0.30, 0.86, 0.86])
violeta = np.array([0.62, 0.38, 0.86])
col = hondo + (cian - hondo) * np.clip(u * 1.4, 0, 1) ** 0.8
col = col + (violeta - col) * (0.35 * ruido * (1 - u))      # destellos violeta hacia el borde
col = col * (0.9 + 0.2 * ruido)
fac = ((xx % 6 < 2) & (yy % 6 < 2)).astype(float)[..., None] * 0.05 * u   # facetas muy suaves
col = col + fac
# borde: transicion suave a la piel (nada de contorno negro duro)
borde = np.clip(d / 5.0, 0, 1)[..., None]
piel = nd.gaussian_filter(a * (~ojo)[..., None], (8, 8, 0)) / (nd.gaussian_filter((~ojo).astype(float), 8)[..., None] + 1e-4)
rim = piel * 0.5 + hondo * 0.5
nuevo_ojo = rim * (1 - borde) + col * borde
# el iris original (magenta y cian, con su pupila negra) se conserva tal cual: solo desaparece el negro de alrededor
iris = ojo & (lum > 0.25) & (sat > 0.4)
iris = nd.binary_fill_holes(nd.binary_closing(iris, iterations=4))
iris = nd.binary_opening(iris, iterations=2)
k_i = nd.gaussian_filter(iris.astype(float), 1.2)[..., None]            # borde del iris suavizado
nuevo_ojo = a * k_i + nuevo_ojo * (1 - k_i)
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
print('ojo px', int(ojo.sum()), 'iris', int(iris.sum()), 'antena px', int(gris.sum()), 'glb', len(b), '->', len(res))
