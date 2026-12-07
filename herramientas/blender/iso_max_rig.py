"""(ISOPOD MAX) Esqueleto + pesos simetricos (sale de iso_max_preparar.py).

Anatomia medida en la malla (Z arriba, mira a -Y, 1.25 m de largo):
  cuerpo   largo como un ciempies: delante alto (lomo a z 0.44 en y -0.5) y bajando hasta z 0.23 hacia la
           cola; vientre a z ~0.07-0.10 en el centro
  cabeza   en y -0.50 .. -0.66 con boca redonda de dientes (z 0.30) y dos antenas que suben y se curvan
           hacia atras y afuera (|x| 0.18, z 0.45)
  garras   un par de patas-garra delante (salen en y -0.44 y bajan a clavar la punta en y -0.59)
  patas    7 pares de patas cortas bajo el cuerpo, pies en y -0.34 .. +0.24 (|x| 0.08 .. 0.16)
  cola     sigue el cuerpo y acaba en un abanico de aletas (y +0.44 .. +0.62)
Huesos: root -> hips -> spine -> spine2 -> head -> boca, ant1/ant2.L/R, garra/garra2.L/R
                hips -> tail1 -> tail2 -> tail3 -> tail4 (abanico)
                spine/hips/tail1 -> pata1..7.L/R -> pie1..7.L/R
Uso: blender --background isopod_max_trabajo.blend --python iso_max_rig.py
"""
import bpy
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iso_rig_comun as C

# (nombre, cabeza, punta, padre) solo el lado +X de los huesos pares; el -X se espeja
HUESOS = [
    ('root', (0, 0.0, 0.0), (0, 0.0, 0.12), None),
    ('hips', (0, 0.06, 0.16), (0, -0.12, 0.18), 'root'),
    ('spine', (0, -0.12, 0.18), (0, -0.30, 0.25), 'hips'),
    ('spine2', (0, -0.30, 0.25), (0, -0.46, 0.31), 'spine'),
    ('head', (0, -0.46, 0.31), (0, -0.64, 0.31), 'spine2'),
    ('boca', (0, -0.58, 0.27), (0, -0.67, 0.26), 'head'),
    ('tail1', (0, 0.06, 0.16), (0, 0.20, 0.16), 'hips'),
    ('tail2', (0, 0.20, 0.16), (0, 0.33, 0.165), 'tail1'),
    ('tail3', (0, 0.33, 0.165), (0, 0.45, 0.165), 'tail2'),
    ('tail4', (0, 0.45, 0.165), (0, 0.63, 0.17), 'tail3'),
    ('ant1.L', (0.085, -0.56, 0.37), (0.10, -0.53, 0.44), 'head'),
    ('ant2.L', (0.10, -0.53, 0.44), (0.18, -0.41, 0.445), 'ant1.L'),
    ('garra.L', (0.08, -0.44, 0.21), (0.125, -0.52, 0.16), 'spine2'),
    ('garra2.L', (0.125, -0.52, 0.16), (0.103, -0.595, 0.03), 'garra.L'),
]
# patas: (cadera, rodilla, pie, padre)
PATAS = [
    ((0.07, -0.33, 0.17), (0.105, -0.33, 0.10), (0.094, -0.343, 0.03), 'spine'),
    ((0.065, -0.23, 0.16), (0.11, -0.226, 0.10), (0.155, -0.233, 0.03), 'spine'),
    ((0.065, -0.15, 0.15), (0.11, -0.14, 0.09), (0.155, -0.148, 0.03), 'hips'),
    ((0.06, -0.028, 0.14), (0.085, -0.028, 0.08), (0.11, -0.028, 0.03), 'hips'),
    ((0.06, 0.045, 0.14), (0.08, 0.045, 0.08), (0.099, 0.05, 0.03), 'hips'),
    ((0.06, 0.14, 0.14), (0.075, 0.135, 0.08), (0.085, 0.134, 0.03), 'tail1'),
    ((0.056, 0.25, 0.16), (0.074, 0.20, 0.09), (0.079, 0.217, 0.03), 'tail2'),
]
for i, (cad, rod, pie, padre) in enumerate(PATAS, 1):
    HUESOS += [('pata%d.L' % i, cad, rod, padre), ('pie%d.L' % i, rod, pie, 'pata%d.L' % i)]

# antenas: la varilla entera a lo largo de sus dos huesos
ANTENAS = [('ant1.L', 'ant2.L', 'head', (0.085, -0.56, 0.37), (0.10, -0.53, 0.44), (0.18, -0.41, 0.445), 0.02,
            lambda V: (V[:, 2] > 0.36) & (V[:, 1] < -0.38) & (abs(V[:, 0]) > 0.07))]


def pieza_suelta(c):
    if c.z > 0.36 and abs(c.x) > 0.07 and c.y < -0.38:
        return None                    # antena: ya pesada a lo largo de sus huesos
    if c.y > 0.44:
        return 'tail4'                 # aletas del abanico
    if c.y < -0.58 and c.z > 0.2:
        return 'boca'                  # dientes y labios
    if abs(c.x) > 0.05 and c.z < 0.22:
        return None                    # patas y garras: bone heat + cada vertice con su pata
    if c.y < -0.44:
        return 'head'                  # ojos, cresta
    return None


C.riggear(bpy.data.objects['IsoMax'], 'IsoMax_rig', HUESOS, antenas=ANTENAS,
          patas=[['garra.L', 'garra2.L']] + [['pata%d.L' % i, 'pie%d.L' % i] for i in range(1, len(PATAS) + 1)],
          pieza_suelta=pieza_suelta, voxel=0.01, tag='iso_max_rig', tol_espejo=0.05)
bpy.ops.wm.save_mainfile()
