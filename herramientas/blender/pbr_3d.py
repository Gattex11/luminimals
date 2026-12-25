"""TEXTURA LIMPIA Y PBR PARA LAS FORMAS OSCURAS (Isopod, Lightdrog y Skylance).
El problema: el modelo trae la piel troceada en miles de islas diminutas con el color sucio, y se ve como ruido y rayitas.
Aqui la textura se limpia EN 3D, sobre el cuerpo (los vecinos de un punto son los que tiene al lado de verdad, no en la imagen):
  1. cada texel sabe en que punto del cuerpo cae;  2. la nube de puntos se suaviza sin emborronar los bordes (las rayas siguen
  nitidas);  3. se calcula lo hundido que esta cada punto (oclusion, con Cycles) y lo que sobresale (filos);  4. con eso se
  repinta el color y se hacen los mapas de metal, rugosidad, oclusion y emision.
Uso: python3 pbr_3d.py <entrada.glb> <salida.glb> isopod|lightdrog|skylance
"""
import io, os, sys, tempfile
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb_lib import Glb

ent, sal, quien = sys.argv[1:4]
ISO, SKY = quien == 'isopod', quien == 'skylance'
g = Glb(ent)
mat = g.j['materials'][0]
pr = [p for m in g.j['meshes'] for p in m['primitives']][0]
P, NO, UV = (g.acc(pr['attributes'][k]).astype(float) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0'))
F = g.acc(pr['indices']).reshape(-1, 3).astype(int)
tex = lambda t: g.j['textures'][t['index']]['source']
C0 = np.asarray(Image.open(io.BytesIO(g.imagen(tex(mat['pbrMetallicRoughness']['baseColorTexture'])))).convert('RGB')).astype(np.float32) / 255
A = C0.shape[0]


def ss(a, b, x):
    k = np.clip((x - a) / (b - a), 0, 1)
    return k * k * (3 - 2 * k)


# ---- 1. que punto del cuerpo pinta cada texel (con un margen alrededor de cada isla)
q = UV[F] * A
tri = np.full((A, A), -1, np.int32)
bar = np.zeros((A, A, 3), np.float32)
hondo = np.full((A, A), -9., np.float32)
for i, t in enumerate(q):
    x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 3, 0)
    x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 4, A)
    M = np.array([t[0] - t[2], t[1] - t[2]]).T
    det = M[0, 0] * M[1, 1] - M[0, 1] * M[1, 0]
    if abs(det) < 1e-9 or x1 <= x0 or y1 <= y0:
        continue
    X, Y = np.meshgrid(np.arange(x0, x1) + .5 - t[2, 0], np.arange(y0, y1) + .5 - t[2, 1])
    a = (M[1, 1] * X - M[0, 1] * Y) / det
    b = (-M[1, 0] * X + M[0, 0] * Y) / det
    l = np.stack([a, b, 1 - a - b], 2)
    alt = abs(det) / np.array([np.linalg.norm(t[1] - t[2]), np.linalg.norm(t[0] - t[2]), np.linalg.norm(t[0] - t[1])])
    d = (l * alt).min(2)                                       # distancia al borde, en texeles (negativa = fuera)
    ok = (d > -2.6) & (d > hondo[y0:y1, x0:x1])
    hondo[y0:y1, x0:x1][ok] = np.minimum(d[ok], .01)
    tri[y0:y1, x0:x1][ok] = i
    bar[y0:y1, x0:x1][ok] = l[ok]
con = tri >= 0
ti, ba = tri[con], np.clip(bar[con], -.6, 1.6)
TP = np.einsum('ij,ijk->ik', ba, P[F[ti]]).astype(np.float32)
TN = np.einsum('ij,ijk->ik', ba, NO[F[ti]]).astype(np.float32)
TN /= np.maximum(np.linalg.norm(TN, axis=1, keepdims=True), 1e-6)
dentro = hondo[con] > -.3
print('[pbr_3d] textura %d, texeles con piel %.1f %%' % (A, 100 * con.mean()))

