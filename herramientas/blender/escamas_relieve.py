"""ESCAMAS REALISTAS CON RELIEVE para una criatura: en vez de dibujar lineas oscuras (parecian hechas
con rotulador) se modela la ALTURA de cada escama en 3D y se hornea:
  - albedo: el color de siempre sin las lineas pintadas + sombra SUAVE en los surcos (oclusion),
    tono distinto por escama, punta algo mas clara, motas finas, vientre mas claro
  - mapa de NORMALES (espacio tangente, convencion OpenGL): la luz real dibuja las escamas
Escamas = Voronoi 3D simetrico (|x|): grandes en lomo y costados, pequenas en cabeza, patas y punta
de la cola, y algun TUBERCULO grande y abombado salpicado por el lomo. Solo en la piel verde.

Uso: blender --background <rig.blend> --python escamas_relieve.py -- [png_albedo] [png_normales]
Guarda el .blend con las dos texturas empaquetadas y el mapa de normales conectado al material.
"""
import bpy, sys
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PNG_ALB = args[0] if args else None
PNG_NRM = args[1] if len(args) > 1 else None
FUERZA = 1.6                                    # exagera un poco el relieve (se lee mejor en el juego)
# AJUSTES por criatura: tamano de escama (x), fuerza del relieve, sombra del surco (1 = sin sombra) y
# cuanto se conserva de la textura ORIGINAL (0 = solo escamas nuevas). El Pup: intermedio, mas suave.
# 'suave' = estilo del Pup: linea FINA y clara entre escamas, casi sin relieve ni tuberculos
SUAVE = dict(cel=1.0, cel_peq=0.6, fuerza=0.3, ao=0.86, surco=0.09, tuberculos=False)
PERFIL = {'PerroDragon_F1': dict(cel=2.2, cel_peq=0.75, fuerza=0.6, ao=0.93, original=0.5, vientre_liso=True),
                    # FUERTES en el cuerpo y SUAVES (estilo Pup) en la cara
          'LightdrogColt': dict(cara_suave=True, nariz_perro=dict(ztop=0.480, zbot=0.414, ancho=0.050, yfrente=-1.0, fondo=0.030, fosa=(0.022, -0.997, 0.440), rf=0.0095)), 'LightdrogMax': dict(cara_suave=True, nariz=(0.08, 0.55))}

arm = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
ob = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
pf = PERFIL.get(ob.name, {})
FUERZA = pf.get('fuerza', FUERZA)
me = ob.data
def _alb(m):
    return m and m.node_tree and next((n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image
                                       and n.image.name.endswith('_albedo')), None)
# el material de la PIEL (el que lleva el albedo y no es de hueso ni de ojo)
mat = next(m for m in me.materials if _alb(m) and 'hueso' not in m.name and 'ojo' not in m.name)
nt = mat.node_tree
nodo = _alb(mat)
img = nodo.image
W, H = img.size
px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
print('[relieve] textura', img.name, W, H)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def blur(a, it=2):
    a = a.astype(np.float32)
    for _ in range(it):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5
    return a


# ---------------- 1. texel -> punto 3D y normal (solo la pieza mas grande = cuerpo)
me.calc_loop_triangles()
uvl = me.uv_layers.active.data
V = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
tris = np.array([t.vertices[:] for t in me.loop_triangles], dtype=np.int64)
tuv = np.array([[uvl[l].uv[:] for l in t.loops] for t in me.loop_triangles], dtype=np.float32)
par = np.arange(len(V))


def raiz(i):
    while par[i] != i:
        par[i] = par[par[i]]; i = par[i]
    return i


for a, b, c in tris:
    ra = raiz(a)
    for j in (b, c):
        rj = raiz(j)
        if rj != ra:
            par[rj] = ra
