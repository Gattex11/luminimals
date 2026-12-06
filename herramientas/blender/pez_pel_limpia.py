"""(SKYLANCE COLT) Limpia la raiz de las aletas de atras (pelvicas y lobulo inferior de la cola), que se veia
arrugada y con trocitos sueltos.

  1. PIEZAS SUELTAS: islas diminutas (menos de MAX_ISLA vertices) pegadas a la raiz de las pelvicas o del
     lobulo inferior (cola_inf): restos de cuando pez_rig separo las dos pelvicas con pel_hueco. Se borran.
     Los dientes tambien son islas pequenas, pero estan en la cabeza: solo se mira cerca de esas raices.
  2. PESOS: en la raiz quedaron vertices atados A LA VEZ a aleta_pel.L y aleta_pel.R; cada aleta gira hacia
     su lado y esos vertices tiraban en dos direcciones. Cada uno se queda con la aleta de SU lado
     (x > 0 -> .L) y la transicion aleta <-> cuerpo se suaviza solo en la raiz.
  3. FORMA: la raiz de cada pelvica tenia un reborde enrollado; se alisa la malla (suavizado laplaciano
     suave) en la franja donde la aleta se une al cuerpo, sin tocar el resto de la aleta ni el cuerpo.
Va despues de pez_rig y antes de pez_anim:
  blender --background colt_pez_anim.blend --python pez_pel_limpia.py
"""
import bpy, bmesh
from collections import defaultdict
from mathutils import Vector

MAX_ISLA = 40
RADIO_RAIZ = 0.12          # m: a esta distancia de la raiz de un hueso de aleta se buscan piezas sueltas

ob = bpy.data.objects['Pez']
arm = bpy.data.objects['Pez_rig']
me = ob.data
vg = {g.name: g for g in ob.vertex_groups}
nombre = {g.index: g.name for g in ob.vertex_groups}
PEL = ('aleta_pel.L', 'aleta_pel.R')
CUERPO = ('hips', 'tail1', 'spine')
inv = ob.matrix_world.inverted() @ arm.matrix_world
raices = [inv @ arm.data.bones[n].head_local for n in PEL + ('cola_inf',)]

# ------------------------------------------------------------------ 1. piezas sueltas
bm = bmesh.new()
bm.from_mesh(me)
bm.verts.ensure_lookup_table()
visto, borrar = set(), []
for v in bm.verts:
    if v.index in visto:
        continue
    comp, pila = [], [v]
    visto.add(v.index)
    while pila:
        x = pila.pop()
        comp.append(x)
        for e in x.link_edges:
            o = e.other_vert(x)
            if o.index not in visto:
                visto.add(o.index)
                pila.append(o)
    if len(comp) < MAX_ISLA:
        c = sum((x.co for x in comp), Vector()) / len(comp)
        if min((c - r).length for r in raices) < RADIO_RAIZ:
            borrar += comp
n_borrados = len(borrar)
bmesh.ops.delete(bm, geom=borrar, context='VERTS')
bm.to_mesh(me)
bm.free()
me.update()


# ------------------------------------------------------------------ 2. pesos
def pesos(v):
    return {nombre[g.group]: g.weight for g in v.groups if g.weight > 0.0}


quitados = 0
for v in me.vertices:
    p = pesos(v)
    if 'aleta_pel.L' in p and 'aleta_pel.R' in p:
        sobra = 'aleta_pel.R' if v.co.x >= 0 else 'aleta_pel.L'
        queda = 'aleta_pel.L' if sobra == 'aleta_pel.R' else 'aleta_pel.R'
        vg[queda].add([v.index], p[queda] + p[sobra], 'REPLACE')     # el peso no se pierde: pasa a su lado
        vg[sobra].remove([v.index])
        quitados += 1

vecinos = defaultdict(set)
for e in me.edges:
    a, b = e.vertices
    vecinos[a].add(b)
    vecinos[b].add(a)
# la raiz: vertices de una aleta que tambien se mueven con el cuerpo, y 2 anillos de vecinos
raiz = {v.index for v in me.vertices
        if any(k in pesos(v) for k in PEL) and any(k in pesos(v) for k in CUERPO)}
zona = set(raiz)
for _ in range(2):
    zona |= {n for i in zona for n in vecinos[i]}
for _ in range(4):                                            # 4 pasadas de media con los vecinos (factor 0.5)
    nuevo = {}
    for i in zona:
        pi = pesos(me.vertices[i])
        acc = defaultdict(float)
        for n in vecinos[i]:
            for k, w in pesos(me.vertices[n]).items():
                acc[k] += w / len(vecinos[i])
        lado = 'aleta_pel.L' if me.vertices[i].co.x >= 0 else 'aleta_pel.R'
        nuevo[i] = {k: 0.5 * pi.get(k, 0.0) + 0.5 * acc.get(k, 0.0)
                    for k in set(pi) | set(acc) if not (k in PEL and k != lado)}   # nunca la aleta del otro lado
    for i, m in nuevo.items():
        for k, w in m.items():
            if w > 1e-4:
                vg[k].add([i], w, 'REPLACE')
            else:
                vg[k].remove([i])
for i in zona:
    v = me.vertices[i]
    tot = sum(g.weight for g in v.groups)
    if tot > 0:
        for g in v.groups:
            g.weight /= tot

# ------------------------------------------------------------------ 3. forma de la raiz
# solo los vertices de aleta (peso de aleta > 0.3) de la franja de la raiz: el cuerpo no se toca
franja = [i for i in zona if max(pesos(me.vertices[i]).get(k, 0.0) for k in PEL) > 0.3]
bm = bmesh.new()
bm.from_mesh(me)
bm.verts.ensure_lookup_table()
sel = [bm.verts[i] for i in franja]
for _ in range(6):
    bmesh.ops.smooth_vert(bm, verts=sel, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
bm.to_mesh(me)
bm.free()
me.update()

print('[pel_limpia] %d vertices sueltos borrados; %d con las dos aletas -> uno solo; raiz suavizada '
      '(%d pesos, %d alisados)' % (n_borrados, quitados, len(zona), len(franja)))
bpy.ops.wm.save_mainfile()
