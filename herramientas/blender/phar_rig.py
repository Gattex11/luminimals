"""(PHARADRAX) Rig de BIPEDO con cola: el primero del juego (los demas van a cuatro patas, nadan o reptan).

Los huesos se llaman como los del Lightdrog (cog, hips, spine, neck, head, jaw, arm/forearm/hand, thigh/shin/foot,
tail1..5), para que funcione lo que busque huesos por su nombre. (El ragdoll de la derrota es de cuadrupedos:
aqui no se usa, "_sin_ragdoll" en su .rayos.json; su animacion ya acaba tumbado.)
Pesos: calor de Blender para el cuerpo; cabeza y casco RIGIDOS; mandibula por angulo alrededor de la comisura; y
cada pieza suelta (ojos, dientes, pinchos) entera con el hueso que toca, para que no se estire. Al final se
igualan los dos lados (la malla es simetrica: los pesos tambien).
El Pup, el Colt, el Max y el Oscuro llevan LOS MISMOS huesos, recolocados: asi comparten las animaciones (phar_anim.py).
Uso: python3 phar_rig.py <simetrica.blend> <salida.blend> [pup|colt|max|dark]     (con el modulo bpy)
"""
import bpy, bmesh, sys, math
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

ent, sal = sys.argv[1], sys.argv[2]
COLT = len(sys.argv) > 3 and sys.argv[3] == 'colt'
MAX = len(sys.argv) > 3 and sys.argv[3] == 'max'
DARK = len(sys.argv) > 3 and sys.argv[3] == 'dark'
bpy.ops.wm.open_mainfile(filepath=ent)
ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
me = ob.data

COLA = [(-.19, .125), (-.05, .085), (.08, .067), (.20, .072), (.31, .105), (.50, .152)]
HUESOS = [  # nombre, cabeza, punta, padre, deforma
    ('root', (0, 0, 0), (0, .08, 0), None, False),
    ('cog', (0, -.225, .17), (0, -.225, .23), 'root', False),
    ('hips', (0, -.222, .155), (0, -.235, .225), 'cog', True),
    ('spine', (0, -.235, .225), (0, -.245, .335), 'hips', True),
    ('neck', (0, -.245, .335), (0, -.262, .395), 'spine', True),
    ('head', (0, -.262, .395), (0, -.47, .43), 'neck', True),
    ('jaw', (0, -.345, .435), (0, -.45, .37), 'head', True),
    ('arm.L', (.085, -.232, .328), (.137, -.236, .264), 'spine', True),
    ('forearm.L', (.137, -.236, .264), (.172, -.268, .208), 'arm.L', True),
    ('hand.L', (.172, -.268, .208), (.195, -.290, .140), 'forearm.L', True),
    ('thigh.L', (.082, -.222, .150), (.114, -.272, .108), 'hips', True),
    ('shin.L', (.114, -.272, .108), (.118, -.246, .045), 'thigh.L', True),
    ('foot.L', (.118, -.246, .045), (.128, -.312, .014), 'shin.L', True),
]
if COLT:                                                     # mas alto, piernas largas y erguido; mismos huesos
    COLA = [(.02, .275), (.14, .205), (.27, .153), (.40, .188), (.53, .207), (.655, .188)]
    HUESOS = [
        ('root', (0, 0, 0), (0, .08, 0), None, False),
        ('cog', (0, -.05, .33), (0, -.05, .41), 'root', False),
        ('hips', (0, -.05, .31), (0, -.05, .41), 'cog', True),
        ('spine', (0, -.05, .41), (0, -.04, .575), 'hips', True),
        ('neck', (0, -.04, .575), (0, -.045, .645), 'spine', True),
        ('head', (0, -.045, .645), (0, -.20, .68), 'neck', True),
        ('jaw', (0, -.085, .652), (0, -.17, .597), 'head', True),
        ('arm.L', (.118, -.02, .575), (.232, .0, .47), 'spine', True),
        ('forearm.L', (.232, .0, .47), (.283, -.125, .405), 'arm.L', True),
        ('hand.L', (.283, -.125, .405), (.325, -.22, .345), 'forearm.L', True),
        ('thigh.L', (.092, -.045, .325), (.166, -.098, .200), 'hips', True),
        ('shin.L', (.166, -.098, .200), (.194, -.036, .098), 'thigh.L', True),
        ('foot.L', (.194, -.036, .098), (.252, -.15, .02), 'shin.L', True),
    ]
