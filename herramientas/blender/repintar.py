"""REPINTA el albedo del dino desde cero, limpio y SIMETRICO POR CONSTRUCCION.

Cada texel se pinta con una funcion de su punto 3D usando |x|, asi los dos
lados salen identicos sin copiar nada:
  - piel: lomo verde oscuro -> panza verde-amarillo claro (segun la normal),
          raya del lomo algo mas oscura y un grano muy suave (estilo portatil)
  - venas: la mascara de la textura de emision (ya simetrica) en cian claro
  - hueso: pinchos/cuernos/dientes/garras sueltos con degradado base->punta;
           el hueso fusionado al cuerpo solo donde lo es en los DOS lados
  - ojos pixelados y boca (rojos y su contorno oscuro): se conservan

Uso: blender --background <archivo.blend> --python repintar.py -- <textura_original.blend>
  (la textura original de Tripo sirve solo para saber donde hay hueso)
"""
import bpy, sys, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

ORIG_BLEND = sys.argv[sys.argv.index('--') + 1]

# ---------------------------------------------------------------- paleta ----
LOMO = np.array([0.24, 0.44, 0.15])      # verde del lomo
FLANCO = np.array([0.36, 0.58, 0.22])    # verde de los costados
PANZA = np.array([0.66, 0.74, 0.42])     # panza / garganta
RAYA = np.array([0.18, 0.34, 0.12])      # raya oscura del lomo
VENA = np.array([0.55, 0.95, 1.00])      # venas electricas (albedo)
HUESO = np.array([0.86, 0.79, 0.62])     # pinchos, cuernos, dientes, garras
BULTO_MIN = 0.30                         # cuanto debe sobresalir un pincho fusionado
UNA_BULTO = 0.22
GRANO = 0.05                             # variacion de brillo de la piel

ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.type == 'ARMATURE')
# AJUSTES POR CRIATURA: la malla puede traer ob['repintar_cfg'] = {NOMBRE: valor} que
# sustituye cualquier constante de este script (por defecto, los valores del dino).
_CFG = {k: (list(v) if hasattr(v, '__len__') and not isinstance(v, str) else v)
        for k, v in dict(ob.get('repintar_cfg', {})).items()}


def _aplicar_cfg():
    g = globals()
    for k, v in _CFG.items():
        if k in g:
            g[k] = np.array(v, dtype=float) if isinstance(g[k], np.ndarray) else (tuple(v) if isinstance(v, list) else v)


_aplicar_cfg()
me = ob.data
me.calc_loop_triangles()
uvl = me.uv_layers.active.data
V = [v.co.copy() for v in me.vertices]
N = [v.normal.copy() for v in me.vertices]
tris = [(t.vertices[:], [uvl[l].uv.copy() for l in t.loops]) for t in me.loop_triangles]
MAT_TRI = [t.material_index for t in me.loop_triangles]
OJO_MAT = [m.name for m in me.materials].index('dino_ojo') if 'dino_ojo' in [m.name for m in me.materials] else -1

# piezas sueltas
par = list(range(len(V)))
def raiz(i):
    while par[i] != i:
        par[i] = par[par[i]]; i = par[i]
    return i
for vi, _ in tris:
    a = raiz(vi[0])
    for j in vi[1:]:
        b = raiz(j)
        if a != b:
            par[b] = a
isla = [raiz(vi[0]) for vi, _ in tris]
islas = {}
for ti, r in enumerate(isla):
    islas.setdefault(r, []).append(ti)
CUERPO = max(islas, key=lambda r: len(islas[r]))

# cuanto SOBRESALE cada vertice respecto a sus vecinos (pinchos fusionados al cuerpo)
vec = [[] for _ in V]
for e in me.edges:
    i, j = e.vertices
    vec[i].append(j); vec[j].append(i)
BULTO = []
for i, v in enumerate(V):
    if not vec[i]:
        BULTO.append(0.0); continue
    m = sum((V[j] for j in vec[i]), Vector()) / len(vec[i])
    lado = sum((V[j] - v).length for j in vec[i]) / len(vec[i])
    BULTO.append(max(0.0, (v - m).dot(N[i])) / max(lado, 1e-5))
bvh_cuerpo = BVHTree.FromPolygons(V, [tris[ti][0] for ti in islas[CUERPO]])
bvh_todo = BVHTree.FromPolygons(V, [t[0] for t in tris])

nodes = ob.active_material.node_tree.nodes
alb = next(n.image for n in nodes if n.type == 'TEX_IMAGE' and n.image.name.endswith('albedo'))
emi = next(n.image for n in nodes if n.type == 'TEX_IMAGE' and n.image.name.endswith('emision'))
RES = 2048           # resolucion del albedo final (mas detalle donde la UV de Tripo esta estirada)
if alb.size[0] != RES:
    alb.scale(RES, RES)
W, H = alb.size
cur = np.array(alb.pixels[:], dtype=np.float32).reshape(H, W, 4)
ew, eh = emi.size
em = np.array(emi.pixels[:], dtype=np.float32).reshape(eh, ew, 4)
# mascara de venas suavizada (la emision es de 512 px: sin esto el borde sale pixelado)
_m = em[..., :3].max(-1)
EMI_COL = em[..., :3][_m > 0.5].mean(0) if (_m > 0.5).any() else np.array([0.3, 0.9, 1.0])
for _ in range(3):                                   # 3 pasadas de caja ~ gaussiana
    _m = (np.roll(_m, 1, 0) + _m + np.roll(_m, -1, 0)) / 3
    _m = (np.roll(_m, 1, 1) + _m + np.roll(_m, -1, 1)) / 3
EM_MASK = _m[..., None].repeat(4, -1)
MASCARA_VENA = np.zeros((H, W), np.float32)          # para regenerar la emision a 1024

# textura ORIGINAL de Tripo (solo para saber donde hay hueso)
with bpy.data.libraries.load(ORIG_BLEND) as (src, dst):
    dst.images = [n for n in src.images if n.endswith('albedo')]
orig_img = dst.images[0]
if orig_img.size[0] != W:
    orig_img.scale(W, H)
