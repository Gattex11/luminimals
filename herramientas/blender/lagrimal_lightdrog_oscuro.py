# Paso 3 del retoque de ojos del LIGHTDROG OSCURO: en el LAGRIMAL (la esquina de dentro de cada ojo) quedaba
# una mancha azul pintada sobre el hueso, por fuera de la ranura del ojo. Con el color propio del jugador se
# giraba igual que el ojo y parecia pintura del mismo color, igual que un reflejo azul claro en el borde de
# arriba de la ranura. Se rellenan con el hueso de alrededor (inpainting).
# Los dos ojos comparten esa parte de la textura (UV en espejo), asi que basta una zona.
# El brillo de dentro de la ranura (el ojo de verdad) no se toca. Solo cambia el color base del glb.
# Uso: python lagrimal_lightdrog_oscuro.py <entrada.glb> <salida.glb>
import io, json, struct, sys
import numpy as np, cv2
from PIL import Image
from scipy import ndimage as nd

ZONAS = [(325, 616, 346, 637),      # x0, y0, x1, y1 en una textura de 2048: el lagrimal
         (1900, 180, 1936, 212)]     # y un reflejo azul claro sobre el hueso, en el borde de arriba de la ranura
src, dst = sys.argv[1], sys.argv[2]
b = open(src, 'rb').read()
L = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + L]); bo = 20 + L + 8
blob = b[bo:bo + j['buffers'][0]['byteLength']]
def vista(i):
    v = j['bufferViews'][i]; o = v.get('byteOffset', 0); return blob[o:o + v['byteLength']]
im = j['images'][j['textures'][j['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']]
a = np.asarray(Image.open(io.BytesIO(vista(im['bufferView']))).convert('RGB'))
H, W = a.shape[:2]
f = a.astype(float) / 255
mx = f.max(2); mn = f.min(2); d = mx - mn; sat = d / (mx + 1e-5)
r, g, bl = f[..., 0], f[..., 1], f[..., 2]
dd = np.where(d > 1e-6, d, 1)
hue = np.where(mx == r, ((g - bl) / dd) % 6, np.where(mx == g, (bl - r) / dd + 2, (r - g) / dd + 4)) / 6
zona = np.zeros((H, W), bool)
for z in ZONAS:
    x0, y0, x1, y1 = [int(v * W / 2048) for v in z]
    zona[y0:y1, x0:x1] = True
frio = (hue > 0.18) & (hue < 0.9) & (sat > 0.03)       # todo lo que no es el tono calido del hueso
quitar = nd.binary_dilation(frio & zona, iterations=1) & zona
bgr = cv2.cvtColor(a, cv2.COLOR_RGB2BGR)
out = cv2.cvtColor(cv2.inpaint(bgr, quitar.astype(np.uint8) * 255, 4, cv2.INPAINT_TELEA), cv2.COLOR_BGR2RGB)
o = io.BytesIO(); Image.fromarray(out).save(o, 'JPEG' if im['mimeType'] == 'image/jpeg' else 'PNG', quality=95)
nuevo = o.getvalue()
outb = bytearray()
for i in sorted(range(len(j['bufferViews'])), key=lambda i: j['bufferViews'][i].get('byteOffset', 0)):
    v = j['bufferViews'][i]; dat = nuevo if i == im['bufferView'] else vista(i)
    while len(outb) % 4: outb.append(0)
    v['byteOffset'] = len(outb); v['byteLength'] = len(dat); outb += dat
while len(outb) % 4: outb.append(0)
j['buffers'][0]['byteLength'] = len(outb)
js = json.dumps(j, separators=(',', ':')).encode()
while len(js) % 4: js += b' '
open(dst, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(outb)) + struct.pack('<II', len(js), 0x4E4F534A)
                      + js + struct.pack('<II', len(outb), 0x004E4942) + outb)
print('lagrimal: quitados', int(quitar.sum()), 'texels')