def ojo_sky(q, n_):
    """la rendija triangular de la mascara, encima de la boca"""
    d = np.sqrt((((q - [.066, .582, .818]) / [.030, .016, .036]) ** 2).sum(1))
    return ss(1.15, .75, d)


# ---- oclusion con Cycles (en la pose de reposo)
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.abspath(ent))
ob = [o for o in bpy.data.objects if o.type == 'MESH' and len(o.data.vertices) > 1000][0]
for m in ob.modifiers:
    m.show_viewport = m.show_render = False
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = 48
sc.world = bpy.data.worlds.new('w')
sc.world.light_settings.distance = .28 if ISO else .35 if SKY else .45
im = bpy.data.images.new('ao', 1024, 1024)
mt = ob.data.materials[0]
n = mt.node_tree.nodes.new('ShaderNodeTexImage')
n.image = im
mt.node_tree.nodes.active = n
for o in bpy.data.objects:
    o.select_set(False)
ob.select_set(True)
bpy.context.view_layer.objects.active = ob
sc.render.bake.margin = 3
bpy.ops.object.bake(type='AO')
ao = np.empty(1024 * 1024 * 4, np.float32)
im.pixels.foreach_get(ao)
ao = ao.reshape(1024, 1024, 4)[::-1, :, 0]                     # (Blender: filas de abajo arriba)
AO0 = np.asarray(Image.fromarray(np.ascontiguousarray(ao)).resize((A, A), Image.BILINEAR))[con]
print('[pbr_3d] oclusion media %.2f' % AO0.mean())

# ---- 2. nube de puntos: un punto por celdita de cuerpo (y lado al que mira)
H = .0016 if ISO else .0028 if SKY else .0030
llave = np.concatenate([np.floor(TP / H).astype(np.int64), (TN > 0).astype(np.int64)], 1)[dentro]
llave = llave - llave.min(0)
D = llave.max(0) + 1
k = np.ravel_multi_index(llave.T, D)
_, inv, cnt = np.unique(k, return_inverse=True, return_counts=True)
media = lambda x: np.stack([np.bincount(inv, x[dentro][:, c]) / cnt for c in range(x.shape[1])], 1).astype(np.float32)
p, nn, c, ao1 = media(TP), media(TN), media(C0[con]), media(AO0[:, None])
nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-6)
print('[pbr_3d] nube de %d puntos' % len(p))
arb = cKDTree(p)
K = 26
dis, vec = arb.query(p, K, workers=-1)
mira = np.einsum('ij,ikj->ik', nn, nn[vec]).astype(np.float32)
wn = np.clip(mira, 0, 1) ** 3


def suaviza(x, sig, sc_=None, veces=1, guia=None):
    """media de los vecinos; con sc_, solo de los de color parecido (los bordes no se emborronan)"""
    ws = np.exp(-dis ** 2 / (2 * sig ** 2)).astype(np.float32) * wn
    for _ in range(veces):
        w = ws
        if sc_:
            r = x if guia is None else guia
            w = ws * np.exp(-((r[vec] - r[:, None]) ** 2).sum(2) / (2 * sc_ ** 2))
        x = (x[vec] * w[..., None]).sum(1) / np.maximum(w.sum(1), 1e-6)[:, None]
    return x