pieza = np.array([raiz(t[0]) for t in tris])
cuerpo = np.bincount(pieza).argmax()
# CUERNOS (son parte de la malla del cuerpo): desde la punta de cada uno, todo lo que queda a menos de un
# largo de cuerno por la superficie (y por encima del craneo) no lleva escamas
import heapq
CUERNOS = {'LightdrogColt': (0.34, 0.56, -0.85, -0.3)}          # largo, z minima, y min/max de la punta
saliente = np.zeros(len(V), np.float32)          # 1 = cuerno
if ob.name in CUERNOS:
    LARGO, ZMIN, Y0, Y1 = CUERNOS[ob.name]
    vec_ = [[] for _ in range(len(V))]
    for e in me.edges:
        a_, b_ = e.vertices
        d_ = float(np.linalg.norm(V[a_] - V[b_])); vec_[a_].append((b_, d_)); vec_[b_].append((a_, d_))
    for lado in (1, -1):
        cand = np.nonzero((V[:, 0] * lado > 0.03) & (V[:, 1] > Y0) & (V[:, 1] < Y1))[0]
        punta = int(cand[np.argmax(V[cand, 2])])
        dist = {punta: 0.0}; hq = [(0.0, punta)]
        while hq:
            d_, i_ = heapq.heappop(hq)
            if d_ > dist.get(i_, 9) or d_ > LARGO + 0.05:
                continue
            for j_, w_ in vec_[i_]:
                if d_ + w_ < dist.get(j_, 9):
                    dist[j_] = d_ + w_; heapq.heappush(hq, (d_ + w_, j_))
        for i_, d_ in dist.items():
            if V[i_, 2] >= ZMIN:
                saliente[i_] = max(saliente[i_], float(1 - ss(LARGO - 0.03, LARGO + 0.03, d_)))
    print('[relieve] vertices de cuerno:', int((saliente > 0.5).sum()))
sal_tx = np.zeros((H, W), np.float32)
# normales suaves por vertice (la cupula de cada escama se apoya en la superficie suave)
VN = np.array([v.normal[:] for v in me.vertices], dtype=np.float32)
pos = np.zeros((H, W, 3), np.float32)
nor = np.zeros((H, W, 3), np.float32)
isla = -np.ones((H, W), np.int32)                # que triangulo (para no derivar a traves de costuras)
cov = np.zeros((H, W), bool)
for k in np.nonzero(pieza == cuerpo)[0]:
    uv = tuv[k] * np.array([W, H], np.float32)
    x0, y0 = np.floor(uv.min(0)).astype(int) - 1
    x1, y1 = np.ceil(uv.max(0)).astype(int) + 1
    x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W - 1), min(y1, H - 1)
    if x1 < x0 or y1 < y0:
        continue
    gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
    a, b, c = uv
    d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
    if abs(d) < 1e-9:
        continue
    l1 = ((b[0] - gx) * (c[1] - gy) - (c[0] - gx) * (b[1] - gy)) / d
    l2 = ((c[0] - gx) * (a[1] - gy) - (a[0] - gx) * (c[1] - gy)) / d
    l3 = 1 - l1 - l2
    m = (l1 >= -0.01) & (l2 >= -0.01) & (l3 >= -0.01)
    if not m.any():
        continue
    P = V[tris[k]]; Nn = VN[tris[k]]
    p3 = l1[m, None] * P[0] + l2[m, None] * P[1] + l3[m, None] * P[2]
    n3 = l1[m, None] * Nn[0] + l2[m, None] * Nn[1] + l3[m, None] * Nn[2]
    yy, xx = gy[m].astype(int), gx[m].astype(int)
    pos[yy, xx] = p3; nor[yy, xx] = n3; cov[yy, xx] = True
    s3 = saliente[tris[k]]
    sal_tx[yy, xx] = np.maximum(sal_tx[yy, xx], l1[m] * s3[0] + l2[m] * s3[1] + l3[m] * s3[2])
nor /= np.maximum(np.linalg.norm(nor, axis=-1, keepdims=True), 1e-6)
# rellenar unos texels alrededor de las costuras de UV (que el filtrado no muestre bordes)
cv = cov.copy()
for _ in range(6):
    acc = np.zeros_like(pos); accn = np.zeros_like(nor); cn = np.zeros((H, W), np.float32)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        mk = np.roll(cv, (dy, dx), (0, 1))
        acc += np.roll(pos, (dy, dx), (0, 1)) * mk[..., None]
        accn += np.roll(nor, (dy, dx), (0, 1)) * mk[..., None]; cn += mk
    nu = ~cv & (cn > 0)
    pos[nu] = acc[nu] / cn[nu][:, None]; nor[nu] = accn[nu] / cn[nu][:, None]; cv |= nu
print('[relieve] texels del cuerpo:', int(cov.sum()))

