"""PIEL QUE HACE CASO A UN HUESO LEJANO: la punta del ala del Skylance Max iba un 33 % con la cadera, asi que al aletear se quedaba atras y se
estiraba como un alambre. Cada vertice se queda solo con su hueso principal y los que esten a 2 saltos o menos en el esqueleto.
Uso: python3 pesos_lejanos.py <entrada.glb> <salida.glb> [saltos=2]
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb_lib import Glb

g = Glb(sys.argv[1])
SAL = int(sys.argv[3]) if len(sys.argv) > 3 else 2
hu = g.j['skins'][0]['joints']
nom = [g.j['nodes'][i]['name'] for i in hu]
PA = {c: i for i, n in enumerate(g.j['nodes']) for c in n.get('children', [])}
D = np.full((len(hu),) * 2, 99)
np.fill_diagonal(D, 0)
for a, i in enumerate(hu):
    if PA.get(i) in hu:
        b = hu.index(PA[i])
        D[a, b] = D[b, a] = 1
for k in range(len(hu)):
    D = np.minimum(D, D[:, [k]] + D[[k], :])
for a, x in enumerate(nom):                                    # el lobulo de abajo de la cola sigue a la punta aunque cuelgue de otro hueso
    for b, y in enumerate(nom):
        if {x, y} <= {'cola_inf', 'tail3', 'tail4', 'tail5'}:
            D[a, b] = 0
tot = 0
for pr in [p for m in g.j['meshes'] for p in m['primitives']]:
    J, W = g.acc(pr['attributes']['JOINTS_0']).astype(int), g.acc(pr['attributes']['WEIGHTS_0'])
    esc = 1. if W.dtype == np.float32 else float(np.iinfo(W.dtype).max)
    w = W / esc
    # suma de lo que pesa cada rama: el principal es el hueso con mas peso
    pri = J[np.arange(len(J)), w.argmax(1)]
    fuera = (D[pri[:, None], J] > SAL) & (w > 0)
    tot += int((fuera & (w > .02)).any(1).sum())
    w[fuera] = 0
    w /= w.sum(1, keepdims=True)
    W[:] = w if esc == 1 else np.round(w * esc)
    if esc != 1:
        k = w.argmax(1)
        W[np.arange(len(W)), k] += (esc - W.astype(int).sum(1)).astype(W.dtype)
    g.pon(pr['attributes']['WEIGHTS_0'], W)
g.guardar(sys.argv[2])
print('[pesos_lejanos]', os.path.basename(sys.argv[2]), tot, 'vertices')