amplio = lambda x, veces: suaviza(x, H * 3., None, veces)
c1 = suaviza(suaviza(c, H * 1.6, .22), H * 2.2, .12, 5) if ISO else suaviza(c, H * 1.1, .10)
AOs = suaviza(ao1, H * 2.5, None, 3)[:, 0]
# lo que sobresale: los vecinos caen por debajo del plano tangente
cv = -(np.einsum('ikj,ij->ik', p[vec] - p[:, None], nn) / np.maximum(dis, 1e-6))[:, 1:].mean(1)
filo = amplio(cv[:, None], 1)[:, 0]
print('[pbr_3d] filo: percentiles', np.round(np.percentile(filo, [5, 50, 90, 97]), 3))
R, G, B = c1.T
luz = c1 @ np.array([.3, .59, .11], np.float32)
aoc = ss(.05, .85, AOs)
if ISO:
    oro = ss(.02, .22, R - B)
    # la carne de entre las placas: azul-violeta oscuro. Era lo que mas ruido tenia: fuera las rayitas, un degradado limpio
    carne = ss(.27, .15, luz) * ss(.20, .11, G) * (1 - oro)
    carne = ss(.42, .66, amplio(carne[:, None], 10)[:, 0]) * (1 - oro)
    blando = amplio(c1, 14)
    col_carne = np.array([.050, .035, .17]) + (np.array([.17, .12, .50]) - np.array([.050, .035, .17])) * (aoc ** 1.1)[:, None]
    col_carne = .30 * blando + .70 * col_carne
    # las placas: color plano y vivo, con el oro mas limpio
    placa = c1 * 1.02
    gris = luz[:, None]
    placa = gris + (placa - gris) * 1.10
    placa = placa * np.array([.80, 1.22, 1.12]) + np.array([0, .03, .06])
    placa = placa * (1 - oro[:, None]) + (np.array([1., .70, .10]) * np.clip(.35 + 1.25 * luz, 0, 1.05)[:, None]) * oro[:, None]
    borde = ss(.07, .24, filo) * (1 - carne)
    placa = placa * (1 - .55 * borde[:, None]) + np.array([.42, .72, 1.]) * (.55 * borde * (1 - .7 * oro))[:, None] + np.array([1., .86, .42]) * (.55 * borde * .7 * oro)[:, None]
    col = placa * (1 - carne[:, None]) + col_carne * carne[:, None]
    col *= (.34 + .66 * aoc)[:, None]
    met = (.42 * (1 - oro) + .55 * oro) * (1 - carne)
    rug = (.30 * (1 - oro) + .34 * oro) * (1 - carne) + .62 * carne
    rug = rug - .08 * borde + .22 * (1 - aoc)
    ojo = np.exp(-(((np.abs(p[:, :1]) * [1, 0, 0] + p * [0, 1, 1]) - [0.0353, 0.295, 0.4905]) ** 2).sum(1) / (2 * .013 ** 2)) * ss(.05, .3, c[:, 0] - c[:, 2])    # sus dos ojos dorados
    col = col * (1 - ojo[:, None]) + np.array([1., .80, .16]) * ojo[:, None]
    cian = ss(.52, .78, G) * ss(.75, .92, B) * (1 - ss(.35, .55, R)) * (1 - carne)      # el filo de las guadanas y del hacha brilla un poco
    emi = np.array([.05, .55, 1.]) * (cian * .45)[:, None] + np.array([1., .62, .08]) * ojo[:, None]
