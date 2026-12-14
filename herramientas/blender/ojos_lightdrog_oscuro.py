# Retoque de textura del LIGHTDROG OSCURO: la textura traia una raya azul clara pintada sobre el hueso del
# parpado, por fuera del ojo; tenida con el color del jugador parecia que el ojo se salia de la cuenca.
# Los azules claros y medios (la raya) pasan a ser hueso (inpainting con lo que los rodea); el globo del ojo,
# azul oscuro, se queda dentro de la cuenca. Solo cambia el color base del glb: malla, rig y animaciones igual.
# Uso: python ojos_lightdrog_oscuro.py <entrada.glb> <salida.glb>
import io, json, struct, sys
import numpy as np, cv2
from PIL import Image
from scipy import ndimage as nd

src, dst = sys.argv[1], sys.argv[2]
b = open(src, 'rb').read()
L = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + L]); bo = 20 + L + 8
blob = b[bo:bo + j['buffers'][0]['byteLength']]
def vista(i):
    v = j['bufferViews'][i]; o = v.get('byteOffset', 0); return blob[o:o + v['byteLength']]
im = j['images'][j['textures'][j['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']]
a = np.asarray(Image.open(io.BytesIO(vista(im['bufferView']))).convert('RGB'))
f = a.astype(float) / 255
mx = f.max(2); mn = f.min(2); sat = (mx - mn) / (mx + 1e-5); lum = f @ [0.3, 0.55, 0.15]
azul = (f[..., 2] - f[..., 0] > 0.06) & (sat > 0.15)
raya = azul & (lum > 0.2)
raya = nd.binary_dilation(raya, iterations=2) & ~(azul & (lum <= 0.12))     # con su borde, sin tocar el globo
bgr = cv2.cvtColor(a, cv2.COLOR_RGB2BGR)
out = cv2.inpaint(bgr, raya.astype(np.uint8) * 255, 5, cv2.INPAINT_TELEA)
out = cv2.cvtColor(out, cv2.COLOR_BGR2RGB)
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
print('raya px', int(raya.sum()), im['mimeType'])
