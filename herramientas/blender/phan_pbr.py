"""(PHANTIRE COLT) El modelo vino sin PBR: se le pone el MISMO acabado que al Max.
Del Max se aprende que metal y que rugosidad lleva cada color (tabla de 24x24x24) y se aplica a los colores del Colt.
El relieve sale de su propia pintura: las lineas oscuras y las grietas se hunden, con la misma fuerza que en el Max.
Uso: python3 phan_pbr.py <colt_sim.blend> <max_original.blend> <salida.blend>
"""
import bpy, sys
import numpy as np
import cv2

colt, maxi, sal = sys.argv[1:4]
B = 24


def leer(im):
    a, h = im.size
    px = np.empty(a * h * 4, np.float32)
    im.pixels.foreach_get(px)
    return px.reshape(h, a, 4)[..., :3]


def de(mat, entrada):
    b = [n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    n = b.inputs[entrada].links[0].from_node
    return n.image if n.type == 'TEX_IMAGE' else n.inputs['Color'].links[0].from_node.image


def celda(c):
    q = np.clip((c * B).astype(int), 0, B - 1)
    return q[..., 0] * B * B + q[..., 1] * B + q[..., 2]


bpy.ops.wm.open_mainfile(filepath=maxi)
m = [o for o in bpy.data.objects if o.type == 'MESH'][0].data.materials[0]
col = cv2.GaussianBlur(leer(de(m, 'Base Color')), (0, 0), 2)
met, rug = leer(de(m, 'Metallic'))[..., 0], leer(de(m, 'Roughness'))[..., 0]
nor = leer(de(m, 'Normal'))
fuerza = float((nor[..., :2] - .5).std())
k = celda(col).ravel()
n = np.bincount(k, minlength=B ** 3).astype(np.float32)
tm = np.bincount(k, met.ravel(), B ** 3)
tr = np.bincount(k, rug.ravel(), B ** 3)
# las casillas vacias toman la media de sus vecinas
suma = [cv2.GaussianBlur(x.reshape(B, B, B).astype(np.float32), (0, 0), 1.2) for x in (n, tm, tr)]
suma = [np.stack([cv2.GaussianBlur(s[:, :, i], (1, 5), 1.2) for i in range(B)], 2) for s in suma]
lleno = suma[0] > 1e-4
TM = np.where(lleno, suma[1] / np.maximum(suma[0], 1e-6), met.mean()).ravel()
TR = np.where(lleno, suma[2] / np.maximum(suma[0], 1e-6), rug.mean()).ravel()
print('[phan_pbr] Max: metal %.3f, rugosidad %.3f, relieve %.4f' % (met.mean(), rug.mean(), fuerza))

bpy.ops.wm.open_mainfile(filepath=colt)
m = [o for o in bpy.data.objects if o.type == 'MESH'][0].data.materials[0]
nt = m.node_tree
c = leer(de(m, 'Base Color')).copy()
A = c.shape[0]
q = celda(cv2.GaussianBlur(c, (0, 0), 2))
mt, rg = (cv2.GaussianBlur(t[q].astype(np.float32), (0, 0), 1.5) for t in (TM, TR))
luz = c.mean(2)
alt = cv2.GaussianBlur(luz, (0, 0), 2.5) - cv2.GaussianBlur(luz, (0, 0), 28)     # detalle fino, sin las manchas grandes
lava = np.clip((c[..., 1] / np.maximum(c[..., 0], 1e-3) - .24) / .16, 0, 1) * (c[..., 0] > .55) * (c[..., 2] < .5)
alt -= .35 * cv2.GaussianBlur(lava.astype(np.float32), (0, 0), 3)
gx, gy = cv2.Sobel(alt, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(alt, cv2.CV_32F, 0, 1, ksize=3)
esc = fuerza / max(float(np.r_[gx.ravel()[::7], gy.ravel()[::7]].std()), 1e-6)
nx, ny = np.clip(-gx * esc * 2, -.7, .7), np.clip(-gy * esc * 2, -.7, .7)
nz = np.sqrt(np.clip(1 - nx ** 2 - ny ** 2, .1, 1))
nm = np.stack([nx, ny, nz], 2) * .5 + .5


def imagen(nombre, d):
    i = bpy.data.images.new(nombre, A, A)
    i.colorspace_settings.name = 'Non-Color'
    p = np.ones((A, A, 4), np.float32)
    p[..., :3] = d if d.ndim == 3 else d[..., None]
    i.pixels.foreach_set(p.ravel())
    i.update()
    i.pack()
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = i
    return t


b = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'][0]
nt.links.new(imagen('phantire_colt_metallic', mt).outputs[0], b.inputs['Metallic'])
nt.links.new(imagen('phantire_colt_roughness', rg).outputs[0], b.inputs['Roughness'])
nn = [n for n in nt.nodes if n.type == 'NORMAL_MAP'][0]
nt.links.new(imagen('phantire_colt_normal', nm).outputs[0], nn.inputs['Color'])
nn.inputs['Strength'].default_value = 1.              # (venia a 0)
nt.links.new(nn.outputs[0], b.inputs['Normal'])
print('[phan_pbr] Colt: metal %.3f, rugosidad %.3f, relieve %.4f' % (mt.mean(), rg.mean(), (nm[..., :2] - .5).std()))
bpy.ops.wm.save_as_mainfile(filepath=sal)