elif SKY:                                                      # metal al rojo: coraza naranja, cuchillas moradas, juntas de acero
    mx, mn = c1.max(1), c1.min(1)
    sat = (mx - mn) / np.maximum(mx, .05)
    mor = ss(.02, .16, B - G) * ss(-.12, .05, B - R) * ss(.25, .5, sat)
    acero = ss(.42, .22, sat)
    carne = ss(.30, .12, G / np.maximum(R, .05)) * ss(.35, .6, R) * (1 - mor) * (1 - acero) * ss(.60, .64, p[:, 2]) * ss(.16, .13, abs(p[:, 0])) * ss(.60, .56, p[:, 1])     # la lengua y el paladar
    nar = np.clip(1 - mor - acero - carne, 0, 1)
    f = suaviza(np.stack([mor, acero, carne, nar], 1), H * 1.3, None, 1)
    mor, acero, carne, nar = (f / np.maximum(f.sum(1, keepdims=True), 1e-6)).T
    borde = ss(.15, .34, filo)
    lz = amplio(luz[:, None], 4)[:, 0]                         # el sombreado pintado, sin las manchas
    kn = np.clip((lz - .25) / .45, 0, 1)[:, None]
    c_n = np.array([.84, .29, .015]) * (1 - kn) + np.array([1., .66, .08]) * kn
    c_n = c_n * (1 - .6 * borde[:, None]) + np.array([1., .78, .36]) * .6 * borde[:, None]
    km = np.clip(lz / .30, 0, 1)[:, None]
    c_m = np.array([.17, .03, .46]) * (1 - km) + np.array([.46, .11, 1.]) * km
    c_m = c_m * (1 - .40 * borde[:, None]) + np.array([.74, .50, 1.]) * .40 * borde[:, None]
    c_a = np.clip(luz[:, None] * 1.15 + .04, 0, .92) * np.array([.96, .98, 1.04])
    col = c_n * nar[:, None] + c_m * mor[:, None] + c_a * acero[:, None] + c1 * np.array([1.0, .9, .9]) * carne[:, None]
    col *= (.30 + .70 * aoc)[:, None]
    met = .45 * nar + .38 * mor + .70 * acero * ss(.62, .40, luz) + 0 * carne
    rug = .23 * nar + .23 * mor + .36 * acero + .45 * carne - .06 * borde + .25 * (1 - aoc)
    brasa = nar * ss(.42, .10, AOs) * ss(.35, .60, p[:, 2])     # el calor asoma por las rendijas de la cabeza
    oj = np.stack([abs(p[:, 0]), p[:, 1], p[:, 2]], 1)
    ojo = ojo_sky(oj, nn)
    col = col * (1 - ojo[:, None]) + np.array([.80, .55, 1.]) * ojo[:, None]
    emi = np.array([1., .24, .02]) * (.55 * brasa)[:, None] + np.array([.62, .22, 1.]) * ojo[:, None]
else:
    calido = R - B
    hueso = ss(.24, .40, luz) * ss(-.02, .06, calido)
    hueso = suaviza(hueso[:, None], H * 1.5, None, 1)[:, 0]
    borde = ss(.10, .30, filo)
    # hueso: marfil limpio, tostado en las grietas; piel: negro azulado de obsidiana
    tint = c1 / np.maximum(luz[:, None], .05)
    h = np.clip(luz * 1.10, 0, .84)[:, None] * (.45 * tint + .55 * np.array([1.10, 1.0, .82]))
    h = h * (aoc[:, None] ** np.array([.55, .80, 1.05]))
    h = h * (1 - .22 * borde[:, None]) + np.array([1., .97, .88]) * .22 * borde[:, None]
    rojo = ss(.05, .14, R - np.maximum(G, B)) * (1 - hueso)
    s_ = np.clip((luz - .015) * 1.35, 0, 1)[:, None] * np.array([.70, .92, 1.22])
    s_ = s_ * (.30 + .70 * aoc)[:, None] + np.array([.16, .30, .55]) * (.16 * borde)[:, None]
    s_ = s_ * (1 - .75 * rojo[:, None]) + c1 * np.array([1.35, .8, .8]) * .75 * rojo[:, None]
    col = s_ * (1 - hueso[:, None]) + h * hueso[:, None]
    met = .38 * (1 - hueso)
    rug = .40 * hueso + .34 * (1 - hueso) + .25 * (1 - aoc)
    do = np.sqrt((((np.abs(p[:, :1]) * [1, 0, 0] + p * [0, 1, 1]) - [.09, .619, .928]) ** 2).sum(1))     # el iris azul, en el fondo de la cuenca
    ojo = ss(.030, .012, do)
    col = col * (1 - ojo[:, None]) + np.array([.45, .85, 1.]) * ojo[:, None]
    emi = np.array([.12, .55, 1.]) * (.95 * ojo + .30 * ss(.065, .02, do))[:, None]
col = np.clip(col, 0, 1)
tod = np.concatenate([col, emi, np.stack([np.clip(met, 0, 1), np.clip(rug, .16, 1), AOs], 1)], 1).astype(np.float32)

