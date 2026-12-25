"""PUNTAS PEGADAS AL HUESO EQUIVOCADO (se estiran como palillos al moverse): cuernos, pinzas...
Un hueso manda sobre trozos de piel seguidos. Si aparece un trocito suyo suelto en otra parte del cuerpo, esos vertices son un
error de pesado: toman los pesos de la piel que los rodea.
Y las patas soldadas entre si (en el modelo se tocan: la guadana del Isopod Oscuro con la pata de al lado) se separan: cada una
se queda solo con sus huesos y se quitan los triangulillos que las unian.
Uso: python3 pesos_sueltos.py <entrada.glb> <salida.glb>
"""
import os, re, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb_lib import Glb



def miembro(h):
    """a que pata o pinza pertenece el hueso (None = tronco)"""
    m = re.match(r'(garra|pinza|pata|pie|ant)(\d?)\.([LR])$', h)
    return m and (m[1][0] if m[1] in ('garra', 'pinza', 'ant') else m[2]) + m[3]


g = Glb(sys.argv[1])
nom = [g.j['nodes'][i]['name'] for i in g.j['skins'][0]['joints']]
PA = {c: i for i, n in enumerate(g.j['nodes']) for c in n.get('children', [])}
J_ = g.j['skins'][0]['joints']
total = 0
for pr in [p for m in g.j['meshes'] for p in m['primitives']]:
    P, J, W = (g.acc(pr['attributes'][k]) for k in ('POSITION', 'JOINTS_0', 'WEIGHTS_0'))
    F = g.acc(pr['indices']).reshape(-1, 3).astype(int)
    esc = 1. if W.dtype == np.float32 else float(np.iinfo(W.dtype).max)
    _, un = np.unique(np.round(P / 1e-5).astype(np.int64), axis=0, return_inverse=True)      # la malla viene partida por las costuras
    un = un.ravel()
    n = un.max() + 1
    M = np.zeros((n, len(nom)))
    for k in range(4):
        np.add.at(M, (un, J[:, k]), W[:, k] / esc)
    M /= np.maximum(M.sum(1, keepdims=True), 1e-9)
    e = un[np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])]
    e = np.concatenate([e, e[:, ::-1]])
    Q = np.zeros((n, 3))
    Q[un] = P
    pieza = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)))[1]
    toca = np.zeros(n, bool)
    for _ in range(3):
        man = M.argmax(1)
        ig = man[e[:, 0]] == man[e[:, 1]]
        nc, isla = connected_components(coo_matrix((np.ones(ig.sum()), (e[ig, 0], e[ig, 1])), (n, n)))
        tam = np.bincount(isla)
        mayor = np.zeros(len(nom))
        h_isla = np.zeros(nc, int)
        h_isla[isla] = man
        np.maximum.at(mayor, h_isla, tam)
        borde = np.zeros(nc, bool)                             # solo si toca piel de otro hueso (una pieza suelta entera no es un error)
        borde[isla[e[~ig, 0]]] = True
        mala = (tam < .34 * mayor[h_isla]) & borde
        # ...y si el hueso que la rodea no es su padre o su hijo (en las articulaciones no molestan, salvo las motas)
        for a, b in {(isla[x], man[y]) for x, y in e[~ig] if mala[isla[x]]}:
            i, k = J_[h_isla[a]], J_[b]
            if tam[a] > .03 * mayor[h_isla[a]] and (PA.get(i) == k or PA.get(k) == i):
                mala[a] = False
        m = mala[isla]
        if not m.any():
            break
        toca |= m
        fijo = ~m
        X = M * fijo[:, None]
        hay = fijo.astype(float)
        for _ in range(400):                                   # los pesos de alrededor entran hasta llenar el hueco
            s, c = np.zeros_like(X), np.zeros(n)
            np.add.at(s, e[:, 0], X[e[:, 1]])
            np.add.at(c, e[:, 0], hay[e[:, 1]])
            nu = m & (c > 0)
            nuevos = nu & (hay == 0)
            X[nu] = s[nu] / c[nu, None]
            hay[nu] = 1
            if not nuevos.any():
                break
        M = np.where(m[:, None], X, M)
        M /= np.maximum(M.sum(1, keepdims=True), 1e-9)
    fam = [miembro(h) for h in nom]
    grupos = sorted({f for f in fam if f})
    if grupos:
        cols = [[i for i, f in enumerate(fam) if f == q] for q in grupos]
        ajeno = np.array([[f is not None and f != q for f in fam] for q in grupos])
        for _ in range(6):
            MF = np.stack([M[:, c].sum(1) for c in cols], 1)
            suyo = MF.argmax(1)
            otro = ajeno[suyo]
            quita = (M * otro).sum(1) > .001
            M = np.where(quita[:, None], M * ~otro, M)
            M /= np.maximum(M.sum(1, keepdims=True), 1e-9)
            toca |= quita
            lado = np.where(MF.max(1) > .5, suyo, -1)
            U = un[F]
            puente = np.array([len({x for x in t if x >= 0}) > 1 for t in lado[U]])
            # astillas que quedarian en el aire al cortar: son de la pata de al otro lado del corte, se le devuelven
            es = np.concatenate([U[~puente][:, [0, 1]], U[~puente][:, [1, 2]]])
            nc, tr = connected_components(coo_matrix((np.ones(len(es)), (es[:, 0], es[:, 1])), (n, n)))
            tam = np.bincount(tr)
            dest = {}
            for t in U[puente]:
                for x in t:
                    for y in t:
                        if tam[tr[x]] < 250 and tam[tr[y]] > tam[tr[x]]:
                            dest.setdefault(tr[x], []).append(y)
            if not dest:
                break
            for c, ys in dest.items():
                y = max(ys, key=lambda v: tam[tr[v]])
                M[tr == c] = M[y]
                toca |= tr == c
        F[puente] = F[puente][:, :1]                           # triangulo aplastado: no se dibuja
        g.pon(pr['indices'], F)
        print('[pesos_sueltos] puentes cortados:', int(puente.sum()))
    if toca.any():
        q = np.argsort(-M, 1)[:, :4]
        w = np.take_along_axis(M, q, 1)
        w /= w.sum(1, keepdims=True)
        t = toca[un]
        J[t], W[t] = q[un][t], (w[un][t] * esc + (0 if esc == 1 else .5))
        if esc != 1:
            W[t, 0] += (esc - W[t].astype(int).sum(1)).astype(W.dtype)
        g.pon(pr['attributes']['JOINTS_0'], J)
        g.pon(pr['attributes']['WEIGHTS_0'], W)
    total += int(toca.sum())
g.guardar(sys.argv[2])
print('[pesos_sueltos]', os.path.basename(sys.argv[2]), total, 'vertices corregidos')
