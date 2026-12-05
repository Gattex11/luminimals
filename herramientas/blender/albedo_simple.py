"""Textura estilo portatil clasico: solo albedo, poco detalle, colores limpios.

- Suaviza el color base (quita ruido de escamas y microsombreado) y lo baja a 512 px.
- Aplana tonos (menos variacion de luz) y sube un poco la saturacion.
- Las venas cian se detectan en el original y se repintan nitidas encima.
- Material final: solo albedo (+ emision de las venas). Fuera normal, rugosidad y metal.

Uso: blender --background <archivo.blend> --python albedo_simple.py -- <dir_renders> [size] [blur]
"""
import bpy, sys, os, math
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:]
rdir = args[0]
SIZE = int(args[1]) if len(args) > 1 else 512
BLUR = int(args[2]) if len(args) > 2 else 7          # radio de suavizado (px a 2048)

ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent)
base = next(i for i in bpy.data.images if 'basecolor' in i.name.lower())
W, H = base.size
a = np.array(base.pixels[:], dtype=np.float32).reshape(H, W, 4)[:, :, :3]


def box(img, r):
    """desenfoque de caja separable (rapido con sumas acumuladas)"""
    out = img
    for axis in (0, 1):
        c = np.cumsum(np.pad(out, [(r + 1, r) if i == axis else (0, 0) for i in range(out.ndim)], mode='edge'),
                      axis=axis)
        hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + out.shape[axis]), axis=axis)
        lo = np.take(c, np.arange(0, out.shape[axis]), axis=axis)
        out = (hi - lo) / (2 * r + 1)
    return out


# --- mapa de islas UV (cada trozo de la textura con su id) a resolucion completa
import bmesh
bm = bmesh.new(); bm.from_mesh(ob.data)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
uvl = bm.loops.layers.uv.active
bm.faces.ensure_lookup_table()
parent = list(range(len(bm.faces)))
def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x
for e in bm.edges:
    if len(e.link_faces) != 2:
        continue
    f1, f2 = e.link_faces
    def uvs(f):
        return {l.vert.index: l[uvl].uv.copy() for l in f.loops if l.vert in e.verts}
    u1, u2 = uvs(f1), uvs(f2)
    if all((u1[k] - u2[k]).length < 1e-5 for k in u1):
        parent[find(f1.index)] = find(f2.index)
ids = np.full((H, W), -1, dtype=np.int32)
for f in bm.faces:
    pts = np.array([(l[uvl].uv.x * W, l[uvl].uv.y * H) for l in f.loops])
    x0, y0 = np.floor(pts.min(0)).astype(int); x1, y1 = np.ceil(pts.max(0)).astype(int)
    x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W - 1), min(y1, H - 1)
    if x1 < x0 or y1 < y0:
        continue
    X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
    (ax, ay), (bx, by), (cx, cy) = pts
    den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(den) < 1e-9:
        continue
    l1 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / den
    l2 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / den
    inside = (l1 >= -0.02) & (l2 >= -0.02) & (1 - l1 - l2 >= -0.02)
    sub = ids[y0:y1 + 1, x0:x1 + 1]
    sub[inside] = find(f.index)
bm.free()
islands = np.unique(ids[ids >= 0])


def island_blur(img, r):
    """desenfoque normalizado que no mezcla pixeles de islas distintas"""
    out = img.copy()
    for k in islands:
        ys, xs = np.nonzero(ids == k)
        y0, y1 = max(ys.min() - r, 0), min(ys.max() + r + 1, H)
        x0, x1 = max(xs.min() - r, 0), min(xs.max() + r + 1, W)
        m = (ids[y0:y1, x0:x1] == k).astype(np.float32)
        sub = img[y0:y1, x0:x1]
        num = box(sub * m[..., None], r)
        den = box(m[..., None], r)
        res = num / np.maximum(den, 1e-4)
        o = out[y0:y1, x0:x1]
        o[m > 0] = res[m > 0]
    return out


