"""(ISOPOD COLT) Esqueleto + pesos simetricos (sale de iso_simetrica.py -- IsoColt -90 -1 1).

Anatomia medida en la malla (Z arriba, mira a -Y, 1 m de largo, el vientre a z ~0.15):
  cuerpo   caparazon de 12 segmentos con pinchos de y -0.40 a +0.30; cabeza con boca de dientes en y -0.48
  boca     dos pinzas (maxilipedos) debajo de la boca, en y -0.47, z 0.20
  patas    5 pares largos y finos: los 3 de delante bajan hacia delante (pies en y -0.39, -0.26, -0.26) y los
           2 de atras salen de lado como los de una arana (pies en |x| 0.34, y 0.00 y 0.14)
  antenas  piezas sueltas: salen de la frente (|x| 0.06, y -0.46), suben y se curvan hacia atras (y -0.29, z 0.45)
  cola     tres tramos que se estrechan y acaban en un abanico rosa con pinchos (y +0.31 .. +0.49)
Huesos: root -> hips -> spine -> head -> boca, pinza.L/R, ant1/ant2.L/R
                hips -> tail1 -> tail2 -> tail3 (abanico)
                spine/hips -> pata1..5.L/R -> pie1..5.L/R
Uso: blender --background isopod_colt_trabajo.blend --python iso_colt_rig.py
"""
import bpy
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iso_rig_comun as C

# (nombre, cabeza, punta, padre) solo el lado +X de los huesos pares; el -X se espeja
HUESOS = [
    ('root', (0, 0.0, 0.0), (0, 0.0, 0.12), None),
    ('hips', (0, 0.12, 0.25), (0, -0.06, 0.27), 'root'),
    ('spine', (0, -0.06, 0.27), (0, -0.26, 0.29), 'hips'),
    ('head', (0, -0.26, 0.29), (0, -0.47, 0.26), 'spine'),
    ('boca', (0, -0.43, 0.21), (0, -0.50, 0.20), 'head'),
    ('pinza.L', (0.05, -0.43, 0.20), (0.05, -0.50, 0.16), 'head'),
    ('tail1', (0, 0.12, 0.25), (0, 0.24, 0.23), 'hips'),
    ('tail2', (0, 0.24, 0.23), (0, 0.34, 0.21), 'tail1'),
    ('tail3', (0, 0.34, 0.21), (0, 0.48, 0.18), 'tail2'),
    ('ant1.L', (0.06, -0.46, 0.29), (0.12, -0.40, 0.40), 'head'),
    ('ant2.L', (0.12, -0.40, 0.40), (0.207, -0.285, 0.453), 'ant1.L'),
]
# patas: (cadera, rodilla, pie, padre)
PATAS = [
    ((0.10, -0.33, 0.19), (0.17, -0.37, 0.15), (0.14, -0.395, 0.02), 'spine'),
    ((0.12, -0.25, 0.18), (0.20, -0.27, 0.13), (0.20, -0.258, 0.04), 'spine'),
    ((0.13, -0.15, 0.17), (0.19, -0.15, 0.13), (0.246, -0.262, 0.012), 'spine'),
    ((0.14, 0.00, 0.16), (0.235, 0.01, 0.09), (0.335, 0.0, 0.02), 'hips'),
    ((0.14, 0.10, 0.15), (0.235, 0.13, 0.08), (0.335, 0.14, 0.03), 'hips'),
]
for i, (cad, rod, pie, padre) in enumerate(PATAS, 1):
    HUESOS += [('pata%d.L' % i, cad, rod, padre), ('pie%d.L' % i, rod, pie, 'pata%d.L' % i)]

# antenas: la varilla entera (pieza suelta) a lo largo de sus dos huesos
ANTENAS = [('ant1.L', 'ant2.L', 'head', (0.06, -0.46, 0.29), (0.12, -0.40, 0.40), (0.207, -0.285, 0.453), 0.025,
            lambda V: (V[:, 2] > 0.276) & (V[:, 1] < -0.28) & (abs(V[:, 0]) > 0.048))]


def pieza_suelta(c):
    if c.z > 0.33:
        return None                    # antena: ya pesada a lo largo de sus huesos
    if c.y > 0.28:
        return 'tail3'                 # abanico de la cola
    if c.y < -0.43 and c.z < 0.235:
        return 'pinza.L'               # pinzas de la boca
    return 'head'                      # ojos


C.riggear(bpy.data.objects['IsoColt'], 'IsoColt_rig', HUESOS, antenas=ANTENAS,
          patas=[['pata%d.L' % i, 'pie%d.L' % i] for i in range(1, len(PATAS) + 1)],
          pieza_suelta=pieza_suelta, voxel=0.012, tag='iso_colt_rig')
bpy.ops.wm.save_mainfile()
