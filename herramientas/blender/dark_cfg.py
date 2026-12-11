"""(LIGHTDROG OSCURO) Ajustes compartidos entre dark_simetria_total.py y dark_rig.py.

CABEZA MAS GRANDE: el craneo (con mandibula, dientes y cuernos) se escala desde el cuello. El peso va de 0
en el cuello a 1 en la cabeza, y no toca hombros ni patas. dark_rig.py pasa por la misma funcion los huesos
de la cabeza y la mandibula, y las zonas de la boca, para que todo siga encajando.
"""
from mathutils import Vector

ESCALA_CABEZA = 1.2
PIVOTE = Vector((0.0, -0.64, 0.60))


def ss(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def peso_cabeza(co):
    w = ss(-0.58, -0.70, co.y) * ss(0.2, 0.3, co.z)
    # los hombros (a los lados y bajos) no; los cuernos (altos) si
    return w * max(1.0 - ss(0.2, 0.28, abs(co.x)), ss(0.6, 0.68, co.z))


def cab(p):
    """Donde acaba un punto del modelo original al agrandar la cabeza"""
    p = Vector(p)
    return PIVOTE + (p - PIVOTE) * (1.0 + (ESCALA_CABEZA - 1.0) * peso_cabeza(p))


def cab_inv(c):
    """El punto original que cab() lleva a c (para reglas escritas sobre el modelo sin agrandar)"""
    c = Vector(c)
    p = c.copy()
    for _ in range(8):
        p = p - (cab(p) - c)
    return p