if MAX:
    COLA = [(.07, .29), (.17, .225), (.27, .178), (.37, .173), (.47, .19), (.572, .20)]
    HUESOS = [
        ('root', (0, 0, 0), (0, .08, 0), None, False),
        ('cog', (0, 0, .35), (0, 0, .43), 'root', False),
        ('hips', (0, 0, .335), (0, -.01, .43), 'cog', True),
        ('spine', (0, -.01, .43), (0, .01, .635), 'hips', True),
        ('neck', (0, .01, .635), (0, .01, .70), 'spine', True),
        ('head', (0, .01, .70), (0, -.20, .76), 'neck', True),
        ('jaw', (0, -.105, .775), (0, -.28, .675), 'head', True),
        ('arm.L', (.135, .03, .665), (.225, .045, .50), 'spine', True),
        ('forearm.L', (.225, .045, .50), (.258, -.02, .395), 'arm.L', True),
        ('hand.L', (.258, -.02, .395), (.275, -.06, .32), 'forearm.L', True),
        ('thigh.L', (.085, -.01, .355), (.138, -.025, .215), 'hips', True),
        ('shin.L', (.138, -.025, .215), (.125, .045, .098), 'thigh.L', True),
        ('foot.L', (.125, .045, .098), (.19, -.045, .015), 'shin.L', True),
    ]
if DARK:                                                     # dragon: cuello largo hacia delante y cola muy larga
    COLA = [(-.11, .165), (.0, .12), (.13, .102), (.27, .136), (.41, .155), (.56, .106)]
    HUESOS = [
        ('root', (0, 0, 0), (0, .08, 0), None, False),
        ('cog', (0, -.185, .19), (0, -.185, .25), 'root', False),
        ('hips', (0, -.18, .18), (0, -.195, .24), 'cog', True),
        ('spine', (0, -.195, .24), (0, -.225, .335), 'hips', True),
        ('neck', (0, -.225, .335), (0, -.335, .39), 'spine', True),
        ('head', (0, -.335, .39), (0, -.49, .37), 'neck', True),
        ('jaw', (0, -.378, .382), (0, -.47, .325), 'head', True),
        ('arm.L', (.095, -.235, .325), (.165, -.235, .275), 'spine', True),
        ('forearm.L', (.165, -.235, .275), (.195, -.283, .205), 'arm.L', True),
        ('hand.L', (.195, -.283, .205), (.195, -.305, .145), 'forearm.L', True),
        ('thigh.L', (.06, -.19, .195), (.105, -.225, .125), 'hips', True),
        ('shin.L', (.105, -.225, .125), (.118, -.19, .052), 'thigh.L', True),
        ('foot.L', (.118, -.19, .052), (.165, -.235, .01), 'shin.L', True),
    ]
for i in range(5):
    a, b = COLA[i], COLA[i + 1]
    HUESOS.append(('tail%d' % (i + 1), (0,) + a, (0,) + b, 'hips' if i == 0 else 'tail%d' % i, True))
for h in [h for h in HUESOS if h[0].endswith('.L')]:
    m = lambda p: (-p[0], p[1], p[2])
    HUESOS.append((h[0][:-1] + 'R', m(h[1]), m(h[2]), h[3][:-1] + 'R' if h[3].endswith('.L') else h[3], True))

arm = bpy.data.objects.new('Pharadrax_rig', bpy.data.armatures.new('Pharadrax_rig'))
bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
for n, a, b, padre, defo in HUESOS:
    e = arm.data.edit_bones.new(n)
    e.head, e.tail, e.use_deform = a, b, defo
    if padre:
        e.parent = arm.data.edit_bones[padre]
bpy.ops.object.mode_set(mode='OBJECT')
nombres = [h[0] for h in HUESOS if h[4]]
ix = {n: i for i, n in enumerate(nombres)}

# ---- piezas sueltas de la malla
bm = bmesh.new()
bm.from_mesh(me)
bm.verts.ensure_lookup_table()
visto, piezas = set(), []
for v in bm.verts:
    if v.index in visto:
        continue
    pila, k = [v], []
    visto.add(v.index)
    while pila:
        a = pila.pop()
        k.append(a.index)
        for e in a.link_edges:
            b = e.other_vert(a)
            if b.index not in visto:
                visto.add(b.index)
                pila.append(b)
    piezas.append(k)