# --- mascara de venas (cian: azul alto, rojo bajo)
r, g, b = a[..., 0], a[..., 1], a[..., 2]
vein = np.clip(((b - r) - 0.10) * 6.0, 0, 1) * np.clip((b - 0.22) * 6.0, 0, 1)
vein_col = np.array([0.20, 0.85, 1.0], dtype=np.float32)

# --- color base simplificado (por isla): quitamos venas y suavizamos el ruido de escamas
no_vein = a * (1 - vein[..., None]) + island_blur(a, BLUR * 2) * vein[..., None]
smooth = island_blur(island_blur(no_vein, BLUR), BLUR)
broad = island_blur(smooth, BLUR * 5)
lum = smooth.mean(axis=2, keepdims=True)
lum_b = broad.mean(axis=2, keepdims=True)
flat = np.clip(smooth * (0.55 + 0.45 * (lum_b / np.maximum(lum, 1e-3))), 0, 1)
grey = flat.mean(axis=2, keepdims=True)
flat = np.clip(grey + (flat - grey) * 1.35, 0, 1) ** 0.9
# relleno de los huecos entre islas con el color vecino (evita bordes oscuros con mipmaps)
filled = flat.copy()
valid = (ids >= 0).astype(np.float32)
for _ in range(6):
    num = box(filled * valid[..., None], 2)
    den = box(valid[..., None], 2)
    grow = (valid == 0) & (den[..., 0] > 1e-3)
    filled[grow] = (num / np.maximum(den, 1e-4))[grow]
    valid = np.maximum(valid, grow.astype(np.float32))

# --- bajar resolucion (media) y venas finas (umbral, no maximo)
step = W // SIZE
small = filled.reshape(SIZE, step, SIZE, step, 3).mean(axis=(1, 3))
vmask = vein.reshape(SIZE, step, SIZE, step).mean(axis=(1, 3))
vmask = np.clip((vmask - 0.18) * 3.0, 0, 1)
final = small * (1 - vmask[..., None]) + vein_col * vmask[..., None]

def make(name, rgb):
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    im = bpy.data.images.new(name, SIZE, SIZE, alpha=False)
    px = np.ones((SIZE, SIZE, 4), dtype=np.float32)
    px[..., :3] = rgb
    im.pixels[:] = px.ravel()
    im.pack()
    return im

alb = make("dino_albedo", final)
emi = make("dino_emision", vein_col * vmask[..., None])

# --- material solo albedo (+ emision de venas)
mat = ob.data.materials[0]
nt = mat.node_tree
for n in list(nt.nodes):
    if n.type not in ('OUTPUT_MATERIAL',):
        nt.nodes.remove(n)
out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
bsdf.inputs['Roughness'].default_value = 1.0
bsdf.inputs['Specular IOR Level'].default_value = 0.0
bsdf.inputs['Metallic'].default_value = 0.0
ta = nt.nodes.new('ShaderNodeTexImage'); ta.image = alb
te = nt.nodes.new('ShaderNodeTexImage'); te.image = emi
nt.links.new(ta.outputs['Color'], bsdf.inputs['Base Color'])
nt.links.new(te.outputs['Color'], bsdf.inputs['Emission Color'])
bsdf.inputs['Emission Strength'].default_value = 1.0
nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
for im in list(bpy.data.images):
    if im.users == 0 and im.name not in ('Render Result', 'Viewer Node'):
        bpy.data.images.remove(im)

# --- vista previa de la textura
prev = bpy.data.images.new("prev", SIZE * 2, SIZE, alpha=False)
pp = np.ones((SIZE, SIZE * 2, 4), dtype=np.float32)
orig_small = a.reshape(SIZE, step, SIZE, step, 3).mean(axis=(1, 3))
pp[:, :SIZE, :3] = orig_small
pp[:, SIZE:, :3] = final
prev.pixels[:] = pp.ravel()
prev.filepath_raw = os.path.join(rdir, 'textura_antes_despues.png')
prev.file_format = 'PNG'
prev.save()
bpy.data.images.remove(prev)
bpy.ops.wm.save_mainfile()
print('[albedo] ok', SIZE, 'px, venas', round(float(vmask.mean()) * 100, 1), '%')
