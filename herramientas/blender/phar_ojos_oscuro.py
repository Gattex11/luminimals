"""(PHARADRAX OSCURO) Ojos de dragon: el modelo trae el ojo como una mancha dorada borrosa, sin pupila.
Las caras del globo se proyectan de lado sobre un hueco LIBRE del atlas (3 veces mas resolucion que la piel) y ahi se
pinta: iris dorado con vetas, aro oscuro, pupila vertical negra y un brillo. Los dos ojos usan el mismo dibujo en espejo.
Uso: python3 phar_ojos_oscuro.py <simetrico.blend> <salida.blend>
"""
import bpy, sys
import numpy as np
import cv2
from mathutils import Vector

ent, sal = sys.argv[1:3]
bpy.ops.wm.open_mainfile(filepath=ent)
ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
me = ob.data
# ejes del dibujo: a lo largo del ojo (r), hacia arriba (u) y hacia fuera (d); origen en el centro del iris
d = np.array([.9, -.6, .1]); d /= np.linalg.norm(d)
r = np.array([.6, .9, 0]); r /= np.linalg.norm(r)
u = np.cross(d, r)
O = np.array([.03, -.402, .398]) - r * .0185 + u * .003
GLOBO = np.array([  # centros de las caras del globo (lado +X)
    [.0262, -.4270, .4023], [.0294, -.4208, .3992], [.0289, -.4233, .4045], [.0267, -.4247, .3975], [.0310, -.4167, .4020],
    [.0308, -.4191, .4065], [.0227, -.4298, .3999], [.0232, -.4281, .3965], [.0236, -.4275, .4060], [.0317, -.4133, .4056],
    [.0317, -.4147, .4082], [.0265, -.4237, .4084], [.0198, -.4314, .3979], [.0193, -.4314, .3965], [.0204, -.4303, .3960],
    [.0320, -.4112, .4082], [.0320, -.4117, .4092]])
MEDIO = .0165                                               # medio lado del dibujo, en metros
CX, CY, LADO = 1135, 500, 300                                # hueco libre del atlas de 4096 (columna, fila desde abajo)

uvs = me.uv_layers.active.data
img = {i.name.split('_')[-1] if not i.name.endswith(('_0', '_3')) else i.name[-1]: i for i in bpy.data.images if i.size[0] == 4096}
# el hueco tiene que estar libre de verdad
occ = np.zeros((4096, 4096), np.uint8)
for p in me.polygons:
    cv2.fillPoly(occ, [(np.array([uvs[l].uv for l in p.loop_indices]) * 4096).astype(np.int32)], 1)
m = LADO // 2 + 8
assert occ[CY - m:CY + m, CX - m:CX + m].sum() == 0, 'el hueco del atlas esta ocupado'

n = 0
for p in me.polygons:
    c = np.array(p.center)
    s = 1 if c[0] > 0 else -1
    if np.linalg.norm(GLOBO - c * [s, 1, 1], axis=1).min() > 3e-4:
        continue
    n += 1
    for l in p.loop_indices:
        q = np.array(me.vertices[me.loops[l].vertex_index].co) * [s, 1, 1] - O
        i, j = np.clip([q @ r / MEDIO, q @ u / MEDIO], -1, 1)
        uvs[l].uv = ((CX + i * LADO / 2) / 4096, (CY + j * LADO / 2) / 4096)
print('[phar_ojos_oscuro] %d caras de globo' % n)

# ---- de paso: fuera una astilla suelta junto a cada hombro, y las tapas negras toman el color de la pieza de al lado
import bmesh
bm = bmesh.new()
bm.from_mesh(me)
uvl = bm.loops.layers.uv.active
fuera = []
for s in (1, -1):
    v0 = min(bm.verts, key=lambda v: (v.co - Vector((.141 * s, -.261, .329))).length)
    pieza, pila = {v0}, [v0]
    while pila:
        for e in pila.pop().link_edges:
            for v in e.verts:
                if v not in pieza:
                    pieza.add(v)
                    pila.append(v)
    if len(pieza) < 12:
        fuera += list(pieza)