vecinos = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
bm.free()
piezas.sort(key=len, reverse=True)
cuerpo = piezas[0]
P = np.array([v.co for v in me.vertices])

# ---- calor SOLO en el cuerpo principal
tmp = ob.copy()
tmp.data = me.copy()
bpy.context.scene.collection.objects.link(tmp)
bm = bmesh.new()
bm.from_mesh(tmp.data)
bm.verts.ensure_lookup_table()
capa = bm.verts.layers.int.new('orig')
for v in bm.verts:
    v[capa] = v.index
dentro = set(cuerpo)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in dentro], context='VERTS')
bm.to_mesh(tmp.data)
bm.free()
bpy.ops.object.select_all(action='DESELECT')
tmp.select_set(True)
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
W = np.zeros((len(P), len(nombres)))
grupo = {g.index: g.name for g in tmp.vertex_groups}
orig = [d.value for d in tmp.data.attributes['orig'].data]
for v in tmp.data.vertices:
    for g in v.groups:
        if grupo[g.group] in ix:
            W[orig[v.index], ix[grupo[g.group]]] = g.weight
vacios = [i for i in cuerpo if W[i].sum() < .01]
print('[phar_rig] %d piezas; cuerpo %d vertices; sin calor %d' % (len(piezas), len(cuerpo), len(vacios)))
bpy.data.objects.remove(tmp, do_unlink=True)
# los que se quedaron sin calor lo copian de sus vecinos
for _ in range(200):
    falta = [i for i in vacios if W[i].sum() < .01]
    if not falta:
        break
    for i in falta:
        s = sum((W[j] for j in vecinos[i]), np.zeros(len(nombres)))
        if s.sum() > .01:
            W[i] = s / s.sum()