# ---------------- 2. mascara de PIEL (verde) y color base SIN las lineas pintadas
rgb = px[..., :3].copy()
r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
lum = 0.3 * r + 0.59 * g + 0.11 * b
nariz = np.zeros((H, W), bool)
if pf.get('nariz'):
    # NARIZ (gris oscura en la punta del hocico): lisa, sin escamas ni grietas
    dy_, z0_ = pf['nariz']
    sat_ = (rgb.max(-1) - rgb.min(-1)) / np.maximum(rgb.max(-1), 1e-3)
    nariz = cv & (pos[..., 1] < V[:, 1].min() + dy_) & (pos[..., 2] > z0_) & (sat_ < 0.16) & (rgb.max(-1) < 0.40)
    nariz = blur(nariz, 3) > 0.35                    # cierra huecos (las grietas)
    nariz &= cv & (pos[..., 1] < V[:, 1].min() + dy_) & (pos[..., 2] > z0_)
    mf = nariz.astype(np.float32)
    liso = rgb * mf[..., None]
    for _ in range(40):                              # media solo con texels de nariz: borra las grietas
        num = blur(liso, 1); den = blur(mf, 1)
        liso = np.where(nariz[..., None], num / np.maximum(den, 1e-4)[..., None], 0)
    rgb[nariz] = liso[nariz] * 0.85 + rgb[nariz] * 0.15
    px[..., :3] = rgb
    print('[relieve] texels de nariz alisados:', int(nariz.sum()))
piel = cv & (sal_tx < 0.5) & (g >= r * 0.95) & (g >= b * 0.8) & (lum < 0.80) & ~((r > 0.35) & (r > 1.5 * g))
piel = (blur(piel, 2) > 0.5) & ~(blur(nariz, 2) > 0.05)   # cierra los huecos; la nariz fuera
wsk = np.clip(blur(piel, 3) * 1.4 - 0.2, 0, 1)
wsk *= 1 - sal_tx                                  # se desvanece al subir el cuerno
wsk[~cv] = 0
# lineas: mas oscuras que su entorno -> se borran rellenando desde alrededor
ent = blur(lum, 6)
linea = piel & ((ent - lum) > 0.025)
for _ in range(2):
    linea = linea | (np.roll(linea, 1, 0) | np.roll(linea, -1, 0) | np.roll(linea, 1, 1) | np.roll(linea, -1, 1)) & piel
base = rgb.copy()
base[linea] = blur(rgb, 6)[linea]
for _ in range(60):
    m_ = (np.roll(base, 1, 0) + np.roll(base, -1, 0) + np.roll(base, 1, 1) + np.roll(base, -1, 1)) / 4
    base[linea] = m_[linea]
base = base * (1 - wsk[..., None] * 0.6) + blur(base, 3) * (wsk[..., None] * 0.6)   # sin restos
print('[relieve] texels de linea borrados:', int(linea.sum()))


# ---------------- 3. Voronoi 3D simetrico
def hash3(c):
    c = c.astype(np.int64)
    n = (c[..., 0] * 73856093) ^ (c[..., 1] * 19349663) ^ (c[..., 2] * 83492791)
    n = (n ^ (n >> 13)) * 1274126177
    return ((n ^ (n >> 16)) & 0xffff) / 65535.0


