"""Proporciones mas 'de bolsillo' para el dragon (va DESPUES del rig, usa sus pesos):
  - cabeza (y mandibula) mas grande, escalada desde la union con el cuello
  - cola mas corta (se comprime a lo largo)
  - patas mas gruesas (se ensanchan alrededor de su hueso)
Mueve tambien los huesos para que el rig siga encajando. Vuelve a apoyar en el suelo.

Uso: blender --background <archivo.blend> --python dragon_chibi.py -- [cabeza] [cola] [patas]
"""
import bpy, sys
import numpy as np
from mathutils import Vector

a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
K_CABEZA = float(a[0]) if len(a) > 0 else 1.22
K_COLA = float(a[1]) if len(a) > 1 else 0.82
K_PATA = float(a[2]) if len(a) > 2 else 1.15

arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm)
me = ob.data
B = arm.data.bones
PIV = B['head'].head_local.copy()          # union cuello-cabeza
Y0 = B['tail1'].head_local.y               # donde empieza la cola
PATAS = [n for n in B.keys() if n.split('.')[0] in ('thigh', 'shin', 'foot', 'arm', 'forearm', 'hand')]
COLA = [n for n in B.keys() if n.startswith('tail')]


def t_cabeza(p):
    return PIV + (p - PIV) * K_CABEZA


def t_cola(p):
    return Vector((p.x, Y0 + (p.y - Y0) * K_COLA, p.z)) if p.y > Y0 else p.copy()


def t_pata(p, bn):
    h, t = B[bn].head_local, B[bn].tail_local
    d = t - h
    s = max(0.0, min(1.0, (p - h).dot(d) / max(d.length_squared, 1e-9)))
    c = h + d * s
    return c + (p - c) * K_PATA


gi = {g.index: g.name for g in ob.vertex_groups}
nuevo = []
for v in me.vertices:
    p = v.co.copy()
    w = {gi[g.group]: g.weight for g in v.groups}
    tot = sum(w.values()) or 1.0
    acc = Vector()
    for n, wt in w.items():
        if n in ('head', 'jaw'):
            q = t_cabeza(p)
        elif n in COLA:
            q = t_cola(p)
        elif n in PATAS:
            q = t_pata(p, n)
        else:
            q = p
        acc += (q - p) * (wt / tot)
    nuevo.append(p + acc)
for v, p in zip(me.vertices, nuevo):
    v.co = p

# huesos
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
eb = arm.data.edit_bones
for b in eb:
    if b.name in ('head', 'jaw'):
        b.head, b.tail = t_cabeza(b.head), t_cabeza(b.tail)
    elif b.name in COLA:
        b.head, b.tail = t_cola(b.head), t_cola(b.tail)
bpy.ops.object.mode_set(mode='OBJECT')

# suelo
zmin = min(v.co.z for v in me.vertices)
if zmin < 0:
    for v in me.vertices:
        v.co.z -= zmin
    bpy.ops.object.mode_set(mode='EDIT')
    for b in arm.data.edit_bones:
        if b.name != 'root':
            b.head.z -= zmin; b.tail.z -= zmin
    bpy.ops.object.mode_set(mode='OBJECT')
me.update()
co = np.array([v.co[:] for v in me.vertices])
print('[chibi] bbox', co.min(0).round(3).tolist(), co.max(0).round(3).tolist(), 'suelo', round(zmin, 4))
bpy.ops.wm.save_mainfile()