def dorado(semillas, zona, u=.65):
    """(Max) el casco y los brazaletes estan fundidos con el cuerpo: se siguen por el COLOR, de cara en cara, desde la
    punta hasta que se acaba el dorado. Devuelve la mascara de vertices"""
    im = [i for i in bpy.data.images if i.name.startswith('tripo_image') and i.name.endswith('_0')][0]
    a, h = im.size
    px = np.empty(a * h * 4, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(h, a, 4)
    uv = np.array([l.uv for l in me.uv_layers.active.data])
    caras = [list(p.vertices) for p in me.polygons]
    sat, lados = [], {}
    for i, p in enumerate(me.polygons):
        q = uv[list(p.loop_indices)]
        q = np.vstack([q.mean(0), (q + q.mean(0)) / 2]) % 1
        c = px[(q[:, 1] * (h - 1)).astype(int), (q[:, 0] * (a - 1)).astype(int), :3].mean(0)
        sat.append(1 - c.min() / max(c.max(), 1e-3))
        for e in p.edge_keys:
            lados.setdefault(e, []).append(i)
    pila = [i for i, f in enumerate(caras) if semillas[f].any()]
    vis = set(pila)
    while pila:
        for e in me.polygons[pila.pop()].edge_keys:
            for b in lados[e]:
                if b not in vis and sat[b] > u and zona[caras[b]].all():
                    vis.add(b)
                    pila.append(b)
    m = np.zeros(len(P), bool)
    m[[v for f in vis for v in caras[f]]] = True
    return m


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


rigidos = set()
# ---- los cuernos y el casco no se mezclan con brazos ni columna: CABEZA rigida, y el cuello en un tramo corto
x, y, z = P.T
hombro = W[:, [ix['arm.L'], ix['arm.R'], ix['spine']]].sum(1) > W[:, [ix['head'], ix['neck'], ix['jaw']]].sum(1)
hombro &= (abs(x) > .055) & (z < .402) & (y > -.33)
cab = np.maximum(ss(.352, .398, z), ss(.318, .345, z) * ss(-.325, -.355, y))
if COLT:
    hombro = W[:, [ix['arm.L'], ix['arm.R'], ix['spine']]].sum(1) > W[:, [ix['head'], ix['neck'], ix['jaw']]].sum(1)
    hombro &= (abs(x) > .075) & (z < .645) & (y > -.12)
    cab = np.maximum(ss(.60, .655, z), ss(.560, .580, z) * ss(-.100, -.128, y)) * (abs(x) < .165)
cab[hombro] = 0
if MAX:
    casco = dorado(z > .985, (z > .625) & (y > -.20) & ~((abs(x) > .125) & (z < .72)))
    cab = np.maximum(ss(.655, .715, z) * (abs(x) < .11) * (1 - ss(.06, .11, y)), ((y > .10) & (z > .70) & (abs(x) < .14)) | ((z > .745) & (abs(x) < .14)) | (z > .785) | casco)
    cab = np.maximum(cab, ss(-.112, -.135, y) * (z > .632) * (abs(x) < .13))
    hombro = (cab == 0) & (z > .5)
    print('[phar_rig] casco %d vertices, x %.3f, z %.3f' % (casco.sum(), abs(x[casco]).max(), z[casco].min()))
    for s, l in ((1, 'L'), (-1, 'R')):
        zona = (x * s > .20) & (y < .10) & (z > .29) & (z < .63)
        alto = np.where(zona & (x * s > .25) & (y < .05), z, 0)
        braz = dorado(alto > alto.max() - .004, zona)
        print('[phar_rig] brazalete %s: %d vertices, punta %s, caja %s %s' % (l, braz.sum(), P[alto.argmax()].round(3), P[braz].min(0).round(3), P[braz].max(0).round(3)))
        W[braz] = 0
        W[braz, ix['forearm.' + l]] = 1
        for i in np.where(braz)[0]:
            rigidos.add(int(i))
if DARK:
    cab = ss(-.305, -.355, y) * (z > .325) * (abs(x) < .13)
    cab[(y < -.30) & (z > .447)] = 1                         # los cuernos, rigidos
    cab[(y < -.32) & (z > .43)] = 1
    hombro = np.zeros(len(P), bool)
for i in cuerpo:
    if cab[i] > 0:
        W[i] *= (1 - cab[i]) / max(W[i].sum(), 1e-9)
        W[i, ix['head']] += cab[i]
    elif hombro[i]:
        W[i, [ix['head'], ix['neck'], ix['jaw']]] = 0
# ---- mandibula: angulo por debajo de la comisura (y -.355, z .440), entre los dos labios
BY, BZ = (-.108, .777) if MAX else (-.085, .652) if COLT else (-.355, .440)
ang = np.degrees(np.arctan2(BZ - z, -(y - BY)))          # 0 = hacia el morro, 90 = hacia abajo
mand = ss(22, 34, ang) * (1 - ss(58, 112, ang)) * ss(0, .03, np.hypot(z - BZ, y - BY)) * (z > (.56 if COLT else .325))
if MAX:                                                     # hocico largo: el corte sigue la curva de los labios, entre los colmillos
    r = np.hypot(z - BZ, y - BY)
    corte = np.interp(r, [.05, .11, .18, .22], [32, 29.5, 23.2, 22.2])
    mand = ss(corte - 1.5, corte + 1.5, ang) * (1 - ss(75, 125, ang)) * ss(0, .03, r) * (z > .60)
    mand[(abs(x) > .078) & (y > -.105)] = 0                 # las carrilleras del casco
mand[(y > BY + .055) | hombro | (abs(x) > .15)] = 0


if DARK:                                                    # entre los dientes de arriba y los de abajo; detras de la comisura, las placas
    ang = np.degrees(np.arctan2(.376 - z, -(y + .395)))
    mand = np.where(y < -.395, ss(22, 26, ang), (z < .384) * ss(-.345, -.39, y))
    mand[(y >= -.395) & (y < -.352) & (z < .384) & (abs(x) > .043)] = 1
    mand[z < .28] = 0


def a_mandibula(i, k):
    t = W[i, ix['head']] * k
    W[i, ix['head']] -= t
    W[i, ix['jaw']] += t


for i in cuerpo:
    W[i, ix['head']] += W[i, ix['jaw']]
    W[i, ix['jaw']] = 0
    a_mandibula(i, mand[i])

# ---- piezas sueltas: enteras a un hueso
kd = KDTree(len(cuerpo))
for i in cuerpo:
    kd.insert(P[i], i)
kd.balance()
for k in piezas[1:]:
    q = P[k]
    c = q.mean(0)
    W[k] = 0
    if DARK and c[1] < -.355 and c[2] > .30:
        dentro = abs(c[0]) < .03 and c[2] < .374 and c[1] < -.40
        if len(k) > 70 and dentro:                           # lengua
            W[k, ix['jaw']] = ss(-.392, -.415, q[:, 1])
            W[k, ix['head']] = 1 - W[k, ix['jaw']]
        elif dentro:                                         # colmillos: con la mandibula los de abajo
            W[k, ix['jaw' if math.degrees(math.atan2(.376 - c[2], -(c[1] + .395))) > 24 else 'head']] = 1
        else:                                                # el boton de la carrillera; lo demas, cabeza
            W[k, ix['jaw' if c[2] < .375 else 'head']] = 1
    elif MAX:
        if len(k) > 100:                                     # la lengua: con la mandibula, el fondo quieto
            f = ss(-.10, -.17, q[:, 1])
            W[k, ix['jaw']] = f
            W[k, ix['head']] = 1 - f
        else:                                                # ojos
            W[k, ix['head']] = 1
    elif COLT and (len(k) > 150 or c[2] > .70):                   # casco (aqui es una pieza aparte) y sus pinchos
        W[k, ix['head']] = 1
    elif not COLT and not DARK and len(k) > 100 and abs(c[0]) < .03 and c[2] < .45:         # lengua y suelo de la boca: con la mandibula, el fondo quieto
        f = ss(-.325, -.375, q[:, 1])
        W[k, ix['jaw']] = f
        W[k, ix['head']] = 1 - f
    elif (c[1] < -.10 and .59 < c[2] < .68 and abs(c[0]) < .08) if COLT else (not DARK and c[1] < -.30 and c[2] < .435 and c[2] > .34):            # dientes: la punta dice de que labio cuelgan
        alto = q[q[:, 2] > np.median(q[:, 2])]
        bajo = q[q[:, 2] <= np.median(q[:, 2])]
        W[k, ix['head' if np.ptp(alto[:, 0]) + np.ptp(alto[:, 1]) > np.ptp(bajo[:, 0]) + np.ptp(bajo[:, 1]) else 'jaw']] = 1
    elif c[2] > .40 and not COLT and not DARK:                                            # ojos
        W[k, ix['head']] = 1
    else:                                                       # pinchos y rodilleras: el hueso de donde se apoyan
        cerca = sorted((kd.find(P[i])[2], kd.find(P[i])[1]) for i in k)[:max(4, len(k) // 3)]
        s = sum(W[j] for _, j in cerca)
        if c[0] == 0 or abs(c[0]) < .02:
            s[[ix[n] for n in nombres if n[-2:] in ('.L', '.R')]] = 0
        W[k] = s / s.sum()

if DARK:                                                    # el peto se queda en el pecho cuando el cuello se mueve
    for k in piezas:
        zz = P[k][:, 2] if len(k) > 1000 else np.full(len(k), P[k][:, 2].mean())
        t = W[k, ix['neck']] * (1 - ss(.285, .335, zz))
        W[k, ix['neck']] -= t
        W[k, ix['spine']] += t
# ---- suavizado (menos la cabeza) y simetria
fijo = (W[:, ix['head']] + W[:, ix['jaw']]) > .98
for _ in range(4):
    N = W.copy()
    for i in cuerpo:
        if not fijo[i] and i not in rigidos:
            N[i] = .5 * W[i] + .5 * np.mean([W[j] for j in vecinos[i]], 0)
    W = N
W[W < .02] = 0
espejo = [ix[n[:-1] + ('R' if n.endswith('.L') else 'L')] if n[-2:] in ('.L', '.R') else ix[n] for n in nombres]
kd = KDTree(len(P))
for i, p in enumerate(P):
    kd.insert(p, i)
kd.balance()
par = [kd.find(Vector((-p[0], p[1], p[2])))[1] for p in P]
W = (W + W[par][:, espejo]) / 2
# como mucho 4 huesos por vertice (lo que exporta el glb)
orden = np.argsort(W, 1)[:, :-4]
np.put_along_axis(W, orden, 0, 1)
W /= W.sum(1, keepdims=True)

for g in list(ob.vertex_groups):
    ob.vertex_groups.remove(g)
for j, n in enumerate(nombres):
    g = ob.vertex_groups.new(name=n)
    for i in np.nonzero(W[:, j])[0]:
        g.add([int(i)], float(W[i, j]), 'REPLACE')
ob.parent = arm
mod = ob.modifiers.new('rig', 'ARMATURE')
mod.object = arm
print('[phar_rig]', {n: int((W[:, j] > .5).sum()) for n, j in ix.items()})
bpy.ops.wm.save_as_mainfile(filepath=sal)