def worley(Q, cell):
    q = Q / cell
    bse = np.floor(q)
    F1 = np.full(q.shape[:-1], 9.0, np.float32); F2 = F1.copy(); ID = np.zeros(q.shape[:-1], np.float32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                c = bse + np.array([dx, dy, dz])
                j = np.stack([hash3(c), hash3(c + 17), hash3(c + 43)], -1) * 0.8 + 0.1
                d = np.linalg.norm(q - (c + j), axis=-1).astype(np.float32)
                hid = hash3(c + 91).astype(np.float32)
                m1 = d < F1
                F2 = np.where(m1, F1, np.minimum(F2, d)); ID = np.where(m1, hid, ID); F1 = np.where(m1, d, F1)
    return F1, F2, ID


ys_, xs_ = np.nonzero(wsk > 0.01)
Q = pos[ys_, xs_].copy()
Q[:, 0] = np.abs(Q[:, 0])                         # simetrico
N = nor[ys_, xs_]
ymin, ymax = V[:, 1].min(), V[:, 1].max()
largo = ymax - ymin
zmax = V[:, 2].max()
cabeza = ss(ymin + 0.30 * largo, ymin + 0.20 * largo, Q[:, 1])
patas = ss(0.40 * zmax + 0.02, 0.25 * zmax, Q[:, 2])
cola = ss(ymin + 0.70 * largo, ymin + 0.95 * largo, Q[:, 1])
peq = np.clip(np.maximum(np.maximum(cabeza, patas), cola), 0, 1)
vientre = ss(-0.15, -0.65, N[:, 2])
lomo = ss(0.25, 0.75, N[:, 2]) * (1 - cabeza)
CEL = 0.020 * largo * pf.get('cel', 1.0)
f1a, f2a, ida = worley(Q, CEL)
PEQ = pf.get('cel_peq', 0.55)
f1b, f2b, idb = worley(Q, CEL * PEQ)
f1t, f2t, idt = worley(Q, CEL * 2.6)              # tuberculos (pocos)
f1m, _, idm = worley(Q, CEL * 0.22)               # motas finas
# cada escama: borde redondeado (0 en el surco) y cupula
ea, eb = f2a - f1a, f2b - f1b
SUR = pf.get('surco', 0.20)                       # ancho del surco
cara = ss(ymin + 0.26 * largo, ymin + 0.18 * largo, Q[:, 1]) if pf.get('cara_suave') else np.zeros(len(Q))
SUR = SUR * (1 - cara) + SUAVE['surco'] * cara       # en la cara: linea fina
bord_a, bord_b = ss(0.0, SUR, ea), ss(0.0, SUR, eb)
domo_a = 1 - np.clip(f1a / 0.9, 0, 1) ** 2
domo_b = 1 - np.clip(f1b / 0.9, 0, 1) ** 2
cel_m = CEL * (1 - peq) + CEL * PEQ * peq
borde = bord_a * (1 - peq) + bord_b * peq
domo = domo_a * (1 - peq) + domo_b * peq
idv = ida * (1 - peq) + idb * peq
# altura en metros: el surco se hunde, la escama abomba; el vientre mas liso
alto = cel_m * (0.11 * borde + 0.06 * domo * borde + 0.025 * (idv - 0.5) * borde) * (1 - 0.55 * vientre)
tub = (idt > 0.78) * ss(0.42, 0.0, f1t) * lomo * (1 - peq) * float(pf.get('tuberculos', True))
tub = tub * (1 - cara)
alto = alto * (1 - tub) + CEL * 2.6 * 0.10 * tub * (0.6 + 0.4 * domo)
alto = alto * (1 - cara * (1 - SUAVE['fuerza'] / FUERZA))      # cara: casi sin relieve
# ---------------- 4. albedo: oclusion SUAVE en los surcos, tono por escama, punta clara, motas
AO0 = pf.get('ao', 0.80)
AO0 = AO0 * (1 - cara) + SUAVE['ao'] * cara
ao = AO0 + (1 - AO0) * borde * (1 - tub) + (1 - AO0) * tub
ao = 1 - (1 - ao) * (1 - 0.6 * vientre)
tono = 1 + 0.08 * (idv - 0.5) + 0.06 * (domo - 0.5) * borde + 0.10 * tub * (domo - 0.3) + 0.035 * (idm - 0.5)
B0 = base[ys_, xs_]
nuevo = B0 * (ao * tono)[:, None]
# el fondo del surco algo mas frio y saturado; las cupulas algo mas calidas (como piel de reptil)
surco = 1 - borde
nuevo = nuevo + (np.array([-0.010, 0.004, 0.012]) * surco[:, None]) + (np.array([0.012, 0.010, -0.006]) * (domo * borde)[:, None])
nuevo = nuevo * (1 + 0.10 * vientre)[:, None]
np_ = pf.get('nariz_perro')
if np_:
    # NARIZ DE PERRO (como la del Pup y el Max), pintada + relieve:
    #  - almohadilla de cuero abombada, algo cuadrada (superelipse), mas clara arriba y oscura abajo
    #  - dos ORIFICIOS en forma de coma (la punta exterior baja hacia fuera)
    #  - SURCO central (filtrum) de los orificios al labio
    #  - textura de cuero en guijarros pequenos (Voronoi fino)
    #  - borde integrado: anillo oscuro y sombra suave sobre las escamas de alrededor
    P_ = pos[ys_, xs_]
    # SILUETA de nariz de perro vista de frente: ancha y recta arriba, los lados bajan curvandose hasta
    # una PUNTA abajo en el centro (donde nace el surco hacia el labio). Poco fondo hacia arriba del hocico.
    zt_, zb_ = np_['ztop'], np_['zbot']
    t_ = np.clip((P_[:, 2] - zb_) / (zt_ - zb_), 0, 1)                 # 0 punta de abajo .. 1 borde de arriba
    hw = np_['ancho'] * np.clip(t_ / 0.62, 0.06, 1.0) ** 0.8          # semiancho: arriba ancho y RECTO, abajo en V
    a_ = np.abs(P_[:, 0]) / np.maximum(hw, 1e-4)
    b_ = np.abs((P_[:, 2] - (zt_ + zb_) / 2) / ((zt_ - zb_) / 2))
    c_y = np.clip((P_[:, 1] - np_['yfrente']) / np_['fondo'], 0, None)    # cuanto se mete hacia atras (arriba)
    d_ = (a_ ** 6 + b_ ** 10 + c_y ** 4) ** (1 / 6)     # bordes rectos, esquinas de arriba poco redondeadas
    c_ = np.array([0.0, np_['yfrente'], (zt_ + zb_) / 2]); r_ = np.array([np_['ancho'], np_['fondo'], (zt_ - zb_) / 2])
    kn = 1 - ss(0.86, 1.0, d_)
    sombra = (1 - ss(1.0, 1.22, d_)) * (1 - kn)              # justo fuera: sombra de contacto
    domo_n = np.clip(1 - d_ ** 2, 0, 1)
    vz = np.clip((P_[:, 2] - c_[2]) / r_[2], -1, 1)        # -1 abajo .. 1 arriba
    # ORIFICIOS como los del Max: rendija en diagonal (de arriba-dentro a abajo-fuera), estrecha arriba y
    # ANCHA abajo-fuera, en la mitad de abajo de la almohadilla y cerca del borde
    fz = np.array(np_['fosa']); rf = np_['rf']
    dx_, dz_ = np.abs(P_[:, 0]) - fz[0], P_[:, 2] - fz[2]
    # forma pintada por el usuario: GOTA/COMA con la parte ancha y redonda abajo-dentro (junto al surco)
    # y la punta que sube hacia fuera, con la rendija curvada (el centro mas bajo que las puntas)
    ang = np.radians(34)
    ex = dx_ * np.cos(ang) + dz_ * np.sin(ang); ez = -dx_ * np.sin(ang) + dz_ * np.cos(ang)
    L_n = rf * 1.75
    ez = ez - 0.30 * ex ** 2 / L_n                          # curvatura: los extremos suben
    hwid = rf * (0.30 + 0.80 * np.clip(-ex / L_n * 0.5 + 0.5, 0, 1))   # ancha dentro, punta fuera
    frente = ss(fz[1] + 0.022, fz[1] + 0.004, P_[:, 1])     # solo en la cara de delante
    df = np.sqrt((ex / L_n) ** 2 + (ez / hwid) ** 2)
    kf = (1 - ss(0.55, 1.0, df)) * kn * frente
    halo = (1 - ss(0.9, 1.9, df)) * (1 - kf) * kn * frente        # sombra suave alrededor (como el Max)
    labio_f = (1 - ss(0.0, 0.22, df - 1.0)) * (1 - kf) * kn * frente * (ez > 0)      # canto de arriba: brilla
    # SURCO central de arriba a abajo (mas marcado abajo, hacia el labio)
    ksur = (1 - ss(0.0012, 0.0050, np.abs(P_[:, 0]))) * kn * (0.35 + 0.65 * ss(zt_, zb_, P_[:, 2]))
    # dos LOBULOS abombados a cada lado del surco, encima de los orificios
    lob = np.exp(-(((np.abs(P_[:, 0]) - 0.45 * np_['ancho']) / (0.45 * np_['ancho'])) ** 2
                   + ((P_[:, 2] - (c_[2] + 0.004)) / (0.42 * (zt_ - zb_))) ** 2)) * kn
    # color: cuero liso gris azulado (como el Max), mas claro arriba y en los lobulos, oscuro en el canto
    gris = np.array([0.255, 0.265, 0.295])
    tono_n = 0.72 + 0.30 * (vz * 0.5 + 0.5) + 0.18 * domo_n + 0.12 * lob
    col_n = gris[None, :] * tono_n[:, None]
    col_n = col_n * (1 - 0.30 * ksur)[:, None] * (1 + 0.10 * labio_f)[:, None]
    col_n = col_n * (1 - 0.85 * kf)[:, None] * (1 - 0.30 * halo)[:, None]
    borde_n = ss(0.72, 0.97, d_) * kn
    col_n = col_n * (1 - 0.22 * borde_n)[:, None]
    nuevo = nuevo * (1 - kn)[:, None] + col_n * kn[:, None]
    nuevo = nuevo * (1 - 0.28 * sombra)[:, None]
    # relieve: cupula + lobulos - orificios - surco; fuera, las escamas se aplanan al acercarse
    alto_n = 0.006 * domo_n ** 0.7 + 0.0022 * lob - 0.011 * kf - 0.0015 * halo + 0.0008 * labio_f - 0.0024 * ksur
    alto = alto * (1 - kn) * (1 - 0.6 * sombra) + kn * alto_n
    print('[relieve] nariz de perro: texels', int((kn > 0.5).sum()), ' orificios', int((kf > 0.5).sum()), ' surco', int((ksur > 0.5).sum()))
w = wsk[ys_, xs_]
if pf.get('vientre_liso'):
    w = w * (1 - vientre)                          # barriga lisa, como el dibujo original
out = base.copy()
out[ys_, xs_] = B0 * (1 - w[:, None]) + nuevo * w[:, None]
ORI = pf.get('original', 0.0)
if ORI > 0:                                        # intermedio: algo del dibujo original por debajo
    out[ys_, xs_] = out[ys_, xs_] * (1 - ORI * w[:, None]) + rgb[ys_, xs_] * (ORI * w[:, None])
res = px.copy(); res[..., :3] = np.clip(out, 0, 1)
img.pixels.foreach_set(res.ravel())
img.pack()

# ---------------- 5. mapa de normales desde la altura (pendiente REAL en el mundo, por texel)
hmap = np.zeros((H, W), np.float32); hmap[ys_, xs_] = alto * w
valido = cv


def pendiente(eje):
    hp, hm = np.roll(hmap, -1, eje), np.roll(hmap, 1, eje)
    pp, pm = np.roll(pos, -1, eje), np.roll(pos, 1, eje)
    vp, vm = np.roll(valido, -1, eje), np.roll(valido, 1, eje)
    lp = np.linalg.norm(pp - pos, axis=-1); lm = np.linalg.norm(pos - pm, axis=-1)
    med = np.median(lp[valido & vp]) + 1e-9
    okp = vp & (lp < med * 4); okm = vm & (lm < med * 4)      # no derivar a traves de costuras
    num = np.where(okp, hp, hmap) - np.where(okm, hm, hmap)
    den = np.where(okp, lp, 0) + np.where(okm, lm, 0)
    return np.where(den > 0, num / np.maximum(den, 1e-9), 0.0)


su = pendiente(1)                                   # a lo largo de u (columnas)
sv = pendiente(0)                                   # a lo largo de v (filas: la fila 0 es v = 0)
nt_ = np.stack([-su * FUERZA, -sv * FUERZA, np.ones_like(su)], -1)
nt_ /= np.linalg.norm(nt_, axis=-1, keepdims=True)
nimg_px = np.ones((H, W, 4), np.float32)
nimg_px[..., :3] = nt_ * 0.5 + 0.5
nombre = ob.name + '_normales'
nimg = bpy.data.images.get(nombre) or bpy.data.images.new(nombre, W, H, alpha=False)
nimg.colorspace_settings.name = 'Non-Color'
nimg.pixels.foreach_set(nimg_px.ravel())
nimg.pack()
# material: imagen -> Normal Map -> Principled
bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
nmap = next((n for n in nt.nodes if n.type == 'NORMAL_MAP'), None) or nt.nodes.new('ShaderNodeNormalMap')
tn = next((n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image == nimg), None) or nt.nodes.new('ShaderNodeTexImage')
tn.image = nimg
nmap.uv_map = me.uv_layers.active.name
nt.links.new(tn.outputs['Color'], nmap.inputs['Color'])
nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
nmap.inputs['Strength'].default_value = 1.0
for p_, im_ in ((PNG_ALB, img), (PNG_NRM, nimg)):
    if p_:
        cp = im_.copy(); cp.filepath_raw = p_; cp.file_format = 'PNG'; cp.save(); bpy.data.images.remove(cp)
bpy.ops.wm.save_mainfile()
print('[relieve] listo: texels con escamas', len(ys_), ' altura max %.4f m' % float(alto.max()))
