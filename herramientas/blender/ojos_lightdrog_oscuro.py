# Paso 2 del retoque de ojos del LIGHTDROG OSCURO: el ojo se queda COMO ESTABA, pero el azul que se le salia de
# la calavera (pintado sobre el hueso de la ceja, por fuera de la cuenca) pasa a ser hueso (inpainting con lo que
# lo rodea). Solo se toca el azul que cae en las caras expuestas que encuentra el paso 1
# (ojos_lightdrog_oscuro_expuesto.py). Solo cambia el color base del glb: malla, rig y animaciones igual.
# Uso: python ojos_lightdrog_oscuro.py <entrada.glb> <expuestas.json> <salida.glb>
import io, json, struct, sys
import numpy as np, cv2
from PIL import Image, ImageDraw
from scipy import ndimage as nd

src, expuestas, dst = sys.argv[1], sys.argv[2], sys.argv[3]
b = open(src, 'rb').read()
L = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + L]); bo = 20 + L + 8
blob = b[bo:bo + j['buffers'][0]['byteLength']]
def vista(i):
    v = j['bufferViews'][i]; o = v.get('byteOffset', 0); return blob[o:o + v['byteLength']]
im = j['images'][j['textures'][j['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']]
a = np.asarray(Image.open(io.BytesIO(vista(im['bufferView']))).convert('RGB'))
H, W = a.shape[:2]
fuera = Image.new('L', (W, H), 0); dr = ImageDraw.Draw(fuera)
for pts in json.load(open(expuestas)):
    dr.polygon([(x * W / 2048, y * H / 2048) for x, y in pts], fill=255)
fuera = nd.binary_dilation(np.asarray(fuera) > 0, iterations=2)
f = a.astype(float) / 255
mx = f.max(2); mn = f.min(2); sat = (mx - mn) / (mx + 1e-5); lum = f @ [0.3, 0.55, 0.15]
azul = (f[..., 2] - f[..., 0] > 0.06) & (sat > 0.15)
quitar = nd.binary_dilation(azul & fuera, iterations=2) & fuera
bgr = cv2.cvtColor(a, cv2.COLOR_RGB2BGR)
out = cv2.cvtColor(cv2.inpaint(bgr, quitar.astype(np.uint8) * 255, 5, cv2.INPAINT_TELEA), cv2.COLOR_BGR2RGB)
o = io.BytesIO(); Image.fromarray(out).save(o, 'JPEG' if im['mimeType'] == 'image/jpeg' else 'PNG', quality=95)
nuevo = o.getvalue()
outb = bytearray()
for i in sorted(range(len(j['bufferViews'])), key=lambda i: j['bufferViews'][i].get('byteOffset', 0)):
    v = j['bufferViews'][i]; d = nuevo if i == im['bufferView'] else vista(i)
    while len(outb) % 4: outb.append(0)
    v['byteOffset'] = len(outb); v['byteLength'] = len(d); outb += d
while len(outb) % 4: outb.append(0)
j['buffers'][0]['byteLength'] = len(outb)
js = json.dumps(j, separators=(',', ':')).encode()
while len(js) % 4: js += b' '
open(dst, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(outb)) + struct.pack('<II', len(js), 0x4E4F534A)
                      + js + struct.pack('<II', len(outb), 0x004E4942) + outb)
print('azul total', int(azul.sum()), 'quitado (por fuera)', int(quitar.sum()))