bmesh.ops.delete(bm, geom=fuera, context='VERTS')
im = img['0']
px = np.empty(4096 * 4096 * 4, np.float32)
im.pixels.foreach_get(px)
px = px.reshape(4096, 4096, 4)


def color(f):
    q = sum((np.array(l[uvl].uv) for l in f.loops)) / len(f.loops)
    return px[int(q[1] * 4095), int(q[0] * 4095), :3], q


negras = 0
for _ in range(6):
    for f in bm.faces:
        k, q = color(f)
        if k.max() < .06 and np.abs(q * 4096 - [CX, CY]).max() > LADO / 2 + 4:
            otras = [g for e in f.edges for g in e.link_faces if g is not f and color(g)[0].max() > .2]
            if otras:
                w = color(max(otras, key=lambda g: g.calc_area()))[1]
                for j, l in enumerate(f.loops):
                    l[uvl].uv = w + np.array([(j == 1) * 4e-4, (j == 2) * 4e-4])
                negras += 1
bm.to_mesh(me)
bm.free()
print('[phar_ojos_oscuro] astillas: %d vertices; caras negras arregladas: %d' % (len(fuera), negras))

# ---- el dibujo (i, j en milimetros, j hacia arriba)
g = (np.arange(LADO * 4) + .5) / (LADO * 4) * 2 - 1
I, J = np.meshgrid(g * MEDIO * 1e3, g * MEDIO * 1e3)
X, Y = I + .9, J + .1                                        # centro del iris
R = np.hypot(X, Y)
A = np.arctan2(Y, X)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mez(a, b, k):
    return a * (1 - k[..., None]) + np.array(b) * k[..., None]


C = np.zeros(X.shape + (3,)) + [.10, .035, .02]               # alrededor del iris: casi negro
vetas = .5 + .5 * np.sin(A * 34 + 3 * np.sin(A * 7)) * np.sin(A * 13 + 1)
iris = mez(np.zeros_like(C) + [1., .90, .22], [.98, .60, .06], ss(2.2, 6.4, R))
iris = iris * (1 - .20 * vetas * ss(1.5, 4, R))[..., None]
C = C * ss(6.6, 7.5, R)[..., None] + iris * (1 - ss(6.6, 7.5, R))[..., None]
ancho = 1.75 * np.sqrt(np.clip(1 - (Y / 6.6) ** 2, 0, 1))     # la pupila: un huso vertical
halo = 1 - ss(0, .9, np.abs(X) - ancho)
C = mez(C, [1., .97, .55], halo * .55 * (1 - ss(5.5, 7, R)))
C = mez(C, [.012, .006, .006], (1 - ss(-.12, .18, np.abs(X) - ancho)) * (np.abs(Y) < 6.6))
C = mez(C, [1, 1, 1], 1 - ss(.55, .8, np.hypot(X + 2.0, (Y - 2.1) * .9)))
C = cv2.resize(C.astype(np.float32), (LADO, LADO), interpolation=cv2.INTER_AREA)

a, b, c0, c1 = CY - LADO // 2, CY + LADO // 2, CX - LADO // 2, CX + LADO // 2
BORDE = 8
for clave, val in (('0', C), ('3', [.5, .5, 1.]), ('metallic', [0, 0, 0]), ('roughness', [.22, .22, .22])):
    im = img[clave]
    px = np.empty(4096 * 4096 * 4, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(4096, 4096, 4)
    if clave == '0':
        px[a - BORDE:b + BORDE, c0 - BORDE:c1 + BORDE, :3] = np.pad(val, ((BORDE, BORDE), (BORDE, BORDE), (0, 0)), 'edge')
    else:
        px[a - BORDE:b + BORDE, c0 - BORDE:c1 + BORDE, :3] = val
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()
bpy.ops.wm.save_as_mainfile(filepath=sal)
