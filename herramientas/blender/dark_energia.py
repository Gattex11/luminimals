"""(LIGHTDROG OSCURO) Traza la energia azul que fluye sobre la malla final y la escribe en su .rayos.json.

Dos corrientes, una por lado: nacen en el ojo y fluyen hacia atras por el craneo, por detras del cuerno, el
cuello y lo alto del costado hasta media espalda. Las anclas electricas de la cabeza se agrandan con ella
(dark_cfg).

Uso: blender --background dark_rig.blend --python dark_energia.py -- <lightdrog_dark.rayos.json>
"""
import bpy, sys, os, json
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dark_cfg as CFG

ruta = sys.argv[sys.argv.index('--') + 1]
ob = max((x for x in bpy.data.objects if x.type == 'MESH'), key=lambda x: len(x.data.vertices))
me = ob.data
V = [ob.matrix_world @ v.co for v in me.vertices]

# color de la textura en cada vertice (los ojos son azules)
img = max((i for i in bpy.data.images if i.size[0] > 0), key=lambda i: i.size[0])
W, H = img.size
px = img.pixels[:]
uvl = me.uv_layers.active.data
col = {}
for poly in me.polygons:
    for li in poly.loop_indices:
        u, v = uvl[li].uv
        k = (min(int(v % 1 * H), H - 1) * W + min(int(u % 1 * W), W - 1)) * 4
        col.setdefault(me.loops[li].vertex_index, (px[k], px[k + 1], px[k + 2]))


def r3(p):
    return [round(p.x, 3), round(p.y, 3), round(p.z, 3)]


# ENERGIA QUE FLUYE (sustituye a las llamas): por cada lado, del ojo hacia atras por el craneo, por detras
# del cuerno, el cuello y lo alto del costado hasta media espalda (rayos.gd, "_flujos")
def techo(y0, x0, zmax=9.0, margen=0.03):
    """El punto mas alto de la piel cerca de (x0, y0), algo por encima"""
    s = [q for q in V if abs(q.y - y0) < 0.02 and abs(q.x - x0) < 0.035 and q.z < zmax]
    t = max(s, key=lambda q: q.z)
    return Vector((t.x, t.y, t.z + margen))


def costado(y0, sx, z0=0.55, z1=0.78):
    """Lo alto del costado (el lado de las costillas) a la altura y0, algo por fuera"""
    s = [q for q in V if abs(q.y - y0) < 0.02 and z0 < q.z < z1 and q.x * sx > 0]
    t = max(s, key=lambda q: q.x * sx)
    return Vector((t.x + 0.04 * sx, t.y, t.z + 0.02))


flujos = []
for sx in (1, -1):
    ojo = [V[i] for i, (r, g, b) in col.items() if b > r + 0.08 and b > g and V[i].z > 0.5 and V[i].y < -0.7
           and V[i].x * sx > 0.02]
    c = sum(ojo, Vector()) / len(ojo)
    ey = min(q.y for q in ojo)
    pts = [("head", Vector((c.x, ey - 0.004, c.z))),
           ("head", techo(ey + 0.07, c.x + 0.02 * sx, zmax=c.z + 0.12)),
           ("head", techo(ey + 0.17, c.x + 0.05 * sx, zmax=c.z + 0.16)),
           ("neck", costado(-0.6, sx, 0.6, 0.85)),
           ("spine", costado(-0.47, sx)),
           ("spine", costado(-0.33, sx)),
           ("spine", costado(-0.19, sx)),
           ("hips", costado(-0.05, sx))]
    # el tramo del cuerpo, suavizado (el hueso del hombro sobresale y haria zigzag)
    for _ in range(3):
        nuevo = [p for _h, p in pts]
        for i in range(3, len(pts) - 1):
            nuevo[i] = pts[i - 1][1] * 0.25 + pts[i][1] * 0.5 + pts[i + 1][1] * 0.25
        pts = [(h, nuevo[i]) for i, (h, _p) in enumerate(pts)]
    flujos.append({"puntos": [[h, *r3(p)] for h, p in pts], "ancho": 0.08})

d = json.load(open(ruta, encoding="utf-8"))
escalar = float(d.get("_cabeza_escala", 1.0)) != CFG.ESCALA_CABEZA     # solo una vez
anclas = []
for a in d["_anclas"]:
    if a[4] == "fuego":
        continue
    if escalar and a[0] in ("head", "jaw"):
        a[1:4] = r3(CFG.cab((a[1], a[2], a[3])))
    anclas.append(a)
d["_cabeza_escala"] = CFG.ESCALA_CABEZA
d["_anclas"] = anclas                    # sin llamas
d.pop("_fuego", None)
d["_flujos"] = flujos
json.dump(d, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for f in flujos:
    print("[flujo]", f["puntos"])