orig = np.array(orig_img.pixels[:], dtype=np.float32).reshape(H, W, 4)


def sample(px, uv):
    h, w = px.shape[:2]
    x, y = uv[0] * w - 0.5, uv[1] * h - 0.5
    x0, y0 = math.floor(x), math.floor(y)
    fx, fy = x - x0, y - y0
    c = 0
    for dx, dy, wt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        c = c + wt * px[(y0 + dy) % h, (x0 + dx) % w]
    return c


def es_hueso(q):
    return q[0] >= q[1] >= q[2] and q[0] - q[2] > 0.06 and q[1] > 0.75 * q[0] and q[0] > 0.25


def es_rojo(q):
    return q[0] > 0.35 and q[0] > 1.8 * q[1]


# --- conservar ojos y boca: lo rojo y lo oscuro pegado a lo rojo (pupila, contorno)
rojo = np.array([[es_rojo(cur[y, x]) for x in range(W)] for y in range(H)])
cerca = rojo.copy()
for _ in range(14):     # las celdas del pixel art de los ojos son de 10 px
    cerca = cerca | np.roll(cerca, 1, 0) | np.roll(cerca, -1, 0) | np.roll(cerca, 1, 1) | np.roll(cerca, -1, 1)
r_, g_, b_ = cur[..., 0], cur[..., 1], cur[..., 2]
verde_piel = (g_ > r_ * 1.08) & (g_ > b_ * 1.15) & (g_ > 0.2)
# alrededor de ojos y boca se conserva todo lo que NO sea piel verde
# (pupila, contorno negro, encias, garganta, base de los dientes)
conservar = rojo.copy()   # (los ojos se pintan por codigo; se conserva solo el rojo de la boca)


# --- grano suave (ruido de valor 3D, simetrico porque usa |x|)
def _h(ix, iy, iz):
    n = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791)
    n = (n ^ (n >> 13)) * 1274126177
    return ((n ^ (n >> 16)) & 0xffff) / 65535.0


def ruido(p, f):
    x, y, z = abs(p.x) * f, p.y * f, p.z * f
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    sx, sy, sz = (t * t * (3 - 2 * t) for t in (fx, fy, fz))
    acc = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                wgt = (sx if dx else 1 - sx) * (sy if dy else 1 - sy) * (sz if dz else 1 - sz)
                acc += wgt * _h(ix + dx, iy + dy, iz + dz)
    return acc


