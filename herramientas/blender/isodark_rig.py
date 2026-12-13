"""(ISOPOD OSCURO) Esqueleto + pesos simetricos (sale de isodark_preparar.py).

Anatomia medida en la malla (Z arriba, mira a -Y, 1.25 m de largo, todo es UNA pieza):
  cabeza   y -0.62 .. -0.42: cuerno hacia delante (punta en y -0.62, z 0.33), ojo en z 0.31, boca de dientes
           debajo (y -0.55 .. -0.47, z 0.20-0.25)
  pinzas   un par de guadanas grandes: salen del cuerpo en y -0.30, se abren hasta |x| 0.30 en y -0.45 y la
           punta vuelve hacia dentro y delante (y -0.60, z 0.05); entre ellas, una garrita que pisa en y -0.47
  patas    5 pares de patas de gancho (pies en y -0.26 .. +0.31, |x| 0.17 .. 0.26)
  cuerpo   lomo a z ~0.36 delante y ~0.27 en el centro; sube hacia la cola
  cola     acaba en un HACHA doble vertical (y 0.11 .. 0.62, z 0.03 .. 0.49) que va rigida al ultimo hueso
Huesos: los mismos nombres que el Isopod Max (sus animaciones valen tal cual, iso_max_anim.py perfil 'dark'),
sin antenas: root -> hips -> spine -> spine2 -> head -> boca, garra/garra2.L/R, garra3 (el gancho de dentro de la pinza), pata1..6/pie1..6.L/R,
hips -> tail1 .. tail4 (el hacha). pata1 es la garrita de delante.
Uso: blender --background <sim.blend> --python isodark_rig.py -- <salida.blend>
"""
import bpy
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iso_rig_comun as C

SALIDA = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else None
HACHA = (0.31, 0.37)         # y: desde aqui la cola pasa a ser el hacha (rigida a tail4), con fundido

HUESOS = [
    ('root', (0, 0.0, 0.0), (0, 0.0, 0.12), None),
    ('hips', (0, 0.05, 0.19), (0, -0.12, 0.20), 'root'),
    ('spine', (0, -0.12, 0.20), (0, -0.28, 0.23), 'hips'),
    ('spine2', (0, -0.28, 0.23), (0, -0.42, 0.27), 'spine'),
    ('head', (0, -0.42, 0.27), (0, -0.60, 0.31), 'spine2'),
    ('boca', (0, -0.47, 0.23), (0, -0.56, 0.22), 'head'),
    ('tail1', (0, 0.05, 0.19), (0, 0.15, 0.21), 'hips'),
    ('tail2', (0, 0.15, 0.21), (0, 0.25, 0.24), 'tail1'),
    ('tail3', (0, 0.25, 0.24), (0, 0.34, 0.27), 'tail2'),
    ('tail4', (0, 0.34, 0.27), (0, 0.62, 0.27), 'tail3'),
    ('garra.L', (0.12, -0.30, 0.19), (0.27, -0.42, 0.14), 'spine2'),
    ('garra2.L', (0.27, -0.42, 0.14), (0.19, -0.60, 0.07), 'garra.L'),
    ('garra3.L', (0.22, -0.38, 0.13), (0.175, -0.48, 0.05), 'garra.L'),   # el gancho de dentro de la pinza
]
# patas: (cadera, rodilla, pie, padre)
PATAS = [
    ((0.08, -0.36, 0.17), (0.12, -0.40, 0.12), (0.115, -0.47, 0.01), 'spine2'),    # garrita de delante
    ((0.09, -0.24, 0.19), (0.20, -0.24, 0.17), (0.175, -0.258, 0.0), 'spine'),
    ((0.09, -0.13, 0.17), (0.26, -0.17, 0.12), (0.231, -0.121, 0.0), 'hips'),
    ((0.09, 0.02, 0.165), (0.30, 0.04, 0.12), (0.262, 0.011, 0.0), 'hips'),
    ((0.09, 0.16, 0.18), (0.28, 0.17, 0.12), (0.248, 0.152, 0.0), 'tail1'),
    ((0.08, 0.27, 0.20), (0.22, 0.28, 0.14), (0.172, 0.306, 0.0), 'tail2'),
]
for i, (cad, rod, pie, padre) in enumerate(PATAS, 1):
    HUESOS += [('pata%d.L' % i, cad, rod, padre), ('pie%d.L' % i, rod, pie, 'pata%d.L' % i)]

ob = bpy.data.objects['IsoDark']
# el bone heat de Blender a veces no encuentra solucion (y deja TODO sin peso) segun el tamano del voxel del
# proxy remallado: se prueba con varios hasta que la mayor parte de la malla tenga pesos de verdad
for voxel in (0.011, 0.014, 0.015, 0.012):
    C.riggear(ob, 'IsoDark_rig', HUESOS,
              patas=[['garra.L', 'garra2.L', 'garra3.L']] + [['pata%d.L' % i, 'pie%d.L' % i] for i in range(1, len(PATAS) + 1)],
              voxel=voxel, tag='isodark_rig')
    cab = ob.vertex_groups['head'].index
    solo_cabeza = sum(1 for v in ob.data.vertices if len(v.groups) == 1 and v.groups[0].group == cab)
    if solo_cabeza < 0.3 * len(ob.data.vertices):
        print('[isodark_rig] voxel %.3f' % voxel)
        break
else:
    raise RuntimeError('el bone heat no encontro solucion con ningun voxel')

# la garrita de delante nace a |x| 0.07: lo de mas adentro es la boca (el bone heat la mezclaba con la garrita)
G = {g.name: g for g in ob.vertex_groups}
n_boca = 0
for v in ob.data.vertices:
    if abs(v.co.x) < 0.07 and v.co.y < -0.40:
        lado = 'L' if v.co.x > 0 else 'R'
        w = {ob.vertex_groups[g.group].name: g.weight for g in v.groups}
        quita = sum(w.pop(b, 0.0) for b in ('pata1.' + lado, 'pie1.' + lado))
        if quita > 0:
            w['boca'] = w.get('boca', 0.0) + quita
            for g in list(v.groups):
                ob.vertex_groups[g.group].remove([v.index])
            for b, x in w.items():
                G[b].add([v.index], x, 'REPLACE')
            n_boca += 1
print('[isodark_rig] boca: %d vertices quitados de la garrita' % n_boca)

# el hacha: rigida al ultimo hueso de la cola (el bone heat la repartia entre tail3 y tail4)
n = 0
for v in ob.data.vertices:
    if v.co.y > HACHA[0] and abs(v.co.x) < 0.07:
        k = min(1.0, (v.co.y - HACHA[0]) / (HACHA[1] - HACHA[0]))
        for g in list(v.groups):
            ob.vertex_groups[g.group].remove([v.index])
        G['tail4'].add([v.index], k, 'REPLACE')
        if k < 1.0:
            G['tail3'].add([v.index], 1.0 - k, 'REPLACE')
        n += 1
print('[isodark_rig] hacha: %d vertices a tail4' % n)
if SALIDA:
    bpy.ops.wm.save_as_mainfile(filepath=SALIDA)
else:
    bpy.ops.wm.save_mainfile()
