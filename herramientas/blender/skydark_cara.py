"""SKYLANCE OSCURO: LA CARA NO ALETEA. Los picos de la mascara, las branquias y los pomulos iban pegados a los huesos de las alas (estan al lado)
y la garganta a la mandibula: al volar se deformaba la cara. Aqui todo eso pasa a la cabeza (y, hacia atras, poco a poco al cuello).
El ala izquierda es una pieza suelta de la malla y la derecha esta soldada a la cabeza: la derecha se reconoce comparandola con la izquierda en espejo.
Uso: python3 skydark_cara.py <entrada.glb> <salida.glb>
"""
import os, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb_lib import Glb

g = Glb(sys.argv[1])
hue = [g.j['nodes'][i]['name'] for i in g.j['skins'][0]['joints']]
pr = g.j['meshes'][0]['primitives'][0]
P, J, W = (g.acc(pr['attributes'][k]) for k in ('POSITION', 'JOINTS_0', 'WEIGHTS_0'))
F = g.acc(pr['indices']).reshape(-1, 3).astype(int)
esc = 1. if W.dtype == np.float32 else float(np.iinfo(W.dtype).max)
_, i0, un = np.unique(np.round(P / 1e-5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
un = un.ravel()
Q, n = P[i0].astype(float), len(i0)
M = np.zeros((n, len(hue)))
for k in range(4):
    np.add.at(M, (un, J[:, k]), W[:, k] / esc)
M /= np.maximum(M.sum(1, keepdims=True), 1e-9)
e = un[np.concatenate([F[:, [0, 1]], F[:, [1, 2]]])]
pieza = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)))[1]
AL = [i for i, h in enumerate(hue) if h.startswith('ala')]
ALI = [i for i in AL if hue[i].endswith('.L')]
CAB, CUE, MAN = hue.index('head'), hue.index('neck'), hue.index('jaw')
# las piezas que son ala izquierda de verdad: las que tienen punta de ala o llegan lejos hacia fuera
punta = [i for i in ALI if hue[i][3] in '23']
ala = np.zeros(n, bool)
for c in np.unique(pieza[M[:, ALI].sum(1) > .5]):
    s = pieza == c
    if M[s][:, punta].sum() > 20 and Q[s, 0].min() > -.05:
        ala |= s
print('[skydark_cara] ala izquierda: %d vertices' % ala.sum())
izq = cKDTree(Q)
d, v = izq.query(Q * [-1, 1, 1])
ala |= (Q[:, 0] < 0) & ala[v]
delante = np.clip((Q[:, 2] - .44) / .12, 0, 1)
mal = ~ala & (M[:, AL].sum(1) > .001) & (Q[:, 2] > .44)
sob = M[mal][:, AL].sum(1)
M[np.ix_(mal, AL)] = 0
M[mal, CAB] += sob * delante[mal]
M[mal, CUE] += sob * (1 - delante[mal])
fr = ~ala & (Q[:, 2] > .56)                                     # de la nuca hacia delante, cabeza o mandibula y nada mas
otros = [i for i in range(len(hue)) if i not in (CAB, MAN)]
k = np.clip((Q[:, 2] - .56) / .05, 0, 1) * fr
s = M[:, otros].sum(1) * k
M[:, otros] *= (1 - k)[:, None]
M[:, CAB] += s
gar = np.clip((.70 - Q[:, 2]) / .06, 0, 1)                       # la garganta, detras de la bisagra, no se abre con la boca
s = M[:, MAN] * gar
M[:, MAN] -= s
M[:, CAB] += s
print('[skydark_cara] %d vertices de la cara iban con las alas' % mal.sum())
q = np.argsort(-M, 1)[:, :4]
w = np.take_along_axis(M, q, 1)
w /= w.sum(1, keepdims=True)
J[:] = q[un]
W[:] = w[un] if esc == 1 else np.round(w[un] * esc)
if esc != 1:
    W[:, 0] += (esc - W.astype(int).sum(1)).astype(W.dtype)
g.pon(pr['attributes']['JOINTS_0'], J)
g.pon(pr['attributes']['WEIGHTS_0'], W)
g.guardar(sys.argv[2])