def ss(a, b, t):
    t = min(max((t - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def piel(p, n):
    panza = ss(-0.05, -0.65, n.z) * (1 - ss(PIEL_LOMO_Z[0], PIEL_LOMO_Z[1], p.z))   # mira hacia abajo y no es el lomo
    garganta = ss(-0.2, -0.75, n.y) * ss(0.25, -0.35, n.z) * ss(PIEL_GARGANTA_Y[0], PIEL_GARGANTA_Y[1], p.y)
    panza = max(panza, 0.8 * garganta)
    lomo = ss(0.15, 0.85, n.z)
    c = FLANCO * (1 - lomo) + LOMO * lomo
    c = c * (1 - panza) + PANZA * panza
    raya = ss(0.06, 0.0, abs(p.x)) * ss(0.6, 0.9, n.z)           # raya oscura central del lomo
    c = c * (1 - 0.5 * raya) + RAYA * 0.5 * raya
    g = 1 + GRANO * (2 * (0.65 * ruido(p, 7) + 0.35 * ruido(p, 19)) - 1)
    return np.clip(c * g, 0, 1)


# --- tono de cada pieza suelta: hueso o no (por su color original)
pieza_hueso = {}
OJOS = {}
OJOS_PLANOS = []     # (centro, eje, arriba, lado, radio) para pintar el ojo sobre la piel
CUENCA_R = 1.5        # radio (en radios del globo) de la zona que se alisa
CUENCA_IT = 40
PLANO = True         # ojos PINTADOS en la piel (sin globo), estilo Invizimals
SUAV_IT = 6           # suavizado LOCAL (pocos anillos de vecinos)
CRECER_IT = 2         # anillos maximos que crece un pincho hacia su base
GARRA_L = 0.055       # largo de la garra (desde la punta del dedo)
SOMBRA_0, SOMBRA_1 = 0.017, 0.021   # cuanto de hundido para pintar sombra
LUZ_0, LUZ_1 = 0.030, 0.042
DISP_BASE = 0.045    # a partir de cuanto sobresalir un vertice cuenta como pincho
ALTO_MIN = 0.035     # una pieza suelta que sobresale menos que esto se pinta como piel
n_planas = 0
MIRA = 0.45          # 0 = mirada original de Tripo, 1 = totalmente al frente
PIE_Z = 0.12         # por debajo: patas (grupos de hueso de las garras)
COLA_PUNTA_Y = 1.0   # por detras: punta de la cola
PATA_Z = 0.15        # por debajo: las garras se pintan por geometria
PIEL_LOMO_Z = (0.55, 0.85)       # altura donde la panza deja paso al lomo
PIEL_GARGANTA_Y = (-0.45, -0.75) # zona de garganta
OJOS_ISLAS = True    # piezas sueltas rojas = globos oculares (False si los ojos ya se quitaron)
_aplicar_cfg()
for r, ts in islas.items():
    if r == CUERPO:
        continue
    cols = []
    for ti in ts:
        for u in tris[ti][1]:
            cols.append(orig[int(u.y * H) % H, int(u.x * W) % W, :3])
    med = np.median(cols, 0)
    # toda pieza suelta es hueso (pincho, diente, garra, cuerno) salvo que sea roja (ojo/lengua);
    # Tripo pinto algunos pinchos grises/sucios y no deben quedarse asi
    pieza_hueso[r] = not (es_rojo(med) and OJOS_ISLAS)
    # piezas casi planas pegadas al cuerpo (escamas): piel, no hueso (si no parecen manchas)
    alto = max(bvh_cuerpo.find_nearest(V[i])[3] for ti in ts for i in tris[ti][0])
    _xs = [V[i].x for ti in ts for i in tris[ti][0]]
    central = abs((min(_xs) + max(_xs)) / 2) < 0.02     # fila central de pinchos: siempre hueso
    if pieza_hueso[r] and alto < ALTO_MIN and not central:
        pieza_hueso[r] = False
        n_planas += 1
    if es_rojo(med) and OJOS_ISLAS:
        # GLOBO OCULAR: centro y eje (hacia donde estaba pintado el iris en el original)
        pts = [V[i] for ti in ts for i in tris[ti][0]]
        # centro REAL de la esfera (ajuste por minimos cuadrados): el globo es un casquete
        P_ = np.array([q[:] for q in pts])
        sol = np.linalg.lstsq(np.c_[2 * P_, np.ones(len(P_))], (P_ ** 2).sum(1), rcond=None)[0]
        c = Vector(sol[:3].tolist())
        ax = Vector()
        for ti in ts:
            for i, u in zip(tris[ti][0], tris[ti][1]):
                q = orig[int(u.y * H) % H, int(u.x * W) % W]
                ax += (V[i] - c).normalized() * max(0.0, float(q[0] - q[1]) - 0.2)
        ax.normalize()
        rad = float(math.sqrt(max(sol[3] + c.dot(c), 1e-8)))
        up0 = (Vector((0, 0, 1)) - ax * ax.z).normalized()
        OJOS_PLANOS.append((c, ax.copy(), up0, up0.cross(ax), rad))
        # que mire mas hacia delante (-Y), manteniendo su lado
        ax = (ax * (1 - MIRA) + Vector((0, -1, 0)) * MIRA).normalized()
        up = Vector((0, 0, 1)) - ax * ax.z
        up.normalize()
        lado = up.cross(ax)
        OJOS[r] = (c, ax, up, lado)

# --- mascara de hueso fusionado por vertice: hueso en la textura original (mayoria de
#     sus esquinas UV) y que sobresalga; las garras: punta cerca del suelo
votos = [[0, 0] for _ in V]
for ti in islas[CUERPO]:
    vi, uvs = tris[ti]
    for i, u in zip(vi, uvs):
        votos[i][0] += es_hueso(orig[int(u.y * H) % H, int(u.x * W) % W])
        votos[i][1] += 1
es_h = [bool(votos[i][1] and votos[i][0] / votos[i][1] >= 0.5) for i in range(len(V))]
# grupos conectados de vertices hueso: se pintan ENTEROS si tienen alguna punta que
# sobresale (cuerno, garra, pincho fusionado); las placas planas sin punta -> piel
HV = [0.0] * len(V)
visto = set()
n_grupos = 0
for i0 in range(len(V)):
    if not es_h[i0] or i0 in visto:
        continue
    pila, grupo = [i0], []
    visto.add(i0)
    while pila:
        i = pila.pop()
        grupo.append(i)
        for j in vec[i]:
            if es_h[j] and j not in visto:
                visto.add(j)
                pila.append(j)
    punta = max(BULTO[i] for i in grupo)
    pie = min(V[i].z for i in grupo) < PIE_Z or max(V[i].y for i in grupo) > COLA_PUNTA_Y   # patas y punta de la cola
    if (pie and len(grupo) >= 3 and punta > 0.25) or (len(grupo) >= 6 and punta > 0.45):
        n_grupos += 1
        for i in grupo:
            HV[i] = 1.0
for i, v in enumerate(V):
    if False:   # (regla geometrica de garras retirada: con la malla simetrica bastan los grupos)
        HV[i] = 1.0
print('[repintar] grupos de hueso fusionado:', n_grupos)

# --- cuanto sobresale cada vertice respecto al cuerpo SUAVIZADO (pinchos fusionados enteros)
P0 = np.array([v[:] for v in V])
Ps = P0.copy()
for _ in range(SUAV_IT):
    Pn = Ps.copy()
    for i in range(len(V)):
        if vec[i]:
            Pn[i] = Ps[vec[i]].mean(0)
    Ps = Ps * 0.4 + Pn * 0.6
DISP = np.array([float(np.dot(P0[i] - Ps[i], N[i][:])) for i in range(len(V))])
# relieve para PINTAR (sombras en pliegues / luz en crestas): suavizado algo mayor
Pr = P0.copy()
for _ in range(14):
    Pn = Pr.copy()
    for i in range(len(V)):
        if vec[i]:
            Pn[i] = Pr[vec[i]].mean(0)
    Pr = Pr * 0.4 + Pn * 0.6
RELIEVE = np.array([float(np.dot(P0[i] - Pr[i], N[i][:])) for i in range(len(V))])
RELIEVE -= np.median(RELIEVE)          # 0 = superficie media
print('[repintar] relieve p5/p50/p95:', np.round(np.percentile(RELIEVE, [5, 50, 95]), 4))


def relieve(vi, l1, l2, l3):
    r_ = RELIEVE[vi[0]] * l1 + RELIEVE[vi[1]] * l2 + RELIEVE[vi[2]] * l3
    sombra = ss(SOMBRA_0, SOMBRA_1, -r_)      # pliegue: tono oscuro con borde marcado
    luz = ss(LUZ_0, LUZ_1, r_)                # cresta: tono algo mas claro
    # sombra verde saturada (no gris): baja mas el rojo y el azul que el verde
    return (1 - sombra * np.array([0.42, 0.30, 0.50])) * (1 + 0.16 * luz)
print('[repintar] sobresale p50/p90/p99:', np.round(np.percentile(DISP, [50, 90, 99]), 4))
# crecer cada grupo de hueso por los vecinos que tambien sobresalen (hasta la base del pincho)
for _ in range(CRECER_IT):
    nuevo = False
    for i in range(len(V)):
        umbral = 9.0 if V[i].z < PATA_Z else DISP_BASE            # (las garras van por su propia regla geometrica)
        if HV[i] == 0.0 and DISP[i] > umbral and any(HV[j] for j in vec[i]):
            HV[i] = 1.0
            nuevo = True
    if not nuevo:
        break
for i, v in enumerate(V):
    if v.z < PATA_Z:
        HV[i] = 0.0                    # patas: las garras se pintan por geometria (abajo)
print('[repintar] vertices hueso fusionado:', int(sum(HV)))

# --- GARRAS: los dedos salen en abanico desde el tobillo; la punta de cada dedo es garra
arm = ob.parent
PATAS = []
for bn in ('foot.L', 'foot.R', 'hand.L', 'hand.R'):
    b_ = arm.data.bones.get(bn)
    if not b_:
        continue
    A = Vector((b_.head_local.x, b_.head_local.y, 0))
    fwd = Vector((b_.tail_local.x - b_.head_local.x, b_.tail_local.y - b_.head_local.y, 0)).normalized()
    cerca = [Vector((v.x, v.y, 0)) for v in V if v.z < 0.12 and (Vector((v.x, v.y, 0)) - A).length < 0.3]
    lado = Vector((-fwd.y, fwd.x, 0))
    NS = 36                                          # sectores de 10 grados alrededor del tobillo
    dm = [0.0] * NS
    for q in cerca:
        r_ = q - A
        if r_.dot(fwd) <= 0:
            continue
        k_ = int((math.atan2(r_.dot(lado), r_.dot(fwd)) + math.pi) / (2 * math.pi) * NS) % NS
        dm[k_] = max(dm[k_], r_.length)
    dm = [max(dm[(k_ - 1) % NS], dm[k_], dm[(k_ + 1) % NS]) for k_ in range(NS)]
    PATAS.append((A, fwd, lado, dm))
print('[repintar] patas:', len(PATAS))


def es_garra(p):
    if p.z > 0.11:
        return 0.0
    q = Vector((p.x, p.y, 0))
    for A, fwd, lado, dm in PATAS:
        r_ = q - A
        d = r_.length
        if d < 0.3 and r_.dot(fwd) > 0:
            NS = len(dm)
            k_ = int((math.atan2(r_.dot(lado), r_.dot(fwd)) + math.pi) / (2 * math.pi) * NS) % NS
            if dm[k_] <= 0:
                return 0.0
            return ss(dm[k_] - GARRA_L - 0.008, dm[k_] - GARRA_L + 0.008, d)
    return 0.0

# ---------------------------------------------------------------- boca ----
BOCA_Y = -0.78        # el hocico empieza aqui (hacia -Y)
BOCA_Z0, BOCA_Z1 = 0.42, 0.86
BOCA_EJE_Z = 0.68     # altura del eje de la boca abierta
BOCA_RAYO = 0.40      # distancia maxima del rayo para considerarlo interior
BOCA_X = 0.24         # media anchura de la zona de la boca
BOCA_FONDO = (-1.18, -0.80)          # labios -> garganta (y)
BOCA_INT = (-0.84, 0.45, 0.80, 0.20) # y_max, z_min, z_max, |x| max del interior conservado
BOCA_NZ_MAX = 9.0     # el rayo solo cuenta en caras que miren menos hacia arriba que esto
ENCIA = np.array([0.62, 0.22, 0.24])
GARGANTA = np.array([0.16, 0.04, 0.05])
LENGUA = np.array([0.80, 0.36, 0.38])


def color_boca(p, n):
    fondo = ss(BOCA_FONDO[0], BOCA_FONDO[1], p.y)                    # 0 delante (labios) -> 1 al fondo (garganta)
    col = ENCIA * (1 - fondo) + GARGANTA * fondo
    if n.z > 0.45 and p.z < BOCA_EJE_Z - 0.04:       # suelo de la boca = lengua
        lz = ss(0.45, 0.85, n.z)
        surco = 1 - 0.25 * ss(0.035, 0.0, abs(p.x))   # surco central suave
        leng = LENGUA * surco * (1 - 0.65 * fondo) + GARGANTA * 0.65 * fondo
        col = col * (1 - lz) + leng * lz
    return col


# ---------------------------------------------------------------- ojos ----
IRIS = [np.array([1.00, 0.82, 0.30]), np.array([0.95, 0.58, 0.15]), np.array([0.66, 0.34, 0.08])]
PUPILA = np.array([0.04, 0.03, 0.03])
BORDE = np.array([0.20, 0.12, 0.06])
CELDAS = 0            # pixeles gordos a lo ancho del iris
R_IRIS = 0.95         # radio angular del iris (rad)
R_PUP = 0.40          # radio angular de la pupila redonda (rad)


OJO_RX, OJO_RY = 1.00, 0.86       # forma del ojo pintado (en radios del globo original)
OJO_ESCALA = 1.45
OJO_PLIEGUE = 0.80                 # cuanto debe mirar la cara hacia el eje del ojo para que haya ojo
                  # 1 = el ojo llena justo la abertura de los parpados
PUP_ADELANTE = 0.20                # la pupila se desplaza hacia delante (mirada al frente)


# --- ojo estilo Invizimals: almendra inclinada, delineado grueso arriba con "ala"
#     en la esquina trasera, colores planos, pupila pequena mirando al frente
CUENCA_DEL = 0.86    # recorte de la elipse por el lado del hocico
CEJA_T = 0.026        # altura del corte de la ceja en el centro del ojo
CEJA_INCL = 14.0     # la ceja baja hacia el hocico (grados)
OJO_GOTA = True
OJO_PIX = 0.0        # tamano del pixel del ojo (0 = suave)
PERF_RX, PERF_RY = 0.105, 0.090   # zona donde se busca el borde de la ceja
PERF_N = 0.86        # la ceja empieza donde la cara deja de mirar en la direccion del ojo
GOTA_RXB = 0.098     # radio hacia atras (redondo)
GOTA_RXF = 0.100     # largo hacia el hocico (punta)
GOTA_RY = 0.064      # media altura
GOTA_SUBE = 0.012    # la punta delantera sube un poco
CUENCA_N = 0.86      # cuanto debe mirar la cara en la direccion del ojo para ser ojo
CUENCA_RX, CUENCA_RY = 0.085, 0.070   # limite exterior (por si la cuenca se abre)
OJO_H = 0.046        # media altura de la elipse
OJO_TOPE = 0.014     # altura del corte recto de arriba (en el centro)
OJO_BAJA = 0.002
OJO_L = 0.062        # media longitud de la almendra (unidades del objeto)
OJO_HU = 0.026       # altura del parpado superior
OJO_HL = 0.030       # altura del parpado inferior
OJO_INCL = 18.0      # grados: la esquina trasera mas alta (mirada con caracter)
OJO_ADEL = 0.008     # el ojo se desplaza un poco hacia el hocico
LINEA_SUP = 0.008    # grosor del delineado superior
LINEA_INF = 0.0035   # grosor del delineado inferior
ALA = 0.020          # cuanto se alarga el delineado por detras
IRIS_R = 0.038       # radio del iris
PUP_R = 0.028        # radio de la pupila
MIRADA = 0.014       # desplazamiento del iris hacia delante
C_BLANCO = np.array([1.00, 0.84, 0.30])   # todo el ojo ambar (nada de blanco humano)   # fondo claro calido
C_IRIS = np.array([1.00, 0.55, 0.06])     # ambar
C_ARO = np.array([0.62, 0.24, 0.04])      # aro fino del iris
C_LINEA = np.array([0.05, 0.04, 0.04])
C_OJO = np.array([0.96, 0.95, 0.90])      # fondo del ojo BLANCO (calido)
C_PUPILA = np.array([0.02, 0.02, 0.02])
C_HALO = np.array([0.72, 0.80, 0.46])     # zona clara alrededor (verde-amarillo claro)
HALO = 0.006         # ancho de la zona clara
ARO = 0.011          # grosor del aro del iris
C_CEJA = np.array([0.10, 0.19, 0.07])     # ceja: verde muy oscuro
CEJA_H = 0.024
_aplicar_cfg()


def ojo_plano(p, n):
    """ojo de reptil estilo Invizimals: elipse cortada arriba por una linea recta que
    baja hacia el hocico (la ceja esculpida la 'aprieta'), borde de abajo redondo,
    linea gruesa arriba / fina abajo, todo en colores planos. Sin pestanas."""
    for c, ax, up, lado, rad, _rm in OJOS_PLANOS:
        d = p - c
        if abs(d.dot(ax)) > rad * 1.6 or n.dot(ax) < 0.25:
            continue
        f = 1.0 if Vector((0, -1, 0)).dot(lado) > 0 else -1.0
        s_, t_ = d.dot(lado) * f - OJO_ADEL, d.dot(up) - OJO_BAJA     # s>0 = hacia el hocico
        if OJO_PIX > 0:                         # rejilla de pixeles gordos (estilo portatil)
            s_ = (math.floor(s_ / OJO_PIX) + 0.5) * OJO_PIX
            t_ = (math.floor(t_ / OJO_PIX) + 0.5) * OJO_PIX
        if abs(s_) > CUENCA_RX + 0.03 or abs(t_) > CUENCA_RY + 0.03:
            continue
        # FORMA = la cuenca: termina donde la cara gira (ceja, pomulo, esquinas)
        # FORMA = la cuenca: termina donde la cara gira (ceja, pomulo, esquinas)
        rm_ = PERFIL[OJOS_PLANOS.index((c, ax, up, lado, rad, _rm))] if PERFIL else None
        if OJO_GOTA:
            # GOTA: redonda por detras, afilada hacia el hocico (s>0)
            tc = GOTA_SUBE * max(s_, 0.0) / GOTA_RXF
            if s_ <= 0:
                q = s_ / GOTA_RXB
                h = GOTA_RY * math.sqrt(max(0.0, 1 - q * q)) if q > -1 else -1.0
            else:
                q = s_ / GOTA_RXF
                h = GOTA_RY * (1 - q * q) ** 1.0 if q < 1 else -1.0
            dist = abs(t_ - tc) - h if h >= 0 else 0.02 + abs(t_)
            dist = dist * 0.85
            # ARRIBA manda la geometria: el ojo sube hasta donde la ceja esculpida lo corta
            if rm_:
                tt = (math.atan2(t_, s_) + math.pi) / (2 * math.pi) * PERFIL_NB
                k0 = int(tt) % PERFIL_NB
                fr = tt - int(tt)
                lim = rm_[k0] * (1 - fr) + rm_[(k0 + 1) % PERFIL_NB] * fr
                # peso suave: solo arriba y hacia atras; se funde con la gota sin escalones
                w = ss(GOTA_RXF * 0.75, GOTA_RXF * 0.15, s_) * ss(-0.02, 0.025, t_)
                d_ceja = math.hypot(s_, t_) - lim + (1 - w) * 0.06
                k_ = 0.012                                          # union suave (smooth-min)
                hh = max(0.0, min(1.0, 0.5 + 0.5 * (d_ceja - dist) / k_))
                dist = d_ceja * (1 - hh) + dist * hh - k_ * hh * (1 - hh)
        elif rm_:
            tt = (math.atan2(t_, s_) + math.pi) / (2 * math.pi) * PERFIL_NB
            k0 = int(tt) % PERFIL_NB
            fr = tt - int(tt)
            lim = rm_[k0] * (1 - fr) + rm_[(k0 + 1) % PERFIL_NB] * fr
            dist = math.hypot(s_, t_) - lim                            # borde = curva suave de la cuenca
        else:
            nd = n.dot(ax)
            d_pl = (CUENCA_N - nd) * 0.10
            d_r = math.hypot(s_ / CUENCA_RX, t_ / CUENCA_RY) - 1.0
            dist = max(d_pl, d_r * 0.05)
        aa = 0.0002 if OJO_PIX > 0 else 0.0012   # pixeles con borde duro
        dentro = ss(aa, -aa, dist)
        # ZONA CLARA alrededor (como el Icelion): separa el ojo de la piel sin lineas
        halo = ss(HALO + 0.004, HALO - 0.004, dist) * (1.0 if t_ < OJO_TOPE + 0.004 else 0.0)
        if dentro <= 0 and halo <= 0:
            continue
        # ojo = mancha oscura; iris = aro de color; centro oscuro
        r_i = math.hypot(s_ - MIRADA, t_ + 0.004)
        col = C_OJO
        k = ss(IRIS_R + aa, IRIS_R - aa, r_i) * ss(IRIS_R - ARO - aa, IRIS_R - ARO + aa, r_i)
        col = col * (1 - k) + C_IRIS * k
        k = ss(PUP_R + aa, PUP_R - aa, r_i)
        col = col * (1 - k) + C_PUPILA * k
        if dentro < 1:
            col = col * dentro + C_HALO * (1 - dentro)
        return col, max(dentro, halo)
    return None, 0.0


def color_ojo(p, c, ax, up, lado):
    d = (p - c).normalized()
    if d.dot(ax) <= 0.05:
        return BORDE
    # proyeccion en el plano del ojo, en "radianes" desde el eje
    ang = math.acos(max(-1.0, min(1.0, d.dot(ax))))
    u, v = d.dot(lado), d.dot(up)
    k = ang / max(math.hypot(u, v), 1e-6)
    u, v = u * k, v * k
    if CELDAS:
        cel = 2 * R_IRIS / CELDAS                   # rejilla de pixeles gordos (opcional)
        u = (math.floor(u / cel) + 0.5) * cel
        v = (math.floor(v / cel) + 0.5) * cel
    rr = math.hypot(u, v)
    w = 0.045                                       # suavizado de los bordes (antialias)
    col = BORDE
    col = col * (1 - ss(R_IRIS + w, R_IRIS - w, rr)) + IRIS[2] * ss(R_IRIS + w, R_IRIS - w, rr)
    k = ss(R_IRIS * 0.84 + w, R_IRIS * 0.84 - w, rr)
    col = col * (1 - k) + IRIS[1] * k
    k = ss(R_IRIS * 0.62 + w, R_IRIS * 0.62 - w, rr)
    col = col * (1 - k) + IRIS[0] * k
    k = ss(R_PUP + w, R_PUP - w, rr)
    return col * (1 - k) + PUPILA * k


print('[repintar] piezas planas -> piel:', n_planas)

# --- interior de la boca POR VERTICE (bordes limpios): rojo/oscuro en Tripo o rayo que choca
def en_hocico(v):
    return v.y < BOCA_Y and BOCA_Z0 < v.z < BOCA_Z1 and abs(v.x) < BOCA_X
votos_b = [[0, 0] for _ in V]
for ti in islas[CUERPO]:
    vi, uvs = tris[ti]
    for i, u in zip(vi, uvs):
        q = orig[int(u.y * H) % H, int(u.x * W) % W]
        boca_col = (q[0] > q[1] * 1.25 and q[0] > 0.12) or max(q[:3]) < 0.12
        votos_b[i][0] += boca_col
        votos_b[i][1] += 1
BV = [0.0] * len(V)
for i, v in enumerate(V):
    if not en_hocico(v) or not votos_b[i][1]:
        continue
    col_ok = votos_b[i][0] / votos_b[i][1] >= 0.5
    hit = N[i].z < BOCA_NZ_MAX and bvh_todo.ray_cast(v + N[i] * 0.004, N[i], BOCA_RAYO)[0] is not None
    BV[i] = 1.0 if (col_ok or hit) else 0.0
for _ in range(2):                    # rellena huecos y quita sueltos
    nb = []
    for i in range(len(V)):
        if not vec[i] or not en_hocico(V[i]):
            nb.append(BV[i]); continue
        m = sum(BV[j] for j in vec[i]) / len(vec[i])
        nb.append(1.0 if m >= 0.6 else (0.0 if m <= 0.25 else BV[i]))
    BV = nb
print('[repintar] vertices interior boca:', int(sum(BV)))
if 'ojos_planos' in ob.keys():
    for e_ in ob['ojos_planos']:
        c_ = Vector(e_[0:3]); ax_ = Vector(e_[3:6]); rad_ = float(e_[6])
        up_ = (Vector((0, 0, 1)) - ax_ * ax_.z).normalized()
        OJOS_PLANOS.append((c_, ax_, up_, up_.cross(ax_), rad_, [float(x) for x in e_[7:]]))
    print('[repintar] ojos planos leidos:', len(OJOS_PLANOS))

# --- CONTORNO del ojo = la cuenca (donde la cara mira en la direccion del ojo), medido una vez
#     sobre la malla y guardado como curva suave por angulo: misma forma, borde limpio
PERFIL_NB = 96
PERFIL = []
for c, ax, up, lado, rad, _rm in OJOS_PLANOS:
    f = 1.0 if Vector((0, -1, 0)).dot(lado) > 0 else -1.0
    rmax = [0.0] * PERFIL_NB
    for ti in islas[CUERPO]:
        vi_, _u = tris[ti]
        P_ = [V[i] for i in vi_]
        if min((q - c).length for q in P_) > 0.13:
            continue
        N_ = [N[i] for i in vi_]
        for a_ in range(9):
            for b_ in range(9 - a_):
                l1_, l2_ = a_ / 8, b_ / 8
                l3_ = 1 - l1_ - l2_
                q = P_[0] * l1_ + P_[1] * l2_ + P_[2] * l3_
                nq = (N_[0] * l1_ + N_[1] * l2_ + N_[2] * l3_).normalized()
                d = q - c
                if abs(d.dot(ax)) > rad * 1.6 or nq.dot(ax) < PERF_N:
                    continue
                su, tu = d.dot(lado) * f - OJO_ADEL, d.dot(up) - OJO_BAJA
                if math.hypot(su / PERF_RX, tu / PERF_RY) > 1.0:
                    continue
                k = int((math.atan2(tu, su) + math.pi) / (2 * math.pi) * PERFIL_NB) % PERFIL_NB
                rmax[k] = max(rmax[k], math.hypot(su, tu))
    for _ in range(PERFIL_NB):                       # rellenar huecos
        if all(rmax):
            break
        rmax = [r_ if r_ else max(rmax[(k - 1) % PERFIL_NB], rmax[(k + 1) % PERFIL_NB]) for k, r_ in enumerate(rmax)]
    for _ in range(3):                               # suavizar
        rmax = [(rmax[(k - 1) % PERFIL_NB] + 2 * rmax[k] + rmax[(k + 1) % PERFIL_NB]) / 4 for k in range(PERFIL_NB)]
    PERFIL.append(rmax)
print('[repintar] perfil del ojo: r %.3f..%.3f' % (min(PERFIL[0]), max(PERFIL[0])) if PERFIL else '[repintar] sin perfil')
out = cur.copy()
out[..., :3] = FLANCO       # base limpia: ningun texel viejo de Tripo se cuela
hecho = np.zeros((H, W), bool)
cuenta = dict(piel=0, vena=0, hueso=0, conservado=0)
for ti, (vi, uvs) in enumerate(tris):
    if MAT_TRI[ti] == OJO_MAT:
        continue                      # el ojo se pinta en su propia textura (abajo)
    r = isla[ti]
    P = [V[i] for i in vi]
    Nn = [N[i] for i in vi]
    us = [u.x * W for u in uvs]; vs = [u.y * H for u in uvs]
    a, b, c = (Vector((u.x, u.y, 0)) for u in uvs)
    d = (b - a).cross(c - a).z
    if abs(d) < 1e-12:
        continue
    for ty in range(max(int(min(vs)) - 1, 0), min(int(max(vs)) + 2, H)):
        for tx in range(max(int(min(us)) - 1, 0), min(int(max(us)) + 2, W)):
            if hecho[ty, tx]:
                continue
            q = Vector(((tx + 0.5) / W, (ty + 0.5) / H, 0))
            l1 = (b - q).cross(c - q).z / d
            l2 = (c - q).cross(a - q).z / d
            l3 = 1 - l1 - l2
            if min(l1, l2, l3) < -0.02:
                continue
            hecho[ty, tx] = True
            p = P[0] * l1 + P[1] * l2 + P[2] * l3
            # dentro de la boca (hocico, por debajo de los ojos): se conserva lo que no es piel verde
            en_boca = p.y < BOCA_INT[0] and BOCA_INT[1] < p.z < BOCA_INT[2] and abs(p.x) < BOCA_INT[3] and not verde_piel[ty, tx]
            if r in OJOS:
                out[ty, tx, :3] = color_ojo(p, *OJOS[r])
                cuenta['conservado'] += 1
                continue
            n = (Nn[0] * l1 + Nn[1] * l2 + Nn[2] * l3).normalized()
            if PLANO and r == CUERPO and OJO_MAT < 0:   # con material propio el ojo NO se pinta en el cuerpo
                ce, a_e = None, 0.0
                if any((p - e_[0]).length < 0.14 for e_ in OJOS_PLANOS):
                    # SUPERMUESTREO 4x4: bordes limpios aunque el pixel sea grande
                    acc_c, acc_a = Vector((0, 0, 0)), 0.0
                    for sy in range(4):
                        for sx in range(4):
                            qs = Vector(((tx + (sx + 0.5) / 4) / W, (ty + (sy + 0.5) / 4) / H, 0))
                            m1 = (b - qs).cross(c - qs).z / d
                            m2 = (c - qs).cross(a - qs).z / d
                            m3 = 1 - m1 - m2
                            ps = P[0] * m1 + P[1] * m2 + P[2] * m3
                            ns = (Nn[0] * m1 + Nn[1] * m2 + Nn[2] * m3).normalized()
                            cs, as_ = ojo_plano(ps, ns)
                            if as_ > 0:
                                acc_c += Vector(cs.tolist()) * as_
                                acc_a += as_
                    a_e = acc_a / 16
                    if acc_a > 0:
                        ce = np.array((acc_c / acc_a)[:])
                if a_e > 0:
                    out[ty, tx, :3] = piel(p, n) * relieve(vi, l1, l2, l3) * (1 - a_e) + ce * a_e
                    cuenta['conservado'] += 1
                    continue
            # INTERIOR DE LA BOCA (por geometria): en el hocico y mirando hacia el eje de la boca
            if p.y < BOCA_Y and BOCA_Z0 < p.z < BOCA_Z1 and abs(p.x) < BOCA_X and (r == CUERPO or not pieza_hueso[r]):
                mb = BV[vi[0]] * l1 + BV[vi[1]] * l2 + BV[vi[2]] * l3 if r == CUERPO else (1.0 if p.z < BOCA_EJE_Z + 0.12 else 0.0)
                kb = ss(0.35, 0.65, mb)
                if kb > 0:
                    out[ty, tx, :3] = color_boca(p, n) * kb + piel(p, n) * (1 - kb)
                    cuenta['conservado'] += 1
                    continue
            if r != CUERPO and pieza_hueso[r]:
                # degradado base -> punta segun la altura sobre el cuerpo
                alt = bvh_cuerpo.find_nearest(p)[3]
                t = ss(0.0, 0.09, alt)
                out[ty, tx, :3] = HUESO * (0.84 + 0.14 * t)   # punta clara pero sin llegar a blanco/gris
                cuenta['hueso'] += 1
                continue
            if r == CUERPO:
                # hueso fusionado: mascara POR VERTICE interpolada -> borde limpio que sigue la forma
                mk = HV[vi[0]] * l1 + HV[vi[1]] * l2 + HV[vi[2]] * l3
                k = max(ss(0.35, 0.65, mk), es_garra(p))
                if k > 0:
                    col = piel(p, n) * (1 - k) + HUESO * 0.92 * k
                    out[ty, tx, :3] = col
                    cuenta['hueso'] += 1
                    continue
            col = piel(p, n) * relieve(vi, l1, l2, l3)
            # venas: mascara de la emision (ya simetrica)
            mv = ss(0.30, 0.42, float(sample(EM_MASK, (q.x, q.y))[0]))   # borde nitido pero suave
            MASCARA_VENA[ty, tx] = mv
            if mv > 0:
                col = col * (1 - mv) + VENA * mv
                cuenta['vena'] += 1
            else:
                cuenta['piel'] += 1
            out[ty, tx, :3] = col

# margen de 4 px alrededor de las islas (para los mipmaps)
for _ in range(4):
    acc = np.zeros_like(out); cnt = np.zeros((H, W, 1), np.float32)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        msk = np.roll(hecho, (dy, dx), (0, 1))
        acc += np.roll(out, (dy, dx), (0, 1)) * msk[..., None]
        cnt += msk[..., None]
    nuevo = ~hecho & (cnt[..., 0] > 0)
    out[nuevo] = acc[nuevo] / cnt[nuevo]
    hecho |= nuevo

alb.pixels = out.ravel()

# ---------------------------------------------------- textura propia del ojo ----
if OJO_MAT >= 0:
    oimg = bpy.data.images['dino_ojo']
    OW, OH = oimg.size
    op = np.zeros((OH, OW, 4), np.float32); op[..., 3] = 1
    op[..., :3] = FLANCO * 0.85               # fondo = piel (nunca negro)
    ohecho = np.zeros((OH, OW), bool)
    for ti, (vi, uvs) in enumerate(tris):
        if MAT_TRI[ti] != OJO_MAT:
            continue
        P = [V[i] for i in vi]; Nn = [N[i] for i in vi]
        us = [u.x * OW for u in uvs]; vs_ = [u.y * OH for u in uvs]
        a, b, c = (Vector((u.x, u.y, 0)) for u in uvs)
        d = (b - a).cross(c - a).z
        if abs(d) < 1e-12:
            continue
        for ty in range(max(int(min(vs_)) - 1, 0), min(int(max(vs_)) + 2, OH)):
            for tx in range(max(int(min(us)) - 1, 0), min(int(max(us)) + 2, OW)):
                if ohecho[ty, tx]:
                    continue
                q = Vector(((tx + 0.5) / OW, (ty + 0.5) / OH, 0))
                l1 = (b - q).cross(c - q).z / d
                l2 = (c - q).cross(a - q).z / d
                if min(l1, l2, 1 - l1 - l2) < -0.02:
                    continue
                ohecho[ty, tx] = True
                acc = np.zeros(3)
                for sy in range(2):
                    for sx in range(2):
                        qs = Vector(((tx + 0.25 + 0.5 * sx) / OW, (ty + 0.25 + 0.5 * sy) / OH, 0))
                        m1 = (b - qs).cross(c - qs).z / d
                        m2 = (c - qs).cross(a - qs).z / d
                        m3 = 1 - m1 - m2
                        ps = P[0] * m1 + P[1] * m2 + P[2] * m3
                        ns = (Nn[0] * m1 + Nn[1] * m2 + Nn[2] * m3).normalized()
                        base_ = piel(ps, ns) * relieve(vi, m1, m2, m3)
                        ce, ae = ojo_plano(ps, ns)
                        acc += base_ * (1 - ae) + (ce * ae if ae > 0 else 0)
                op[ty, tx, :3] = acc / 4
    # pasada CONSERVADORA: caras muy finas en la proyeccion (no cubren centros de pixel)
    for ti, (vi, uvs) in enumerate(tris):
        if MAT_TRI[ti] != OJO_MAT:
            continue
        P = [V[i] for i in vi]; Nn = [N[i] for i in vi]
        us = [u.x * OW for u in uvs]; vs_ = [u.y * OH for u in uvs]
        for ty in range(max(int(min(vs_)) - 1, 0), min(int(max(vs_)) + 2, OH)):
            for tx in range(max(int(min(us)) - 1, 0), min(int(max(us)) + 2, OW)):
                if ohecho[ty, tx]:
                    continue
                # punto del triangulo mas cercano al pixel (en UV) -> color de ese punto
                q = np.array([(tx + 0.5) / OW, (ty + 0.5) / OH])
                A_ = np.array([uvs[0].x, uvs[0].y]); B_ = np.array([uvs[1].x, uvs[1].y]); C_ = np.array([uvs[2].x, uvs[2].y])
                best = None
                for k1 in range(5):
                    for k2 in range(5 - k1):
                        w1, w2 = k1 / 4, k2 / 4
                        w3 = 1 - w1 - w2
                        pt = A_ * w1 + B_ * w2 + C_ * w3
                        dd = np.sum((pt - q) ** 2)
                        if best is None or dd < best[0]:
                            best = (dd, w1, w2, w3)
                if best[0] > (1.5 / OW) ** 2:
                    continue
                _, w1, w2, w3 = best
                ps = P[0] * w1 + P[1] * w2 + P[2] * w3
                ns = (Nn[0] * w1 + Nn[1] * w2 + Nn[2] * w3).normalized()
                ce, ae = ojo_plano(ps, ns)
                base_ = piel(ps, ns) * relieve(vi, w1, w2, w3)
                op[ty, tx, :3] = base_ * (1 - ae) + (ce * ae if ae > 0 else 0)
                ohecho[ty, tx] = True
    for _ in range(12):                                 # margen para los mipmaps
        acc = np.zeros_like(op); cnt = np.zeros((OH, OW, 1), np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            mk = np.roll(ohecho, (dy, dx), (0, 1))
            acc += np.roll(op, (dy, dx), (0, 1)) * mk[..., None]; cnt += mk[..., None]
        nuevo = ~ohecho & (cnt[..., 0] > 0)
        op[nuevo] = acc[nuevo] / cnt[nuevo]; ohecho |= nuevo
    oimg.pixels = op.ravel()
    oimg.pack()
    print('[repintar] textura del ojo pintada', OW, OH)

# --- emision regenerada a la resolucion del albedo con la misma mascara (brillo con borde limpio)
_hecho = hecho.copy()
_mv = MASCARA_VENA.copy()
for _ in range(4):
    acc = np.zeros_like(_mv); cnt = np.zeros_like(_mv)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        mk = np.roll(_hecho, (dy, dx), (0, 1))
        acc += np.roll(_mv, (dy, dx), (0, 1)) * mk; cnt += mk
    nuevo = ~_hecho & (cnt > 0)
    _mv[nuevo] = acc[nuevo] / cnt[nuevo]; _hecho |= nuevo
emi.scale(W, H)
ep = np.ones((H, W, 4), np.float32)
ep[..., :3] = _mv[..., None] * EMI_COL
emi.pixels = ep.ravel()
emi.pack()
alb.pack()
bpy.data.images.remove(orig_img)

# (los globos se quitan y la cuenca se rellena en ojos_planos.py, ANTES de pintar)
bpy.ops.wm.save_mainfile()
print('[repintar]', cuenta)
