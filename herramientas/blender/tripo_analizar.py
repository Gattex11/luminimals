"""Analiza la malla preparada: busca patas, columna, cabeza y cola, y renderiza
vistas lateral y superior para comprobarlo. Escribe un JSON con los puntos.
Uso: blender --background <copia.blend> --python tripo_analizar.py -- <salida_dir>
"""
import bpy, sys, os, json, math
from mathutils import Vector

out_dir = sys.argv[sys.argv.index('--') + 1]
ob = bpy.data.objects['DinoElectrico_F1']
vs = [v.co.copy() for v in ob.data.vertices]
H = max(v.z for v in vs)
ymin, ymax = min(v.y for v in vs), max(v.y for v in vs)

# --- perfil por rodajas a lo largo de Y: altura min/max y centro en X=0
slices = []
N = 40
for i in range(N):
    y0 = ymin + (ymax - ymin) * i / N
    y1 = ymin + (ymax - ymin) * (i + 1) / N
    pts = [v for v in vs if y0 <= v.y < y1 and abs(v.x) < 0.25]
    if pts:
        slices.append({'y': round((y0 + y1) / 2, 3), 'zmin': round(min(p.z for p in pts), 3),
                       'zmax': round(max(p.z for p in pts), 3), 'n': len(pts)})

# --- patas: vertices bajos, agrupados por lado (x) y delante/detras (y)
low = [v for v in vs if v.z < 0.30 * H]
legs = {}
for side, sx in (('L', 1), ('R', -1)):
    side_pts = [v for v in low if v.x * sx > 0.05]
    if not side_pts:
        continue
    ys = sorted(v.y for v in side_pts)
    # mayor hueco en Y separa pata delantera y trasera
    gap_i = max(range(len(ys) - 1), key=lambda i: ys[i + 1] - ys[i])
    split = (ys[gap_i] + ys[gap_i + 1]) / 2
    for part, sel in (('front', lambda v: v.y < split), ('back', lambda v: v.y >= split)):
        pts = [v for v in side_pts if sel(v)]
        c = sum(pts, Vector()) / len(pts)
        foot = min(pts, key=lambda v: v.z)
        toe = min(pts, key=lambda v: v.y)   # hacia delante = -Y
        legs[f'{part}.{side}'] = {'centro': [round(x, 3) for x in c], 'pie': [round(x, 3) for x in foot],
                                  'punta': [round(x, 3) for x in toe], 'n': len(pts), 'split': round(split, 3)}

# --- renders de comprobacion (lateral y superior, ortograficos)
scn = bpy.context.scene
scn.render.engine = 'BLENDER_WORKBENCH'
scn.display.shading.light = 'STUDIO'
scn.display.shading.color_type = 'TEXTURE'
scn.render.resolution_x, scn.render.resolution_y = 1000, 600
scn.render.film_transparent = False
cam_data = bpy.data.cameras.new("CamAnalisis")
cam_data.type = 'ORTHO'
cam_data.ortho_scale = 2.8
cam = bpy.data.objects.new("CamAnalisis", cam_data)
scn.collection.objects.link(cam)
scn.camera = cam
renders = {}
for name, loc, rot in (('lateral', (6, 0, 0.65), (math.radians(90), 0, math.radians(90))),
                       ('superior', (0, 0, 6), (0, 0, 0)),
                       ('frontal', (0, -6, 0.65), (math.radians(90), 0, 0))):
    cam.location = loc
    cam.rotation_euler = rot
    path = os.path.join(out_dir, f'tripo_{name}.png')
    scn.render.filepath = path
    bpy.ops.render.render(write_still=True)
    renders[name] = path
bpy.data.objects.remove(cam, do_unlink=True)

json.dump({'H': round(H, 3), 'ymin': round(ymin, 3), 'ymax': round(ymax, 3), 'slices': slices,
           'legs': legs, 'renders': renders}, open(os.path.join(out_dir, 'tripo_analisis.json'), 'w'), indent=1)