# ---- 4. de vuelta a la imagen
fin = np.zeros((len(TP), tod.shape[1]), np.float32)
for i in range(0, len(TP), 400000):
    d, v = arb.query(TP[i:i + 400000], 7, workers=-1)
    w = np.exp(-d ** 2 / (2 * (H * .62) ** 2)) * np.clip(np.einsum('ij,ikj->ik', TN[i:i + 400000], nn[v]), .02, 1) ** 2 + 1e-9
    fin[i:i + 400000] = (tod[v] * w[..., None]).sum(1) / w.sum(1)[:, None]


def imagen(x, resto):
    o = np.empty((A, A, 3), np.float32)
    o[:] = resto
    o[con] = x
    return Image.fromarray((np.clip(o, 0, 1) * 255 + .5).astype(np.uint8))


def mete(im_, nombre, cal=94):
    b_ = io.BytesIO()
    im_.save(b_, 'JPEG', quality=cal, subsampling=0)
    return g.pon_imagen(b_.getvalue(), 'image/jpeg', nombre)


pm = mat['pbrMetallicRoughness']
pm['baseColorTexture'] = {'index': mete(imagen(fin[:, :3], fin[:, :3].mean(0)), quien + '_color')}
orm = mete(imagen(np.stack([.25 + .75 * fin[:, 8], fin[:, 7], fin[:, 6]], 1), (1, .5, 0)), quien + '_orm', 92)
pm['metallicRoughnessTexture'] = {'index': orm}
mat['occlusionTexture'] = {'index': orm, 'strength': .8}
pm['metallicFactor'] = pm['roughnessFactor'] = 1
if fin[:, 3:6].max() > .1:
    mat['emissiveTexture'] = {'index': mete(imagen(fin[:, 3:6], 0).resize((1024, 1024), Image.LANCZOS), quien + '_emision', 90)}
    mat['emissiveFactor'] = [1, 1, 1]
# fuera las imagenes que ya no usa nadie
usa = sorted({t['index'] for t in [pm['baseColorTexture'], pm['metallicRoughnessTexture'], mat.get('emissiveTexture'), mat.get('normalTexture')] if t})
fu = [g.j['textures'][i]['source'] for i in usa]
g.j['images'] = [g.j['images'][i] for i in fu]
g.j['textures'] = [{**g.j['textures'][i], 'source': n_} for n_, i in enumerate(usa)]
for t in [pm['baseColorTexture'], pm['metallicRoughnessTexture'], mat['occlusionTexture'], mat.get('emissiveTexture'), mat.get('normalTexture')]:
    if t:
        t['index'] = usa.index(t['index'])

if not ISO and not SKY:                                                    # la punta de un cuerno iba pegada al lomo: los cuernos, enteros con la cabeza
    J, W = g.acc(pr['attributes']['JOINTS_0']), g.acc(pr['attributes']['WEIGHTS_0'])
    hue = [g.j['nodes'][i]['name'] for i in g.j['skins'][0]['joints']]
    cab = hue.index('head')
    mal = (P[:, 2] > .50) & (P[:, 1] > .80) & (abs(P[:, 0]) > .15)
    pc = (W * (J == cab)).sum(1)
    print('[pbr_3d] cuernos: %d vertices, %d mal pesados' % (mal.sum(), (mal & (pc < .5 * W.sum(1))).sum()), P[mal & (pc < .5 * W.sum(1))].min(0) if (mal & (pc < .5 * W.sum(1))).any() else '')
    J[mal], W[mal] = 0, 0
    J[mal, 0], W[mal, 0] = cab, 1 if W.dtype == np.float32 else np.iinfo(W.dtype).max
    g.pon(pr['attributes']['JOINTS_0'], J)
    g.pon(pr['attributes']['WEIGHTS_0'], W)
g.guardar(sal)
print('[pbr_3d] listo', os.path.getsize(sal) // 1024, 'KB')
