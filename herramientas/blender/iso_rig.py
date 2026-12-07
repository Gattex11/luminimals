"""(ISOPOD PUP) Esqueleto + pesos simetricos para el isopodo marino (sale de iso_simetrica.py).

Anatomia medida en la malla (Z arriba, mira a -Y, 1 m de largo, el vientre a z ~0.08):
  cuerpo   caparazon de segmentos de y -0.30 a +0.15; la cabeza delante (boca redonda en y -0.50, z 0.32)
  patas    3 pares cortitos debajo del cuerpo: delante y -0.32, en medio y -0.12, detras y +0.08
  antenas  dos varillas finas que salen de la frente (|x| 0.10, y -0.42) y se curvan hacia fuera y atras
  cola     abanico que baja del ultimo segmento hasta el suelo (y +0.50)
Huesos (mismos nombres de cuerpo que el resto de criaturas: root, hips, spine, head, tail1..3):
  root -> hips (tronco) -> spine (segmentos de delante) -> head -> boca (morro: se estira al chupar/escupir)
                                                                -> ant1/ant2.L/R (antenas)
          hips -> tail1 -> tail2 -> tail3 (abanico)
          hips -> pata1..3.L/R -> pie1..3.L/R
Pesos: bone heat sobre una copia remallada por voxeles (la malla de Tripo tiene piezas que se cruzan) y
transferidos por cercania; las antenas (mas finas que el voxel) se pesan aparte a lo largo de su hueso; los
ojos (piezas sueltas) van rigidos a la cabeza. Al final se copian los pesos del lado -X al +X (.L <-> .R):
la malla es simetrica vertice a vertice, asi que el rig y los pesos tambien.
La logica (armadura, bone heat, antenas, simetria) esta en iso_rig_comun.py.
Uso: blender --background isopod_pup_trabajo.blend --python iso_rig.py
"""
import bpy
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iso_rig_comun as C

# (nombre, cabeza, punta, padre) solo el lado +X de los huesos pares; el -X se espeja
Y_PATAS = (-0.322, -0.124, 0.081)
HUESOS = [
    ('root', (0, 0.0, 0.0), (0, 0.0, 0.12), None),
    ('hips', (0, 0.05, 0.27), (0, -0.15, 0.29), 'root'),
    ('spine', (0, -0.15, 0.29), (0, -0.30, 0.31), 'hips'),
    ('head', (0, -0.30, 0.31), (0, -0.46, 0.32), 'spine'),
    ('boca', (0, -0.44, 0.318), (0, -0.52, 0.318), 'head'),
    ('tail1', (0, 0.05, 0.27), (0, 0.22, 0.24), 'hips'),
    ('tail2', (0, 0.22, 0.24), (0, 0.36, 0.17), 'tail1'),
    ('tail3', (0, 0.36, 0.17), (0, 0.50, 0.03), 'tail2'),
    ('ant1.L', (0.098, -0.42, 0.40), (0.125, -0.395, 0.445), 'head'),
    ('ant2.L', (0.125, -0.395, 0.445), (0.157, -0.356, 0.468), 'ant1.L'),
]
for i, y in enumerate(Y_PATAS, 1):
    xa, xr, xp = (0.07, 0.11, 0.13) if i == 1 else (0.075, 0.13, 0.165)
    zp = 0.075 if i == 1 else 0.055
    HUESOS += [('pata%d.L' % i, (xa, y, 0.17), (xr, y, 0.115), 'hips' if i > 1 else 'spine'),
               ('pie%d.L' % i, (xr, y, 0.115), (xp, y - 0.01, zp), 'pata%d.L' % i)]

# antena: dos varillas finas por encima de la frente (a menos de 1.4 cm de su linea)
ANTENAS = [('ant1.L', 'ant2.L', 'head', (0.098, -0.42, 0.40), (0.125, -0.395, 0.445), (0.157, -0.356, 0.468), 0.014,
            lambda V: (V[:, 2] > 0.395) & (abs(V[:, 0]) > 0.08))]

C.riggear(bpy.data.objects['Iso'], 'Iso_rig', HUESOS, antenas=ANTENAS, pieza_suelta=lambda c: 'head')   # ojos
bpy.ops.wm.save_mainfile()
