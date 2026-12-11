"""Animaciones v2 para nuestras criaturas cuadrupedas: originales, con carisma.

Principios aplicados (medidos estudiando como se mueven otras criaturas, sin
copiar curvas): clips largos y con aire, ANTICIPACION (~15% del clip),
movimiento EXAGERADO en columna y cabeza, la cabeza llega mas TARDE que la
columna (overlapping), la cola es pura INERCIA (muelles en cadena), la boca
reacciona ANTES del golpe, y aterrizajes con REBOTE (overshoot).

Todo se define como pistas por canal "semantico" (subir, girar, adelantar pata)
que se traducen a los ejes locales reales de cada hueso.
"""
import bpy, math
from mathutils import Vector

FPS = 25


# ------------------------------------------------------------- easing ----
def _ease(kind, t):
    t = max(0.0, min(1.0, t))
    if kind == 'lin':
        return t
    if kind == 'in':
        return t * t * t
    if kind == 'out':
        return 1 - (1 - t) ** 3
    if kind == 'back':                       # se pasa un poco y vuelve
        c1, c3 = 1.9, 2.9
        return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2
    if kind == 'snap':                       # muy rapido al final (golpes)
        return t ** 5
    return t * t * (3 - 2 * t)               # 'io' suave


def track(keys, f):
    """keys: [(frame, valor, ease)] -> valor en el frame f (ease del tramo que llega a la key)."""
    if f <= keys[0][0]:
        return keys[0][1]
    for (f0, v0, _), (f1, v1, e) in zip(keys, keys[1:]):
        if f <= f1:
            return v0 + (v1 - v0) * _ease(e, (f - f0) / max(f1 - f0, 1e-6))
    return keys[-1][1]


def spring(target, k=0.18, damp=0.72, start=None):
    """Muelle amortiguado que persigue una serie (inercia / follow-through)."""
    x = target[0] if start is None else start
    v = 0.0
    out = []
    for tg in target:
        v = v * damp + (tg - x) * k
        x += v
        out.append(x)
    return out


def delayed(sig, lag, loop):
    n = len(sig)
    if loop:
        return [sig[(i - lag) % n] for i in range(n)]
    return [sig[max(0, i - lag)] for i in range(n)]


# ---------------------------------------------------------- ejes reales ----
class Rig:
    def __init__(self, arm):
        self.arm = arm
        self.axes = {}
        for b in arm.data.bones:
            m = b.matrix_local.to_3x3()
            x, y, z = m.col[0], m.col[1], m.col[2]
            self.axes[b.name] = {
                'up':   ('x', 1 if z.z >= 0 else -1),        # punta hacia arriba
                'fwd':  ('x', 1 if -z.y >= 0 else -1),       # punta hacia delante (-Y)
                'left': ('z', 1 if -x.x >= 0 else -1),       # punta hacia la izquierda (+X)
                'roll': ('y', 1),
            }

    def apply(self, frame, chans):
        """chans: {(hueso, canal): grados}  y  {('root'|'hips', 'locy'|'locz'): metros}
        ('rx'|'ry'|'rz'): grados alrededor de un eje del MUNDO (X lado, Y atras, Z arriba) en la pose de
          reposo: para patas que no son ni verticales ni horizontales (p. ej. las de lado de una arana:
          'rz' las lleva adelante/atras y 'ry' las sube/baja sin depender de como este girado el hueso)
        Si el rig tiene IK (hueso 'cog' + objetivos ik_*):
          ('root','locz') sube/baja el centro de masas (las patas se doblan solas),
          ('ik','legs'|'arms') = influencia del IK (0 = patas libres/FK),
          ('feet','lift') = levanta los pies (saltos)."""
        has_ik = 'cog' in self.arm.pose.bones
        chans = dict(chans)
        ik_legs = chans.pop(('ik', 'legs'), 1.0)
        ik_arms = chans.pop(('ik', 'arms'), 1.0)
        lift = chans.pop(('feet', 'lift'), 0.0)
        if has_ik and ('root', 'locz') in chans:
            chans[('cog', 'locy')] = chans.pop(('root', 'locz'))
        if has_ik:
            for nm in ('ik_leg.L', 'ik_leg.R', 'ik_arm.L', 'ik_arm.R'):
                chans[(nm, 'locy')] = lift
            for pb in self.arm.pose.bones:
                c = pb.constraints.get('IK')
                if c:
                    c.influence = ik_legs if pb.name.startswith('shin') else ik_arms
                    c.keyframe_insert('influence', frame=frame)
        rots = {}
        locs = {}
        ejes = {}
        for (bone, kind), val in chans.items():
            if kind in ('rx', 'ry', 'rz'):
                from mathutils import Vector as _V
                w = _V(((1.0 if kind == 'rx' else 0.0), (1.0 if kind == 'ry' else 0.0), (1.0 if kind == 'rz' else 0.0)))
                ejes.setdefault(bone, []).append(((self.arm.data.bones[bone].matrix_local.to_3x3().inverted() @ w).normalized(),
                                                  math.radians(val)))
                continue
            if kind in ('wx', 'wy', 'wz'):
                # desplazamiento en metros en el espacio del rig (X = lado, Y = atras, Z = arriba)
                from mathutils import Vector as _V
                w = _V(((val if kind == 'wx' else 0.0), (val if kind == 'wy' else 0.0), (val if kind == 'wz' else 0.0)))
                l_ = self.arm.data.bones[bone].matrix_local.to_3x3().inverted() @ w
                locs.setdefault(bone, [0.0, 0.0, 0.0])
                for k_ in range(3):
                    locs[bone][k_] += l_[k_]
                continue
            if kind.startswith('loc'):
                locs.setdefault(bone, [0.0, 0.0, 0.0])
                locs[bone][{'locx': 0, 'locy': 1, 'locz': 2}[kind]] += val
                continue
            if bone == 'jaw' and kind == 'up':
                # cada criatura puede limitar cuanto CIERRA la boca (propiedad del rig): si en reposo
                # ya la tiene casi cerrada, los angulos del Pup le juntarian los dientes de mas
                val = min(val, float(self.arm.get('mandibula_cierre_max', 1e9)))
                if val < 0:                          # y cuanto la ABRE (criaturas grandes: mas boca)
                    val *= float(self.arm.get('mandibula_abre', 1.0))
            ax, sg = self.axes[bone][kind]
            rots.setdefault(bone, [0.0, 0.0, 0.0])
            rots[bone]['xyz'.index(ax)] += math.radians(val) * sg
        for pb in self.arm.pose.bones:
            pb.rotation_mode = 'XYZ'
            if pb.name in ejes:
                from mathutils import Euler as _E, Matrix as _M
                m = _E(rots.get(pb.name, (0.0, 0.0, 0.0)), 'XYZ').to_matrix()
                for eje, ang in ejes[pb.name]:
                    m = _M.Rotation(ang, 3, eje) @ m
                pb.rotation_euler = m.to_euler('XYZ', pb.rotation_euler)     # compatible con el anterior: sin saltos
            else:
                pb.rotation_euler = rots.get(pb.name, (0.0, 0.0, 0.0))
            pb.location = locs.get(pb.name, (0.0, 0.0, 0.0))
            pb.keyframe_insert('rotation_euler', frame=frame)
            pb.keyframe_insert('location', frame=frame)


def _alcance_post(arm, nframes):
    """Un perro nunca bloquea la pata recta: despues de hornear, en cada fotograma, si un objetivo
    del IK queda mas lejos que el ALCANCE (fraccion del largo hombro-codo-muneca), se acerca al
    hombro por la misma linea y se vuelve a guardar. Asi el codo/rodilla siempre quedan algo
    doblados y la pata no se ve como un palo."""
    frac = float(arm.get('ik_alcance'))
    scn = bpy.context.scene
    pbs = arm.pose.bones
    b = arm.data.bones
    pares = [(t, bs, md) for t, bs, md in (('ik_arm.L', 'arm.L', 'forearm.L'), ('ik_arm.R', 'arm.R', 'forearm.R'),
             ('ik_leg.L', 'thigh.L', 'shin.L'), ('ik_leg.R', 'thigh.R', 'shin.R')) if t in pbs]
    n = 0
    for f in range(1, nframes + 1):
        scn.frame_set(f)
        for tgt, base, mid in pares:
            largo = (b[base].length + b[mid].length) * frac
            h = pbs[base].head
            m = pbs[tgt].matrix.copy()
            d = m.translation - h
            if d.length > largo:
                m.translation = h + d.normalized() * largo
                pbs[tgt].matrix = m
                pbs[tgt].keyframe_insert('location', frame=f)
                n += 1
    return n





def _bake(rig, name, nframes, fn, loop):
    arm = rig.arm
    ad = arm.animation_data_create()
    old = bpy.data.actions.get(name)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    ad.action = act
    # primero calculamos todos los canales, luego la fisica secundaria, luego keys
    frames = [fn(f) for f in range(nframes)]
    _secondary(frames, loop)
    for f, chans in enumerate(frames):
        rig.apply(f + 1, chans)
    if arm.get('ik_alcance') and 'cog' in arm.pose.bones:
        print('[anim] %s: alcance limitado en %d claves' % (name, _alcance_post(arm, nframes)))
    return act


TAIL = ['tail1', 'tail2', 'tail3', 'tail4', 'tail5']


def _secondary(frames, loop):
    """Cola: inercia en cadena a partir del movimiento de cadera/raiz.
    Cabeza: pequeno retraso respecto a la columna. Mandibula: rebote al cerrar."""
    n = len(frames)
    g = lambda key: [fr.get(key, 0.0) for fr in frames]
    hips_up, hips_left = g(('hips', 'up')), g(('hips', 'left'))
    root_z = g(('root', 'locz'))
    # meneo de cola "de perro": canales virtuales que solo existen aqui
    wag_left = [fr.pop(('wag', 'left'), 0.0) for fr in frames]
    wag_up = [fr.pop(('wag', 'up'), 0.0) for fr in frames]
    acc = [0.0] + [root_z[i + 1] - 2 * root_z[i] + root_z[i - 1] for i in range(1, n - 1)] + [0.0]
    # 1) inercia: la cola "se queda atras" respecto a cadera y saltos.
    #    Muelles rigidos y amortiguados (sin resonancia) y SIN encadenar uno sobre otro:
    #    cada hueso sigue la misma senal con algo mas de retraso.
    drive_up = [-hips_up[i] * 0.8 - acc[i] * 900.0 for i in range(n)]
    drive_left = [-hips_left[i] * 0.9 for i in range(n)]

    def follow(sig, lag):
        if loop:   # dos vueltas para que el bucle enlace sin salto
            return spring(delayed(sig, lag, loop) * 2, k=0.38, damp=0.55)[n:]
        return spring(delayed(sig, lag, loop), k=0.38, damp=0.55)

    # 2) meneo: onda que viaja de la base a la punta (retraso por hueso, amplitud creciente)
    weights = [0.18, 0.22, 0.26, 0.30, 0.34]
    for j, t in enumerate(TAIL):
        lag = 1 + j
        up_t = follow(drive_up, lag)
        left_t = follow(drive_left, lag)
        wl = delayed(wag_left, 2 * j, loop)
        for i in range(n):
            frames[i][(t, 'up')] = frames[i].get((t, 'up'), 0.0) + up_t[i] * 0.35 + wag_up[i] * 0.2
            frames[i][(t, 'left')] = frames[i].get((t, 'left'), 0.0) + left_t[i] * 0.35 + wl[i] * weights[j]
    # cabeza: sigue a la columna con retraso (overlapping)
    sp = [frames[i].get(('spine', 'up'), 0.0) for i in range(n)]
    lagged = spring(delayed(sp, 3, loop), k=0.25, damp=0.6)
    for i in range(n):
        frames[i][('head', 'up')] = frames[i].get(('head', 'up'), 0.0) - (lagged[i] - sp[i]) * 0.6


# -------------------------------------------------------- animaciones ----
def idle(rig):
    """Bucle de ~10.8 s con alma de perro-dragon:
    1) jadea, menea la cola, mira a un lado, ladea la cabeza y olisquea el suelo;
    2) SE CARGA de electricidad (se encoge, tiembla, cola tiesa), DESCARGA de golpe
       (bote con la boca abierta), se mira el lomo sorprendido ("¿eh?"), mira de reojo
       al otro lado, ladea la cabeza con verguenza y se sacude como un perro ("vaya,
       ha pasado sin querer") antes de volver a su sitio."""
    N = 200                                              # fotogramas base (100 = 4 s)
    SLOW = 1.35                                          # idle mas pausado
    CERRADA = 15.0                                       # grados para cerrar la boca del todo
    # balanceo lateral de cadera/columna: con las patas en IK abre y cierra rodillas y codos.
    # Cada criatura puede bajarlo (propiedad 'balanceo' del rig; 1 = como el dino)
    BAL = float(rig.arm.get('balanceo', 1.0))
    # cuanto baja el cuerpo al olfatear/cargarse (un perro olfatea bajando el CUELLO,
    # con las patas delanteras rectas). 1 = como el dino
    AGACHA = float(rig.arm.get('agacha', 1.0))
    OLF = float(rig.arm.get('olfato', 1.0))             # cuanto baja cuello/cabeza al olfatear
    # 'idle_action' en el rig: se separa en 'idle' (bucle tranquilo, 1a mitad) e
    # 'idle_action' (la carga de rayos y el "vaya...", 2a mitad), como las criaturas del juego
    SEPARA = bool(rig.arm.get('idle_action', False))
    COL = float(rig.arm.get('columna', 1.0))            # cuanto se inclina la columna (perro: poco)
    def fn(f):
        t = f / 100                                      # las oscilaciones conservan su periodo
        pant = math.sin(2 * math.pi * t * 16)
        br = math.sin(2 * math.pi * t * 4)
        sway = math.sin(2 * math.pi * t)
        look = track([(0, 0, 'io'), (10, 0, 'io'), (18, 26, 'out'), (30, 24, 'io'), (38, 0, 'io'),
                      (100, 0, 'io')], f)
        tilt = track([(0, 0, 'io'), (20, 0, 'io'), (24, 18, 'back'), (32, 16, 'io'), (36, -14, 'back'),
                      (44, -12, 'io'), (48, 0, 'io'), (100, 0, 'io')], f)
        sniff = track([(0, 0, 'io'), (56, 0, 'io'), (64, 1, 'io'), (84, 1, 'io'), (92, 0, 'io'), (100, 0, 'io')], f)
        nod = math.sin(f * 2.2) * sniff
        panting = 1.0 - sniff
        burst = track([(0, 1, 'io'), (10, 1, 'io'), (14, 0, 'io'), (34, 0, 'io'), (37, 1, 'io'),
                       (49, 1, 'io'), (53, 0, 'io'), (180, 0, 'io'), (184, 1, 'io'), (194, 1, 'io'),
                       (200, 1, 'io')], f)
        if SEPARA:   # cada mitad empieza y acaba jadeando (enlaza idle <-> idle_action)
            if f < 100:
                burst = max(burst, track([(0, 0, 'io'), (90, 0, 'io'), (96, 1, 'io'), (100, 1, 'io')], f))
            else:
                burst = max(burst, track([(100, 1, 'io'), (104, 0, 'io'), (200, 0, 'io')], f))
        # --- segunda parte: carga, descarga y "vaya..."
        charge = track([(0, 0, 'io'), (106, 0, 'io'), (136, 1, 'in'), (140, 1, 'io'), (142, 0, 'out'),
                        (200, 0, 'io')], f)
        zap = track([(0, 0, 'io'), (139, 0, 'io'), (141, 1, 'snap'), (146, 0.35, 'out'), (153, 0, 'io'),
                     (200, 0, 'io')], f)
        mira = track([(0, 0, 'io'), (144, 0, 'io'), (149, 1, 'back'), (158, 1, 'io'), (162, -0.6, 'io'),
                      (170, -0.6, 'io'), (176, 0, 'io'), (200, 0, 'io')], f)    # se mira el lomo / de reojo
        oops = track([(0, 0, 'io'), (156, 0, 'io'), (162, 1, 'out'), (180, 1, 'io'), (192, 0, 'io'),
                      (200, 0, 'io')], f)                                        # cabeza ladeada, verguenza
        sacude = track([(0, 0, 'io'), (164, 0, 'io'), (166, 1, 'out'), (178, 0, 'io'), (200, 0, 'io')], f)             * math.sin(f * 1.9)
        shiver = charge * math.sin(f * 3.3)
        # --- PERSONALIDAD (solo con idle_action): el rayo le asusta, pega un brinco de lado,
        #     aterriza girado, se mira el lomo y luego da una vuelta de perro sobre si mismo
        #     (pasitos) volviendo a su sitio antes de reacomodarse
        brinco = giro = aire = pasos = 0.0
        if SEPARA:
            sacude = 0.0
            brinco = track([(0, 0, 'io'), (140, 0, 'io'), (149, 1, 'out'), (163, 1, 'io'), (192, 0, 'io'),
                            (200, 0, 'io')], f)
            aire = track([(0, 0, 'io'), (140, 0, 'io'), (144.5, 1, 'out'), (149, 0, 'in'), (200, 0, 'io')], f)
            giro = track([(0, 0, 'io'), (146, 0, 'io'), (151, -28, 'out'), (163, -28, 'io'), (192, -360, 'io'),
                          (200, -360, 'io')], f)
            pasos = track([(0, 0, 'io'), (160, 0, 'io'), (164, 1, 'io'), (189, 1, 'io'), (194, 0, 'io'),
                           (200, 0, 'io')], f)
        calma = 1 - max(charge, 0.6 * oops, zap)
        c = {
            ('root', 'locz'): (0.01 * br - 0.04 * sniff - 0.05 * charge) * AGACHA + 0.10 * zap,
            ('feet', 'lift'): 0.07 * zap,
            ('hips', 'up'): (-1.5 * br - 4 * zap) * AGACHA,
            ('hips', 'roll'): (3.5 * sway + 2.0 * shiver - 4 * sacude) * BAL,
            ('hips', 'left'): 2.5 * sway * BAL,
            ('spine', 'up'): 2.5 * br + (-6 * OLF * sniff + 10 * charge + 14 * zap) * COL,
            ('spine', 'roll'): (-3.0 * sway + 2.5 * shiver + 7 * sacude) * BAL,
            ('neck', 'up'): 6.0 - 26 * OLF * sniff - 8 * charge + 16 * zap + 4 * oops,
            ('neck', 'left'): look * 0.45 + 22 * mira,
            ('head', 'left'): look * 0.55 + 6 * sniff * math.sin(f * 0.5) + 30 * mira,
            ('head', 'roll'): tilt + 14 * oops + 10 * sacude + 3 * shiver,
            ('head', 'up'): 4.0 - 18 * OLF * sniff + 5 * nod - 6 * charge + 10 * zap,
            # boca: jadea en rafagas; al cargarse aprieta los dientes; en la descarga se abre de golpe
            ('jaw', 'up'): CERRADA + (-(8 + 5 * pant) - CERRADA) * burst * panting * (1 - charge) - 40 * zap,
            ('wag', 'left'): 30 * math.sin(2 * math.pi * t * 6) * calma + 5 * shiver,
            ('wag', 'up'): 10 + 25 * charge + 30 * zap - 8 * oops,
        }
        if 'brow.L' in rig.arm.data.bones:
            # cejas: bajan y se fruncen al cargarse, se disparan con el susto, y caen con la verguenza
            cz = (-0.028 * charge + 0.022 * zap + 0.018 * mira - 0.010 * oops
                  + 0.012 * min(1.0, abs(look) / 26.0) - 0.008 * sniff)     # tambien en el idle tranquilo
            for s_, sx in (('L', 1), ('R', -1)):
                c[(f'brow.{s_}', 'wz')] = cz
                c[(f'brow.{s_}', 'roll')] = (22 * charge - 12 * zap + 10 * oops + 6 * sniff) * sx
        if SEPARA:
            c[('root', 'wx')] = 0.34 * brinco
            c[('root', 'left')] = giro
            c[('root', 'locz')] += 0.16 * aire
            c[('feet', 'lift')] += 0.10 * aire
            c[('spine', 'roll')] += 6 * aire
            # pasitos durante la vuelta (diagonales alternas, como un trote corto)
            for s_, fase in (('L', 0.0), ('R', 0.5)):
                for tgt, fz in ((f'ik_arm.{s_}', fase), (f'ik_leg.{s_}', fase + 0.5)):
                    ph = (f / 7.0 + fz) % 1.0
                    c[(tgt, 'wz')] = 0.05 * pasos * max(0.0, math.sin(2 * math.pi * ph))
        for s_, sx in (('L', 1), ('R', -1)):
            c[(f'thigh.{s_}', 'fwd')] = -2.0 * sway * sx * BAL
            c[(f'shin.{s_}', 'fwd')] = 3.0 * sway * sx * BAL
            c[(f'arm.{s_}', 'fwd')] = 2.0 * sway * sx * BAL
        return c
    if SEPARA:
        _bake(rig, 'idle_action', round(100 * SLOW), lambda f: fn(100 + f / SLOW), loop=True)
        return _bake(rig, 'idle', round(100 * SLOW), lambda f: fn(f / SLOW), loop=True)
    return _bake(rig, 'idle', round(N * SLOW), lambda f: fn(f / SLOW), loop=True)


def walk(rig):
    """1 s en bucle, paso diagonal: apoyo lento hacia atras, vuelo rapido
    hacia delante levantando la pata; la cadera rebota 2 veces por ciclo y la
    cabeza compensa a contratiempo."""
    N = 25
    def leg(ph):
        # 0..0.6 apoyo (hacia atras), 0.6..1 vuelo (hacia delante y arriba)
        p = ph % 1.0
        if p < 0.6:
            swing = 26 - 52 * _ease('io', p / 0.6)
            lift = 0.0
        else:
            q = (p - 0.6) / 0.4
            swing = -26 + 52 * _ease('io', q)
            lift = math.sin(math.pi * q)
        return swing, lift
    PERRO = bool(rig.arm.get('ik_plano'))
    PASO, ALTO = 0.20, 0.07          # zancada y altura del paso (m) para el paso con IK

    def pata_ik(ph):
        # apoyo: la pata queda CLAVADA en el suelo y se desplaza hacia atras respecto al cuerpo;
        # vuelo: se despega, sube y vuelve hacia delante
        p = ph % 1.0
        if p < 0.6:
            return -PASO / 2 + PASO * _ease('io', p / 0.6), 0.0, 0.0
        q = (p - 0.6) / 0.4
        return PASO / 2 - PASO * _ease('io', q), ALTO * math.sin(math.pi * q), math.sin(math.pi * q)

    def fn(f):
        t = f / N
        bob = math.cos(2 * math.pi * t * 2)
        c = {('root', 'locz'): 0.03 * bob, ('hips', 'roll'): 5 * math.sin(2 * math.pi * t),
             ('spine', 'roll'): -4 * math.sin(2 * math.pi * t), ('spine', 'left'): 4 * math.sin(2 * math.pi * t + 0.6),
             ('head', 'up'): -5 * bob + 4, ('neck', 'up'): 3 * bob + 6, ('head', 'left'): -3 * math.sin(2 * math.pi * t),
             ('jaw', 'up'): -10 - 4 * math.sin(2 * math.pi * t * 4),          # trota jadeando
             ('wag', 'left'): 18 * math.sin(2 * math.pi * t * 4), ('wag', 'up'): 16,   # cola alta y contenta
             ('ik', 'legs'): 0.0, ('ik', 'arms'): 0.0}                               # al andar mandan las patas (FK)
        if PERRO:
            # paso con IK: las patas se colocan en el suelo y las piernas se doblan solas
            c[('ik', 'legs')] = 1.0
            c[('ik', 'arms')] = 1.0
            c[('root', 'locz')] = 0.012 * bob
            c[('hips', 'roll')] = 2 * math.sin(2 * math.pi * t)
            c[('spine', 'roll')] = -1.5 * math.sin(2 * math.pi * t)
            for s, ph_b, ph_f in (('L', 0.0, 0.5), ('R', 0.5, 0.0)):
                y, z, k = pata_ik(t + ph_b)
                c[(f'ik_leg.{s}', 'wy')] = y
                c[(f'ik_leg.{s}', 'wz')] = z
                y, z, k = pata_ik(t + ph_f)
                c[(f'ik_arm.{s}', 'wy')] = y
                c[(f'ik_arm.{s}', 'wz')] = z
                c[(f'hand.{s}', 'fwd')] = 8 * k           # al despegar, la mano no arrastra los dedos
            return c
        for s, ph_b, ph_f in (('L', 0.0, 0.5), ('R', 0.5, 0.0)):
            sw, lift = leg(t + ph_b)
            c[(f'thigh.{s}', 'fwd')] = sw
            c[(f'shin.{s}', 'fwd')] = -30 * lift - 6
            c[(f'foot.{s}', 'fwd')] = 22 * lift + 4
            sw, lift = leg(t + ph_f)
            c[(f'arm.{s}', 'fwd')] = sw * 0.9
            c[(f'forearm.{s}', 'fwd')] = 28 * lift
            c[(f'hand.{s}', 'fwd')] = -20 * lift
        return c
    return _bake(rig, 'walk', N, fn, loop=True)


def attack0(rig):
    """2 s: se agazapa GRUÑENDO con el culete en alto (anticipacion), salta con
    la boca muy abierta, CIERRA de golpe y sacude la cabeza como un perro con su
    juguete; vuelve con rebote."""
    N = 50
    if rig.arm.get('ik_plano'):
        return _bake(rig, 'attack0', 100, lambda f: _attack_perro(rig, f), loop=False)
    def fn(f):
        K = lambda keys: track(keys, f)
        growl = K([(0, 0, 'io'), (4, 1, 'io'), (12, 1, 'io'), (14, 0, 'io'), (50, 0, 'io')])
        planted = K([(0, 1, 'io'), (13, 1, 'io'), (15, 0, 'io'), (22, 0, 'io'), (26, 1, 'io'), (50, 1, 'io')])
        c = {
            ('ik', 'legs'): planted, ('ik', 'arms'): planted,   # en el aire las patas van libres
            ('wag', 'up'): K([(0, 8, 'io'), (12, 26, 'io'), (19, -6, 'out'), (34, 0, 'io'), (50, 8, 'io')]),
            ('wag', 'left'): 6 * math.sin(f * 2.4) * growl,      # cola tiesa que vibra al gruñir
            ('root', 'locy'): K([(0, 0, 'io'), (12, -0.12, 'io'), (19, 0.62, 'out'), (34, 0.58, 'io'), (50, 0, 'io')]),
            ('root', 'locz'): K([(0, 0, 'io'), (12, -0.08, 'io'), (16, 0.22, 'out'), (20, 0.0, 'in'), (24, -0.03, 'out'),
                                 (28, 0, 'io'), (50, 0, 'io')]),
            # agazapado: pecho abajo y culete arriba, cabeza baja mirando al objetivo
            ('hips', 'up'): K([(0, 0, 'io'), (12, -12, 'io'), (19, 6, 'out'), (30, -2, 'io'), (50, 0, 'back')]),
            ('spine', 'up'): K([(0, 0, 'io'), (12, -6, 'io'), (19, -10, 'out'), (30, -4, 'io'), (50, 0, 'back')]),
            ('neck', 'up'): K([(0, 0, 'io'), (12, 8, 'io'), (19, -18, 'out'), (26, -10, 'io'), (50, 0, 'back')]),
            ('head', 'up'): K([(0, 0, 'io'), (12, -6, 'io'), (19, -14, 'out'), (24, -8, 'io'), (50, 0, 'back')]),
            # gruñido: labios tensos (boca casi cerrada temblando), se abre del todo en el salto
            ('jaw', 'up'): K([(0, -4, 'io'), (8, -8, 'io'), (13, -10, 'io'), (17, -46, 'out'), (19, -48, 'io'), (21, 2, 'snap'),
                              (24, -3, 'out'), (34, -2, 'io'), (40, -10, 'out'), (50, -4, 'io')]),
            ('head', 'left'): K([(0, 0, 'io'), (21, 0, 'io'), (24, 26, 'out'), (27, -24, 'io'), (30, 20, 'io'),
                                 (33, -12, 'io'), (36, 0, 'io'), (50, 0, 'io')]),
            ('head', 'roll'): K([(0, 0, 'io'), (21, 0, 'io'), (24, -16, 'out'), (27, 16, 'io'), (30, -10, 'io'),
                                 (36, 0, 'io'), (50, 0, 'io')]),
            ('spine', 'left'): K([(0, 0, 'io'), (22, 0, 'io'), (25, -10, 'out'), (28, 9, 'io'), (31, -6, 'io'),
                                  (36, 0, 'io'), (50, 0, 'io')]),
        }
        crouch = K([(0, 0, 'io'), (12, 1, 'io'), (17, -0.6, 'out'), (24, 0.2, 'in'), (30, 0, 'io'), (50, 0, 'io')])
        reach = K([(0, 0, 'io'), (12, -0.3, 'io'), (18, 1, 'out'), (26, 0.2, 'io'), (50, 0, 'io')])
        for s in ('L', 'R'):
            c[(f'thigh.{s}', 'fwd')] = 18 * crouch - 22 * reach * (reach < 0) - 10 * max(reach, 0)
            c[(f'shin.{s}', 'fwd')] = -28 * max(crouch, 0)
            c[(f'arm.{s}', 'fwd')] = -10 * crouch + 34 * max(reach, 0)
            c[(f'forearm.{s}', 'fwd')] = 22 * max(crouch, 0) - 10 * max(reach, 0)
        return c
    return _bake(rig, 'attack0', N, fn, loop=False)


def _attack_perro(rig, f):
    """Abalanzarse a por una presa en el suelo. TIEMPOS MEDIDOS en el video de referencia
    (seguimiento de la silueta fotograma a fotograma, 4 s; aqui a 25 fps):
      0.00-0.25 s  echa el peso atras (retrocede ~0.11 largos) y se agazapa
      0.25-0.62 s  quieto agazapado, grunendo
      0.62-0.71 s  empuja hacia delante sin despegar
      0.71 s       despega; 0.92-1.04 s punto mas alto; 1.08 s toca el suelo (delanteras)
      1.08-1.33 s  de morro contra la presa, culete en alto; 1.42 s ya agazapado sobre ella
      1.42-2.20 s  sujeta la presa abajo, tironeando y sacudiendo en corto
      2.20-3.40 s  recula despacio hasta su sitio
      3.40-4.00 s  quieto, plantado."""
    K = lambda keys: track(keys, f)
    cejas = 'brow.L' in rig.arm.data.bones
    T = lambda t: t * 25.0
    AV = [(0, 0, 'io'), (T(0.25), -0.28, 'out'), (T(0.62), -0.33, 'io'), (T(0.71), 0.0, 'in'),
          (T(0.79), 0.48, 'lin'), (T(0.92), 0.80, 'lin'), (T(1.04), 0.92, 'lin'), (T(1.12), 1.20, 'lin'),
          (T(1.25), 1.37, 'out'), (T(1.42), 1.40, 'io'), (T(2.20), 1.40, 'io')]
    for t_, p_ in ((2.42, 0.71), (2.58, 0.53), (2.71, 0.47), (2.83, 0.36), (2.96, 0.28), (3.08, 0.16),
                   (3.21, 0.09), (3.29, 0.03), (3.42, 0.0)):
        AV.append((T(t_), 1.40 * p_, 'io'))
    AV.append((T(4.0), 0.0, 'io'))
    avance = K(AV)
    av_at = lambda ff: track(AV, ff)
    vuelo = K([(0, 0, 'io'), (T(0.71), 0, 'io'), (T(0.79), 0.45, 'out'), (T(0.92), 1, 'out'), (T(1.04), 0.97, 'io'),
               (T(1.10), 0, 'in'), (T(4.0), 0, 'io')])
    aga = K([(0, 0, 'io'), (T(0.25), 1.0, 'io'), (T(0.62), 1.1, 'io'), (T(0.71), 0.5, 'out'), (T(0.79), -0.2, 'out'),
             (T(1.10), 0.3, 'io'), (T(1.42), 1.0, 'in'), (T(2.20), 1.0, 'io'), (T(2.45), 0.35, 'io'),
             (T(3.42), 0.3, 'io'), (T(3.75), 0, 'io'), (T(4.0), 0, 'io')])
    estira = K([(0, 0, 'io'), (T(0.67), 0, 'io'), (T(0.79), 1, 'out'), (T(1.00), 1, 'io'), (T(1.10), 0.2, 'in'),
                (T(1.25), 0, 'io'), (T(4.0), 0, 'io')])
    morro = K([(0, 0, 'io'), (T(0.71), 0, 'io'), (T(0.79), -0.4, 'out'), (T(0.92), 0, 'io'), (T(1.12), 1, 'in'),
               (T(1.29), 1, 'io'), (T(1.42), 0.55, 'io'), (T(2.20), 0.5, 'io'), (T(2.45), 0, 'io'), (T(4.0), 0, 'io')])
    sube = K([(0, 0, 'io'), (T(0.67), 0, 'io'), (T(0.75), 1, 'out'), (T(0.92), 0, 'io'), (T(4.0), 0, 'io')])
    del_aire = K([(0, 0, 'io'), (T(0.71), 0, 'io'), (T(0.79), 1, 'out'), (T(1.04), 0.8, 'io'), (T(1.10), 0, 'in'),
                  (T(4.0), 0, 'io')])
    tra_aire = K([(0, 0, 'io'), (T(0.71), 0, 'io'), (T(0.79), 1, 'out'), (T(1.12), 0.7, 'io'), (T(1.33), 0.5, 'io'),
                  (T(1.42), 0, 'in'), (T(4.0), 0, 'io')])
    gru = K([(0, 0, 'io'), (T(0.15), 1, 'io'), (T(0.65), 1, 'io'), (T(0.75), 0, 'io'), (T(2.2), 0, 'io'),
             (T(2.4), 0.5, 'io'), (T(3.3), 0.5, 'io'), (T(3.5), 0, 'io'), (T(4.0), 0, 'io')])
    sac = K([(0, 0, 'io'), (T(1.45), 0, 'io'), (T(1.55), 1, 'out'), (T(2.15), 1, 'io'), (T(2.25), 0, 'io'),
             (T(4.0), 0, 'io')])
    rec = K([(0, 0, 'io'), (T(2.20), 0, 'io'), (T(2.30), 1, 'io'), (T(3.30), 1, 'io'), (T(3.40), 0, 'io'),
             (T(4.0), 0, 'io')])
    jadeo = K([(0, 0, 'io'), (T(3.3), 0, 'io'), (T(3.5), 1, 'io'), (T(4.0), 1, 'io')])
    trem = math.sin(f * 3.1) * gru
    w0 = f - T(1.5)
    c = {
        ('ik', 'legs'): 1.0, ('ik', 'arms'): 1.0,
        ('root', 'locy'): avance,
        ('root', 'locz'): -0.07 * aga + 0.62 * vuelo,
        ('hips', 'up'): -5 * aga + 12 * sube - 10 * morro,
        ('spine', 'up'): -3 * aga - 2 * estira - 4 * morro,
        ('neck', 'up'): -8 * aga - 6 * estira - 11 * morro + 6 * jadeo + 6 * K([(0, 0, 'io'), (T(2.2), 0, 'io'), (T(2.45), 1, 'io'), (T(3.4), 1, 'io'), (T(3.7), 0, 'io'), (T(4.0), 0, 'io')]),
        ('head', 'up'): 9 * aga - 2 * estira - 2 * morro + 2 * trem,
        ('head', 'left'): 14 * sac * math.sin(w0),
        ('head', 'roll'): -10 * sac * math.sin(w0 + 0.4),
        ('neck', 'left'): 8 * sac * math.sin(w0 - 0.5),
        ('spine', 'left'): -4 * sac * math.sin(w0 - 1.0),
        ('jaw', 'up'): K([(0, 12, 'io'), (T(0.15), 4, 'io'), (T(0.67), 4, 'io'), (T(0.79), -40, 'out'),
                          (T(1.04), -52, 'io'), (T(1.12), 14, 'snap'), (T(2.20), 12, 'io'), (T(2.35), -8, 'out'),
                          (T(2.5), -4, 'io'), (T(3.3), -4, 'io'), (T(3.55), -10, 'io'), (T(4.0), -10, 'io')])
                     - 2 * trem - 4 * jadeo * math.sin(f * 1.6),
        ('wag', 'up'): K([(0, 12, 'io'), (T(0.6), 30, 'io'), (T(0.8), 6, 'out'), (T(1.0), 0, 'io'),
                          (T(1.2), 34, 'out'), (T(2.2), 24, 'io'), (T(3.0), 14, 'io'), (T(4.0), 12, 'io')]),
        ('wag', 'left'): 5 * trem + 14 * sac * math.sin(f * 1.3),
    }
    # ARRASTRE DE LAS PATAS (como en el video): al despegar las patas se quedan ATRAS del cuerpo
    # (el cuerpo sale primero) y luego las delanteras se lanzan hacia delante para aterrizar;
    # las traseras salen estiradas hacia atras y se recogen bajo el cuerpo antes de tocar el suelo.
    # (Y+ = atras, Y- = delante; metros respecto a su sitio en el cuerpo)
    del_y = K([(0, 0, 'io'), (T(0.71), 0, 'io'), (T(0.79), 0.20, 'out'), (T(0.86), 0.12, 'io'),
               (T(0.98), -0.52, 'io'), (T(1.06), -0.40, 'io'), (T(1.12), 0, 'in'), (T(4.0), 0, 'io')])
    tra_y = K([(0, 0, 'io'), (T(0.67), 0, 'io'), (T(0.79), 0.48, 'out'), (T(0.92), 0.40, 'io'),
               (T(1.12), 0.12, 'io'), (T(1.33), 0.05, 'io'), (T(1.42), 0, 'in'), (T(4.0), 0, 'io')])
    mano = K([(0, 0, 'io'), (T(0.71), 0, 'io'), (T(0.79), -45, 'out'), (T(0.92), -40, 'io'),
              (T(1.02), -15, 'io'), (T(1.10), 0, 'io'), (T(4.0), 0, 'io')])   # las manos cuelgan y luego se abren
    for s_ in ('L', 'R'):
        # al lanzarlas hacia delante tambien SUBEN (casi a la altura del morro, como en el video)
        c[(f'ik_arm.{s_}', 'wz')] = 0.52 * del_aire + 0.14 * max(0.0, -del_y / 0.52)
        c[(f'ik_arm.{s_}', 'wy')] = del_y
        c[(f'hand.{s_}', 'fwd')] = mano
        c[(f'ik_leg.{s_}', 'wz')] = 0.50 * tra_aire
        c[(f'ik_leg.{s_}', 'wy')] = tra_y
    P = T(0.40)                                   # cada pata da un paso cada 0.4 s
    F0, F1 = T(2.20), T(3.42)
    SW = 0.45                                     # fraccion del paso en el aire
    def pie(ph):
        if f < F0 or f > F1 + P:
            return 0.0, 0.0
        k = math.floor((f - F0) / P - ph)
        t0 = F0 + (k + ph) * P
        t1 = t0 + P
        cl = lambda tt: av_at(max(F0, min(F1, tt)))
        a0 = (cl(t0) + cl(t1)) / 2              # apoyo de este paso (centrado bajo el cuerpo)
        a1 = (cl(t1) + cl(t1 + P)) / 2          # apoyo del siguiente
        u = (f - t0) / P
        if u < 1 - SW:
            pos, alto = a0, 0.0                   # apoyada: no se mueve en el suelo
        else:
            q = (u - (1 - SW)) / SW
            pos = a0 + (a1 - a0) * _ease('io', q)
            alto = 0.05 * math.sin(math.pi * q)
        return -(pos - avance), alto              # Y+ = atras respecto al cuerpo
    for s_, fz in (('L', 0.0), ('R', 0.5)):
        for tgt, ph in ((f'ik_arm.{s_}', fz), (f'ik_leg.{s_}', fz + 0.5)):
            y_, z_ = pie(ph)
            c[(tgt, 'wy')] = c.get((tgt, 'wy'), 0.0) + y_
            c[(tgt, 'wz')] = c.get((tgt, 'wz'), 0.0) + z_
    if cejas:
        for s_, sx in (('L', 1), ('R', -1)):
            c[(f'brow.{s_}', 'wz')] = -0.026 * max(gru, sac) + 0.008 * estira
            c[(f'brow.{s_}', 'roll')] = (26 * max(gru, sac, 0.6 * estira)) * sx
    return c


def impact(rig):
    """2 s: el golpe le echa atras con un gañido (boca abierta), la cola se
    esconde, y luego se SACUDE como un perro mojado, de la cabeza a la cola."""
    N = 50
    def fn(f):
        K = lambda keys: track(keys, f)
        hit = K([(0, 0, 'io'), (3, 1, 'out'), (9, 0.7, 'io'), (18, 0, 'io'), (50, 0, 'io')])
        shake = K([(0, 0, 'io'), (20, 0, 'io'), (24, 1, 'out'), (38, 0.6, 'io'), (46, 0, 'io'), (50, 0, 'io')])
        osc = math.sin(f * 2.1) * shake               # sacudida de perro mojado
        osc_late = math.sin((f - 2) * 2.1) * shake     # el cuerpo va detras de la cabeza
        c = {('root', 'locy'): -0.32 * K([(0, 0, 'io'), (4, 1, 'out'), (18, 0.4, 'io'), (30, 0, 'io'), (50, 0, 'io')]),
             ('root', 'locz'): -0.05 * hit,
             ('hips', 'up'): 8 * hit, ('spine', 'up'): 16 * hit, ('neck', 'up'): 26 * hit, ('head', 'up'): 22 * hit,
             ('head', 'roll'): 14 * hit + 34 * osc, ('neck', 'roll'): 18 * osc, ('spine', 'roll'): -6 * hit + 22 * osc_late,
             ('hips', 'roll'): 14 * math.sin((f - 4) * 2.1) * shake,
             ('jaw', 'up'): -4 - 30 * K([(0, 0, 'io'), (3, 1, 'out'), (10, 0.5, 'io'), (20, 0, 'io'), (50, 0, 'io')]),
             ('wag', 'up'): -30 * K([(0, 0, 'io'), (4, 1, 'out'), (18, 1, 'io'), (26, 0, 'io'), (50, 0, 'io')]),
             ('wag', 'left'): 26 * math.sin((f - 6) * 2.1) * shake}
        for s in ('L', 'R'):
            c[(f'thigh.{s}', 'fwd')] = 14 * hit
            c[(f'shin.{s}', 'fwd')] = -20 * max(hit, 0)
            c[(f'arm.{s}', 'fwd')] = -16 * hit
            c[(f'forearm.{s}', 'fwd')] = 18 * max(hit, 0)
        return c
    return _bake(rig, 'impact', N, fn, loop=False)


def victory(rig):
    """3 s de perro feliz: REVERENCIA DE JUEGO (patas delanteras abajo, culete
    arriba, cola a tope), dos LADRIDOS con rebote de cabeza, y saltitos de
    alegria sobre las cuatro patas antes de volver a su sitio."""
    N = 75
    def fn(f):
        K = lambda keys: track(keys, f)
        bow = K([(0, 0, 'io'), (6, -0.15, 'io'), (14, 1, 'back'), (40, 1, 'io'), (46, 0, 'io'), (75, 0, 'io')])
        bark = 0.0
        for b0 in (20, 30):                               # dos ladridos
            bark = max(bark, K([(0, 0, 'io'), (b0, 0, 'io'), (b0 + 2, 1, 'out'), (b0 + 5, 0, 'in'), (75, 0, 'io')]))
        hops = 0.0
        for h0 in (48, 56, 64):                           # saltitos felices
            hops = max(hops, K([(0, 0, 'io'), (h0, 0, 'io'), (h0 + 3, 1, 'out'), (h0 + 6, 0, 'in'), (75, 0, 'io')]))
        wag_amp = K([(0, 10, 'io'), (12, 34, 'out'), (70, 34, 'io'), (75, 22, 'io')])
        c = {('root', 'locz'): -0.10 * max(bow, 0) + 0.20 * hops,
             ('root', 'locy'): -0.06 * max(bow, 0),
             ('hips', 'up'): -24 * bow, ('spine', 'up'): -10 * bow + 4 * bark,
             ('neck', 'up'): 18 * bow + 10 * bark + 8 * hops, ('head', 'up'): 6 * bow + 12 * bark,
             ('head', 'roll'): 10 * math.sin(f * 0.35) * max(bow, 0),
             ('jaw', 'up'): -10 - 36 * bark - 14 * hops - 6 * math.sin(f * 1.4) * (1 - bark),
             ('wag', 'left'): wag_amp * math.sin(f * 1.3), ('wag', 'up'): 22,
             ('feet', 'lift'): 0.20 * hops,                      # en los saltitos los pies despegan
             ('ik', 'arms'): 1.0 - max(bow, 0)}                  # en la reverencia los brazos se estiran libres
        for s, sx in (('L', 1), ('R', -1)):
            # en la reverencia los brazos se estiran al frente y el pecho baja
            c[(f'arm.{s}', 'fwd')] = 44 * max(bow, 0) + 16 * hops
            c[(f'forearm.{s}', 'fwd')] = -20 * max(bow, 0) - 20 * hops
            c[(f'hand.{s}', 'fwd')] = 12 * max(bow, 0)
            c[(f'thigh.{s}', 'fwd')] = 6 * max(bow, 0) - 14 * hops
            c[(f'shin.{s}', 'fwd')] = -10 * hops
        return c
    return _bake(rig, 'victory', N, fn, loop=False)


def idle_action_seedance(rig, nombre='idle_action_seedance'):
    """4 s copiados del video de referencia (Seedance), poses y ritmo:
    0-1 s se agacha y se tensa (cabeza baja, patas flexionadas, cejas fruncidas);
    1-2.4 s carga agachado y temblando; 2.45 s DESCARGA: salta encabritado hacia arriba
    (pecho primero, boca abierta, cejas arriba, cola colgando); 2.6-3.3 s en el aire
    recogiendo las patas; 3.35 s aterriza absorbiendo; 3.5-4 s se recoloca mirando al frente."""
    N = 100                                   # 25 fps
    CERRADA = 15.0
    cejas = 'brow.L' in rig.arm.data.bones
    def fn(f):
        agacha = track([(0, 0, 'io'), (25, 1, 'io'), (60, 1, 'io'), (62, -0.4, 'out'), (70, -0.2, 'io'),
                        (83, 0, 'io'), (87, 0.8, 'out'), (100, 0, 'io')], f)
        aire = track([(0, 0, 'io'), (59, 0, 'io'), (65, 1, 'out'), (75, 0.85, 'io'), (84, 0, 'in'), (100, 0, 'io')], f)
        encabrita = track([(0, 0, 'io'), (60, 0, 'io'), (64, 1, 'out'), (72, 0.5, 'io'), (80, 0, 'io'),
                           (84, -0.3, 'io'), (90, 0, 'io'), (100, 0, 'io')], f)
        susto = track([(0, 0, 'io'), (60, 0, 'io'), (62, 1, 'snap'), (80, 1, 'io'), (92, 0.45, 'io'), (100, 0, 'io')], f)
        carga = track([(0, 0, 'io'), (20, 0, 'io'), (45, 1, 'in'), (60, 1, 'io'), (62, 0, 'out'), (100, 0, 'io')], f)
        tiembla = carga * math.sin(f * 3.3)
        fr = 1 - min(1.0, max(agacha, 0.0))   # cuanto puede jadear (solo de pie)
        c = {
            ('ik', 'legs'): 1.0, ('ik', 'arms'): 1.0,
            ('root', 'locz'): -0.09 * agacha + 0.32 * aire,
            ('feet', 'lift'): 0.30 * aire,            # las patas suben casi como el cuerpo (no se estiran)
            ('hips', 'up'): 6 * encabrita,
            ('hips', 'roll'): 2.0 * tiembla,
            ('spine', 'up'): 18 * encabrita - 2 * agacha,
            ('spine', 'roll'): 2.5 * tiembla,
            ('neck', 'up'): 4 - 14 * max(agacha, 0) + 10 * susto * (1 - 0.5 * max(agacha, 0)),
            ('head', 'up'): 3 + 8 * max(agacha, 0) + 3 * susto - 6 * encabrita + 2 * tiembla,
            ('head', 'roll'): 3 * tiembla,
            ('jaw', 'up'): CERRADA - 45 * susto + (-8 - CERRADA) * (1 - susto) * fr * (1 if f > 90 else 0),
            ('wag', 'left'): 6 * tiembla + 12 * math.sin(f * 0.6) * (1 - carga) * (1 - aire),
            ('wag', 'up'): 18 + 22 * carga - 30 * aire,
        }
        for s_, sx in (('L', 1), ('R', -1)):
            # en el aire: recoge las patas y PATALEA (delanteras y traseras alternas, como en el video)
            fa = 0.0 if s_ == 'L' else math.pi
            W = 1.45                                   # pataleo rapido (~0.17 s por patada)
            pat = math.sin(f * W + fa)
            c[(f'ik_arm.{s_}', 'wz')] = 0.08 * encabrita * (1 if aire > 0.05 else 0) + aire * (0.09 + 0.07 * pat)
            c[(f'ik_arm.{s_}', 'wy')] = aire * (-0.05 - 0.12 * math.cos(f * W + fa))
            c[(f'ik_leg.{s_}', 'wz')] = aire * (0.08 + 0.06 * math.sin(f * W + fa + 1.6))
            c[(f'ik_leg.{s_}', 'wy')] = aire * (-0.06 - 0.10 * math.cos(f * W + fa + 1.6))
            c[(f'hand.{s_}', 'fwd')] = aire * (-25 + 22 * pat)     # las manos 'reman' con cada patada
            if cejas:
                # preparacion: cejas muy bajas y fruncidas (ojos entornados); el susto solo
                # las levanta un instante y vuelven enseguida
                sorpresa = track([(0, 0, 'io'), (60, 0, 'io'), (62, 1, 'snap'), (70, 0, 'io'), (100, 0, 'io')], f)
                c[(f'brow.{s_}', 'wz')] = -0.030 * carga + 0.022 * sorpresa
                c[(f'brow.{s_}', 'roll')] = (28 * carga - 6 * sorpresa) * sx
        return c
    return _bake(rig, nombre, N, fn, loop=True)



# ======================================================================================
#  ATAQUES ESPECIALES del perro-dragon (copiados de videos de referencia, tiempos medidos)
# ======================================================================================
def _comun_perro(rig, f, c, gru=0.0, tiembla=0.0, ojos_cerr=0.0, sorpresa=0.0):
    """cejas y temblor compartidos"""
    if 'brow.L' in rig.arm.data.bones:
        CF = float(rig.arm.get('cejas_fuerza', 1.0))     # cada criatura: cuanto se mueven las cejas
        for s_, sx in (('L', 1), ('R', -1)):
            c[(f'brow.{s_}', 'wz')] = (-0.026 * max(gru, ojos_cerr) + 0.03 * sorpresa) * CF
            c[(f'brow.{s_}', 'roll')] = (26 * max(gru, ojos_cerr) - 8 * sorpresa) * sx * CF
    tr = math.sin(f * 3.3) * tiembla
    c[('hips', 'roll')] = c.get(('hips', 'roll'), 0.0) + 2.5 * tr
    c[('spine', 'roll')] = c.get(('spine', 'roll'), 0.0) + 3.0 * tr
    c[('head', 'roll')] = c.get(('head', 'roll'), 0.0) + 2.0 * tr
    return c



MAPAS_ATAQUE = {'ataque_latido': [(0, 0), (0.25, 0.67), (0.9, 2.17), (1.55, 5.0), (1.65, 5.17), (2.1, 5.83), (2.45, 6.5), (3.0, 8.0)], 'ataque_pisoton': [(0, 0), (0.45, 1.5), (0.65, 1.83), (1.15, 3.17), (1.3, 3.5), (1.55, 4.0), (2.05, 5.67), (2.5, 6.5), (3.0, 8.0)], 'ataque_sobrecarga': [(0, 0), (0.95, 2.2), (1.05, 2.33), (1.85, 3.67), (2.1, 4.17), (3.0, 6.5), (3.35, 7.2), (4.0, 8.0)]}


def _video_t(nombre, t):
    """tiempo del juego -> tiempo del video de referencia (lineal a trozos)"""
    m = MAPAS_ATAQUE[nombre]
    for (a0, v0), (a1, v1) in zip(m, m[1:]):
        if t <= a1:
            return v0 + (v1 - v0) * (t - a0) / max(a1 - a0, 1e-6)
    return m[-1][1]


def ataque_latido(rig):
    """LATIDO TORMENTA. Tiempos 1:1 del video de referencia (8 s, 25 fps):
    0.0-0.5  baja la cabeza y se agazapa un poco
    0.67     el nucleo del pecho empieza a brillar; 1.0-2.17 las venas se encienden poco a poco
    2.17-5.0 cargado del todo: muy agazapado, gruñendo con los dientes, temblando
    5.0-5.17 se yergue: pecho fuera, patas estiradas, cabeza arriba y boca abierta
    5.17-5.83 DISPARA el rayo al frente
    5.83-6.5 retroceso: cabeza abajo, ojos cerrados, agazapado y 'vacio'
    6.67-8.0 se va levantando poco a poco, jadeando."""
    T = lambda t: t * 25.0
    def fn(f):
        K = lambda keys: track(keys, f)
        aga = K([(0, 0, 'io'), (T(0.5), 0.35, 'io'), (T(1.0), 0.5, 'io'), (T(2.17), 0.85, 'io'), (T(5.0), 0.95, 'io'),
                 (T(5.17), -0.45, 'out'), (T(5.75), -0.4, 'io'), (T(6.0), 1.1, 'out'), (T(6.5), 1.0, 'io'),
                 (T(7.4), 0.45, 'io'), (T(8.0), 0.3, 'io')])
        carga = K([(0, 0, 'io'), (T(0.67), 0, 'io'), (T(2.17), 0.8, 'in'), (T(5.0), 1.0, 'io'), (T(5.17), 0, 'out'), (T(8.0), 0, 'io')])
        pecho = K([(0, 0, 'io'), (T(5.0), 0, 'io'), (T(5.17), 1, 'out'), (T(5.75), 1, 'io'), (T(5.9), 0, 'io'), (T(8.0), 0, 'io')])
        vacio = K([(0, 0, 'io'), (T(5.83), 0, 'io'), (T(6.0), 1, 'out'), (T(6.6), 1, 'io'), (T(7.5), 0.3, 'io'), (T(8.0), 0.2, 'io')])
        jadeo = K([(0, 0, 'io'), (T(6.5), 0, 'io'), (T(6.8), 1, 'io'), (T(8.0), 1, 'io')])
        av = K([(0, 0, 'io'), (T(5.83), 0, 'io'), (T(6.0), -0.10, 'out'), (T(8.0), -0.10, 'io')])
        c = {
            ('ik', 'legs'): 1.0, ('ik', 'arms'): 1.0,
            ('root', 'locy'): av,
            ('root', 'locz'): -0.08 * max(aga, 0) + 0.06 * pecho,
            ('hips', 'up'): -4 * max(aga, 0) + 12 * pecho,
            ('spine', 'up'): -3 * max(aga, 0) + 12 * pecho,
            ('neck', 'up'): -10 * max(aga, 0) + 22 * pecho - 12 * vacio + 6 * jadeo,
            ('head', 'up'): 7 * max(aga, 0) + 10 * pecho - 8 * vacio,
            ('jaw', 'up'): K([(0, 12, 'io'), (T(1.0), 8, 'io'), (T(2.17), 2, 'io'), (T(5.0), -4, 'io'), (T(5.17), -50, 'out'),
                              (T(5.75), -52, 'io'), (T(6.0), -16, 'io'), (T(6.6), -10, 'io'), (T(8.0), -12, 'io')])
                         - 5 * jadeo * math.sin(f * 1.7),
            ('wag', 'up'): 12 + 20 * carga + 14 * pecho - 18 * vacio,
            ('wag', 'left'): 4 * math.sin(f * 2.6) * carga + 6 * jadeo * math.sin(f * 0.5),
        }
        for s_ in ('L', 'R'):
            c[(f'ik_arm.{s_}', 'wy')] = av
            c[(f'ik_leg.{s_}', 'wy')] = av
        return _comun_perro(rig, f, c, gru=carga, tiembla=0.15 + 0.9 * carga, ojos_cerr=max(carga, vacio), sorpresa=0.4 * pecho)
    return _bake(rig, 'ataque_latido', 75, lambda f: fn(25.0 * _video_t('ataque_latido', f / 25.0)), loop=False)


def ataque_pisoton(rig):
    """PISOTON TRUENO. Tiempos 1:1 del video (8 s):
    0.0-0.5  se agazapa con el peso atras, venas encendidas
    0.5-1.5  muy agazapado, cabeza a ras, cogiendo impulso
    1.5-1.83 se ERGUE de golpe sobre las patas traseras
    1.83-3.17 erguido, delanteras recogidas al pecho, mirando al frente, aguantando
    3.17-3.5 se deja caer hacia delante
    3.5      GOLPE contra el suelo: anillo de rayos y rayos alrededor (3.5-4.1)
    4.0-5.7  aguanta agazapado con la cabeza abajo, entre el polvo
    5.83-6.5 se levanta y se sacude el polvo
    6.67-8.0 de pie, jadeando con la boca abierta."""
    T = lambda t: t * 25.0
    ERG = float(rig.arm.get('erguir', 1.0))            # cuanto se pone de pie (cuerpos largos: menos)
    def fn(f):
        K = lambda keys: track(keys, f)
        aga = K([(0, 0, 'io'), (T(0.5), 0.8, 'io'), (T(1.5), 1.0, 'io'), (T(1.67), -0.2, 'out'), (T(3.3), -0.2, 'io'),
                 (T(3.5), 1.2, 'in'), (T(4.0), 1.05, 'io'), (T(5.67), 0.95, 'io'), (T(6.33), 0.15, 'io'), (T(8.0), 0, 'io')])
        alza = K([(0, 0, 'io'), (T(1.5), 0, 'io'), (T(1.83), 1, 'out'), (T(3.17), 1, 'io'), (T(3.33), 0.55, 'in'),
                  (T(3.5), 0, 'in'), (T(8.0), 0, 'io')])
        cae = K([(0, 0, 'io'), (T(3.17), 0, 'io'), (T(3.33), 1, 'in'), (T(3.5), 0, 'in'), (T(8.0), 0, 'io')])
        golpe = K([(0, 0, 'io'), (T(3.45), 0, 'io'), (T(3.52), 1, 'out'), (T(3.9), 0, 'io'), (T(8.0), 0, 'io')])
        cabeza_abajo = K([(0, 0, 'io'), (T(3.5), 0, 'io'), (T(3.6), 1, 'out'), (T(5.67), 1, 'io'), (T(6.0), 0, 'io'), (T(8.0), 0, 'io')])
        sacude = K([(0, 0, 'io'), (T(5.9), 0, 'io'), (T(6.0), 1, 'io'), (T(6.55), 0, 'io'), (T(8.0), 0, 'io')])
        jadeo = K([(0, 0, 'io'), (T(6.5), 0, 'io'), (T(6.8), 1, 'io'), (T(8.0), 1, 'io')])
        w0 = (f - T(5.9)) * 2.6
        c = {
            ('ik', 'legs'): 1.0, ('ik', 'arms'): 1.0,
            ('root', 'locy'): K([(0, 0, 'io'), (T(0.5), -0.06, 'io'), (T(1.5), -0.06, 'io'), (T(3.5), 0.10, 'in'), (T(8.0), 0.10, 'io')]),
            ('root', 'locz'): -0.08 * aga + 0.10 * alza * ERG - 0.05 * golpe,
            ('hips', 'up'): -4 * aga + 40 * alza * ERG + 18 * cae * ERG - 6 * golpe,
            ('spine', 'up'): -3 * aga + 14 * alza,
            ('neck', 'up'): -9 * aga - 4 * alza - 14 * cabeza_abajo + 4 * jadeo,
            ('head', 'up'): 7 * aga - 22 * alza - 14 * cae + 3 * cabeza_abajo,
            ('jaw', 'up'): K([(0, 12, 'io'), (T(0.5), 4, 'io'), (T(1.5), 2, 'io'), (T(1.83), 6, 'io'), (T(3.2), 4, 'io'),
                              (T(3.4), -18, 'out'), (T(3.55), 10, 'snap'), (T(5.67), 8, 'io'), (T(6.67), -12, 'io'),
                              (T(8.0), -12, 'io')]) - 5 * jadeo * math.sin(f * 1.7),
            ('spine', 'left'): 7 * sacude * math.sin(w0),
            ('hips', 'left'): -5 * sacude * math.sin(w0 - 0.6),
            ('head', 'roll'): 16 * sacude * math.sin(w0 + 0.5),
            ('wag', 'up'): 10 + 16 * alza + 10 * cae - 8 * golpe,
            ('wag', 'left'): 24 * sacude * math.sin(f * 2.6),
        }
        for s_ in ('L', 'R'):
            c[(f'ik_arm.{s_}', 'wz')] = (0.50 * alza + 0.25 * cae) * ERG
            c[(f'ik_arm.{s_}', 'wy')] = 0.14 * alza - 0.28 * cae - 0.06 * golpe
            c[(f'hand.{s_}', 'fwd')] = -45 * alza - 10 * cae
        return _comun_perro(rig, f, c, gru=max(K([(0, 0, 'io'), (T(0.33), 1, 'io'), (T(3.5), 1, 'io'), (T(5.67), 0.8, 'io'),
                                                 (T(6.2), 0, 'io'), (T(8.0), 0, 'io')]), 0),
                            tiembla=0.35 * K([(0, 0, 'io'), (T(0.5), 1, 'io'), (T(1.5), 1, 'io'), (T(1.6), 0, 'io'), (T(8.0), 0, 'io')]),
                            ojos_cerr=0.6 * cabeza_abajo)
    return _bake(rig, 'ataque_pisoton', 75, lambda f: fn(25.0 * _video_t('ataque_pisoton', f / 25.0)), loop=False)


def ataque_sobrecarga(rig):
    """SOBRECARGA. Tiempos 1:1 del video (8 s):
    0.0-0.5   se agazapa enseñando los dientes
    0.5-2.2   cargando, muy agazapado, arcos por todo el cuerpo, temblando cada vez mas
    2.33      EXPLOTA: se yergue de golpe sobre las patas traseras aullando al cielo
    2.5-3.67  erguido aullando, mientras caen rayos alrededor
    3.83-4.17 se deja caer y se sienta sobre los cuartos traseros
    4.17-6.5  sentado, agotado, jadeando, venas apagandose
    6.5-7.2   cabeza gacha, ojos cerrados
    7.2-8.0   se levanta otra vez y queda en guardia."""
    T = lambda t: t * 25.0
    ERG = float(rig.arm.get('erguir', 1.0))            # cuanto se pone de pie (cuerpos largos: menos)
    def fn(f):
        K = lambda keys: track(keys, f)
        aga = K([(0, 0, 'io'), (T(0.5), 0.85, 'io'), (T(2.2), 1.05, 'io'), (T(2.33), -0.2, 'out'), (T(7.2), -0.2, 'io'),
                 (T(7.35), 0.5, 'io'), (T(8.0), 0.15, 'io')])
        carga = K([(0, 0, 'io'), (T(0.3), 0, 'io'), (T(2.2), 1, 'in'), (T(3.67), 0.85, 'io'), (T(3.85), 0, 'out'), (T(8.0), 0, 'io')])
        alza = K([(0, 0, 'io'), (T(2.2), 0, 'io'), (T(2.4), 1, 'out'), (T(3.83), 1, 'io'), (T(4.17), 0, 'in'), (T(8.0), 0, 'io')])
        sienta = K([(0, 0, 'io'), (T(3.83), 0, 'io'), (T(4.17), 1, 'out'), (T(7.17), 1, 'io'), (T(7.5), 0, 'io'), (T(8.0), 0, 'io')])
        aullido = K([(0, 0, 'io'), (T(2.3), 0, 'io'), (T(2.45), 1, 'out'), (T(3.83), 1, 'io'), (T(4.0), 0.6, 'io'),
                     (T(4.17), 0, 'io'), (T(8.0), 0, 'io')])
        jadeo = K([(0, 0, 'io'), (T(4.1), 0, 'io'), (T(4.3), 1, 'io'), (T(6.5), 1, 'io'), (T(6.7), 0.3, 'io'), (T(7.3), 0.3, 'io'),
                   (T(8.0), 0, 'io')])
        rendido = K([(0, 0, 'io'), (T(6.4), 0, 'io'), (T(6.7), 1, 'io'), (T(7.2), 1, 'io'), (T(7.5), 0, 'io'), (T(8.0), 0, 'io')])
        c = {
            ('ik', 'legs'): 1.0, ('ik', 'arms'): 1.0,
            ('root', 'locz'): -0.08 * max(aga, 0) + 0.12 * alza * ERG - 0.12 * sienta,
            ('hips', 'up'): -4 * max(aga, 0) + 48 * alza * ERG + 20 * sienta,
            ('spine', 'up'): -3 * max(aga, 0) + 12 * alza + 6 * sienta,
            ('neck', 'up'): -10 * max(aga, 0) + 24 * aullido - 20 * sienta - 10 * rendido + 4 * jadeo,
            ('head', 'up'): 7 * max(aga, 0) + 22 * aullido - 18 * alza * (1 - aullido) - 6 * sienta - 6 * rendido,
            ('jaw', 'up'): K([(0, 12, 'io'), (T(0.4), 2, 'io'), (T(2.2), -4, 'io'), (T(2.45), -55, 'out'), (T(3.83), -52, 'io'),
                              (T(4.17), -18, 'io'), (T(6.5), -14, 'io'), (T(6.8), 6, 'io'), (T(7.5), 8, 'io'), (T(8.0), 6, 'io')])
                         - 6 * jadeo * math.sin(f * 1.8),
            ('wag', 'up'): 12 + 24 * carga - 22 * sienta,
            ('wag', 'left'): 5 * math.sin(f * 3.0) * carga,
        }
        for s_ in ('L', 'R'):
            c[(f'ik_arm.{s_}', 'wz')] = 0.52 * alza * ERG
            c[(f'ik_arm.{s_}', 'wy')] = 0.14 * alza - 0.04 * sienta
            c[(f'hand.{s_}', 'fwd')] = -50 * alza
            c[(f'ik_leg.{s_}', 'wy')] = -0.16 * sienta
        return _comun_perro(rig, f, c, gru=carga, tiembla=0.25 + 1.0 * carga + 0.4 * alza,
                            ojos_cerr=max(carga, 0.6 * sienta, rendido), sorpresa=0.5 * aullido)
    return _bake(rig, 'ataque_sobrecarga', 100, lambda f: fn(25.0 * _video_t('ataque_sobrecarga', f / 25.0)), loop=False)


def ataque_mazazo(rig):
    """MAZAZO DE COLA (Lightdrog Max y Oscuro: la maza de pinchos de la punta de la cola). 3 s:
    0.0-0.45  se agazapa con el morro bajo, gruñendo
    0.45-1.05 levanta la cola muy alto por encima del lomo (como un escorpion), temblando de tension
    1.05-1.2  la deja caer de golpe: la maza se estrella contra el suelo (GOLPE a 1.2 s)
    1.2-1.9   la cola rebota en el suelo, el cuerpo encaja el golpe
    1.9-3.0   recoge la cola y vuelve a la guardia.
    En el combate se da media vuelta antes del golpe (combate.gd), asi la maza cae encima del rival."""
    T = lambda t: t * 25.0
    def fn(f):
        K = lambda keys: track(keys, f)
        aga = K([(0, 0, 'io'), (T(0.45), 0.8, 'io'), (T(1.05), 1.0, 'io'), (T(1.2), 1.2, 'in'), (T(1.9), 0.9, 'io'), (T(3.0), 0, 'io')])
        alza = K([(0, 0, 'io'), (T(0.3), 0, 'io'), (T(0.95), 1, 'out'), (T(1.05), 1.08, 'io'), (T(1.2), 0, 'in'), (T(3.0), 0, 'io')])
        golpe = K([(0, 0, 'io'), (T(1.1), 0, 'io'), (T(1.2), 1, 'in'), (T(1.32), 0.8, 'out'), (T(1.9), 0.75, 'io'), (T(2.8), 0, 'io'), (T(3.0), 0, 'io')])
        rebote = K([(0, 0, 'io'), (T(1.2), 0, 'io'), (T(1.3), 1, 'out'), (T(1.5), 0, 'io'), (T(3.0), 0, 'io')])
        tension = K([(0, 0, 'io'), (T(0.7), 0, 'io'), (T(1.0), 1, 'io'), (T(1.12), 0, 'io'), (T(3.0), 0, 'io')])
        c = {
            ('ik', 'legs'): 1.0, ('ik', 'arms'): 1.0,
            ('root', 'locz'): -0.06 * aga - 0.03 * rebote,
            ('hips', 'up'): 3 * alza - 3 * rebote,
            ('spine', 'up'): 2 * alza,
            ('neck', 'up'): -3 * aga + 4 * alza,
            ('head', 'up'): 2 * aga - 2 * rebote,
            ('jaw', 'up'): K([(0, 10, 'io'), (T(0.45), 2, 'io'), (T(1.05), -10, 'io'), (T(1.2), -40, 'out'), (T(1.9), -20, 'io'),
                              (T(3.0), 4, 'io')]),
            ('wag', 'left'): 6 * math.sin(f * 3.1) * tension,
        }
        rep = [(42, -30), (36, -36), (14, -30), (-12, -46), (-22, -40)]   # alzada: base arriba y punta recta (maza en lo alto)       # (alzada, golpe) de cada hueso de la cola
        for j, (au, gu) in enumerate(rep):
            c[(TAIL[j], 'up')] = au * alza + gu * golpe + 6 * rebote * (j - 2)
        return _comun_perro(rig, f, c, gru=max(aga, 0.0), tiembla=0.5 * tension, ojos_cerr=0.4 * rebote)
    return _bake(rig, 'ataque_mazazo', 75, fn, loop=False)


MAPAS_ATAQUE['victory'] = [(0, 0), (1.02, 1.38), (2.1, 2.5), (3.42, 3.88), (4.32, 5.38), (5.1, 6.25), (6.0, 8.0)]   # 20% mas lenta


def victoria_perro(rig):
    """VICTORIA de cachorro enloquecido. Fases medidas en el video (segundos del video):
    0-0.35 se le ilumina la cara; 0.35-1.4 de pie, cabeza alta ladeada, sonrisa enorme, cola en alto;
    1.45-1.55 se agacha (ojos cerrados de gusto); 1.6-1.95 BOTE 1 (morro arriba, delanteras recogidas
    delante, traseras estiradas); 2.0 aterriza agachado; 2.2-2.45 BOTE 2; 2.5 aterriza;
    2.55-3.85 DOS vueltas rapidas persiguiendose la cola, agachado, a pasitos;
    4.0-4.15 de pie sonriendo; 4.25-5.3 REVERENCIA (pecho al suelo, delanteras estiradas delante,
    culete y cola arriba) con chispas en los pinchos; 5.38 se agacha; 5.45-6.1 GRAN SALTO (morro
    arriba, delanteras recogidas al pecho) con chispas; 6.12 cae sobre las traseras;
    6.25-8 SENTADO orgulloso, pecho fuera, cabeza alta, jadeando."""
    CURVA = float(rig.arm.get('curva_giro', 1.0))      # cuerpos largos: menos curva al perseguirse la cola
    def fn(f):
        K = lambda keys: track(keys, f)
        T = lambda t: t * 25.0
        t = f / 25.0
        def ladra(tb):
            # ladrido: cierra un instante, golpe de apertura grande, vuelve (segundos del video)
            # el sonido arranca de golpe y dura ~0.18 s de juego: cierra justo antes (anticipacion),
            # abre a tope al sonar, aguanta el ladrido y cierra
            k = t - tb
            cierra = track([(-9, 0, 'io'), (-0.2, 0, 'io'), (-0.09, 1, 'io'), (-0.02, 0, 'out'), (9, 0, 'io')], k)
            abre = track([(-9, 0, 'io'), (-0.05, 0, 'in'), (0.04, 1, 'out'), (0.2, 1, 'io'), (0.42, 0, 'io'), (9, 0, 'io')], k)
            return cierra, abre
        LADRIDOS = ((0.3, 1), (1.6, -1), (2.2, 1), (4.0, -1), (5.45, 1))
        lad = [ladra(tb) for tb, _ in LADRIDOS]
        def gira(tb):
            # mira a un lado antes de ladrar, sostiene la mirada y vuelve
            return track([(0, 0, 'io'), (tb - 0.28, 0, 'io'), (tb - 0.05, 1, 'out'), (tb + 0.22, 1, 'io'),
                          (tb + 0.5, 0, 'io'), (99, 0, 'io')], t)
        mira = sum(sd * gira(tb) for tb, sd in LADRIDOS)
        cierraL = max(x[0] for x in lad)
        abreL = max(x[1] for x in lad)
        def bote(c, w):
            return max(0.0, 1 - ((t - c) / w) ** 2)
        aire = 0.30 * bote(1.78, 0.18) + 0.26 * bote(2.32, 0.14) + 0.55 * bote(5.78, 0.33)
        nariz = 0.8 * bote(1.78, 0.2) + 0.8 * bote(2.32, 0.16) + 1.0 * bote(5.75, 0.38)     # morro arriba en el aire
        prep = K([(0, 0, 'io'), (T(1.42), 0, 'io'), (T(1.52), 1, 'io'), (T(1.62), 0, 'out'), (T(1.95), 0, 'io'),
                  (T(2.02), 0.9, 'in'), (T(2.15), 0.2, 'io'), (T(2.2), 0.5, 'io'), (T(2.25), 0, 'out'), (T(2.45), 0, 'io'),
                  (T(2.52), 0.8, 'in'), (T(2.6), 0.4, 'io'), (T(5.3), 0.4, 'io'), (T(5.4), 1, 'io'), (T(5.48), 0, 'out'),
                  (T(6.1), 0, 'io'), (T(6.15), 0.6, 'in'), (T(6.3), 0, 'io'), (T(8.0), 0, 'io')])
        giro = K([(0, 0, 'io'), (T(2.55), 0, 'io'), (T(2.72), -30, 'in'), (T(3.68), -330, 'lin'), (T(3.85), -360, 'out'), (T(8.0), -360, 'io')])   # una vuelta a ritmo constante: las patas pueden pisar
        enGiro = K([(0, 0, 'io'), (T(2.5), 0, 'io'), (T(2.62), 1, 'io'), (T(3.8), 1, 'io'), (T(3.95), 0, 'io'), (T(8.0), 0, 'io')])
        rev = K([(0, 0, 'io'), (T(4.15), 0, 'io'), (T(4.4), 1, 'out'), (T(5.3), 1, 'io'), (T(5.42), 0, 'io'), (T(8.0), 0, 'io')])
        sienta = K([(0, 0, 'io'), (T(6.1), 0, 'io'), (T(6.4), 1, 'out'), (T(8.0), 1, 'io')])
        feliz = K([(0, 0, 'io'), (T(0.35), 1, 'out'), (T(8.0), 1, 'io')])
        alto = feliz * (1 - max(rev, enGiro, prep)) * (1 - 0.3 * sienta)            # cabeza alta de pie
        tuck = min(1.0, aire / 0.2)
        c = {
            ('ik', 'legs'): 1.0, ('ik', 'arms'): 1.0,
            ('root', 'left'): giro,
            ('root', 'locz'): aire - 0.07 * prep - 0.05 * enGiro + 0.07 * rev - 0.27 * sienta + 0.03 * alto,
            ('feet', 'lift'): 0.75 * aire,
            ('hips', 'up'): 12 * nariz - 11 * rev + 9 * sienta + 5 * alto - 4 * prep,
            ('spine', 'up'): 5 * nariz - 9 * rev + 3 * sienta + 4 * alto - 3 * cierraL + 4 * abreL,
            ('neck', 'up'): 16 * alto + 24 * rev + 22 * sienta - 8 * prep - 6 * enGiro - 4 * cierraL + 8 * abreL,
            ('head', 'up'): 6 * alto + 22 * rev - 4 * sienta - 6 * nariz + 16 * abreL - 8 * cierraL,
            ('head', 'roll'): 14 * alto * math.sin(t * 2.4) + 8 * sienta * math.sin(t * 1.3 + 0.5),
            ('spine', 'left'): -20 * enGiro * CURVA,
            ('neck', 'left'): -26 * enGiro * CURVA + 16 * mira,
            ('head', 'left'): 24 * mira,
            ('hips', 'left'): 8 * enGiro * CURVA,
            ('jaw', 'up'): (12 - 36 * feliz * (1 - 0.6 * prep) - 5 * math.sin(2 * math.pi * 2.4 * t) * feliz * (1 - rev)) * (1 - max(cierraL, abreL)) + 6 * cierraL - 46 * abreL,
            ('wag', 'up'): 20 + 24 * feliz + 14 * rev + 10 * nariz,
            ('wag', 'left'): 36 * math.sin(2 * math.pi * 2.2 * t) * feliz * (1 - 0.5 * nariz),
        }
        for s_, fz in (('L', 0.0), ('R', 0.5)):
            # reverencia: manos en la linea del hombro (paralelas, sin abrirse como una rana)
            c[(f'ik_arm.{s_}', 'wx')] = -0.08 * rev * (1 if s_ == 'L' else -1)
            # en el aire: delanteras recogidas delante del pecho, traseras estiradas atras
            c[(f'ik_arm.{s_}', 'wz')] = 0.16 * tuck
            c[(f'ik_arm.{s_}', 'wy')] = -0.12 * tuck - 0.36 * rev + 0.06 * sienta
            c[(f'hand.{s_}', 'fwd')] = -30 * tuck + 24 * rev
            c[(f'ik_leg.{s_}', 'wz')] = 0.10 * tuck
            c[(f'ik_leg.{s_}', 'wy')] = 0.14 * tuck - 0.10 * sienta
            for tgt, ph in ((f'ik_arm.{s_}', fz), (f'ik_leg.{s_}', fz + 0.5)):     # pasitos al girar
                pass   # los pasitos del giro los planta _pasos_giro despues de hornear
        cerr = max(prep * 0.9, 0.0)                                                  # ojos cerrados de gusto al agacharse
        return _comun_perro(rig, f, c, gru=0.0, tiembla=0.0, ojos_cerr=0.0, sorpresa=0.7 * feliz * (1 - cerr))
    act = _bake(rig, 'victory', 150, lambda f: fn(25.0 * _video_t('victory', f / 25.0)), loop=False)
    _reverencia_post(rig, 150)
    _pasos_giro(rig, 150)
    return act


def _pasos_giro(rig, nframes, ciclo=4.0, alto=0.07, agarre=0.16, recoge=0.8):
    """Al perseguirse la cola las patas NO se arrastran: dan pasitos rapidos (patas en diagonal a la vez).
    Apoyada, la pata se queda agarrada al suelo y se va quedando atras mientras el cuerpo gira (hasta
    'agarre' metros: el giro es tan rapido que plantarla del todo la dejaria a un metro), y en el aire
    sale en arco hasta su siguiente apoyo."""
    pbs = rig.arm.pose.bones
    scn = bpy.context.scene
    T = lambda t: t * 25.0
    def peso(f):
        tv = 25.0 * _video_t('victory', (f - 1) / 25.0)
        return track([(0, 0, 'io'), (T(2.5), 0, 'io'), (T(2.62), 1, 'io'), (T(3.8), 1, 'io'), (T(3.95), 0, 'io'),
                      (T(8.0), 0, 'io')], tv)
    frames = [f for f in range(1, nframes + 1) if peso(f) > 0.001]
    if not frames:
        return
    f0, f1 = frames[0], frames[-1]
    rango = range(max(1, f0 - int(ciclo) - 2), min(nframes, f1 + int(ciclo) + 2) + 1)
    TG = {'ik_arm.L': 0.0, 'ik_leg.R': 0.0, 'ik_arm.R': 0.5, 'ik_leg.L': 0.5}
    nat = {}
    for f in rango:
        scn.frame_set(f)
        piv = pbs['root'].matrix.translation
        for n in TG:
            m = pbs[n].matrix.copy()
            q = m.translation.copy()
            # patas algo recogidas bajo el cuerpo mientras gira sobre si mismo
            k_ = 1.0 - (1.0 - recoge) * peso(f)
            q.x = piv.x + (q.x - piv.x) * k_
            q.y = piv.y + (q.y - piv.y) * k_
            m.translation = q
            nat[(n, f)] = m
    def npos(n, f):
        f = min(max(int(round(f)), rango[0]), rango[-1])
        return nat[(n, f)].translation.copy()
    def apoyo(n, ph, k, f):
        """posicion de la pata apoyada en el paso k, en el fotograma f"""
        ancla = npos(n, (k + 0.75 - ph) * ciclo)       # donde la pata pisa (centro del apoyo)
        cur = npos(n, f)
        d = ancla - cur
        d.z = 0.0
        if d.length > agarre:
            ancla = cur + d.normalized() * agarre
            ancla.z = npos(n, (k + 0.75 - ph) * ciclo).z
        return ancla
    for f in frames:
        w = peso(f)
        scn.frame_set(f)                                  # la pata cuelga de 'root', que gira: hay que estar en f
        for n, ph in TG.items():
            u = f / ciclo + ph
            k = math.floor(u)
            fase = u - k                                  # 0-0.5 en el aire, 0.5-1 apoyada
            if fase >= 0.5:
                p_ = apoyo(n, ph, k, f)
            else:
                s_ = fase / 0.5
                ini = apoyo(n, ph, k - 1, (k - ph) * ciclo)          # donde despego
                fin = apoyo(n, ph, k, (k + 0.5 - ph) * ciclo)        # donde voy a pisar
                p_ = ini.lerp(fin, s_ * s_ * (3 - 2 * s_))
                p_.z += alto * math.sin(math.pi * s_)
            m = nat[(n, f)].copy()
            m.translation = m.translation.lerp(p_, w)
            pbs[n].matrix = m
            pbs[n].keyframe_insert('location', frame=f)
        bpy.context.view_layer.update()


def _reverencia_post(rig, nframes):
    """Reverencia de perro: el ANTEBRAZO queda tumbado en el suelo en linea recta con la mano
    (codo apoyado detras, muneca delante), y el brazo sube del codo al hombro. Se coloca el objetivo
    del IK en la muneca exacta que da esa pose, fotograma a fotograma."""
    arm = rig.arm
    pbs = arm.pose.bones
    b = arm.data.bones
    scn = bpy.context.scene
    T = lambda t: t * 25.0
    for f in range(1, nframes + 1):
        tv = 25.0 * _video_t('victory', (f - 1) / 25.0)
        rev = track([(0, 0, 'io'), (T(4.15), 0, 'io'), (T(4.4), 1, 'out'), (T(5.3), 1, 'io'), (T(5.42), 0, 'io'),
                     (T(8.0), 0, 'io')], tv)
        if rev <= 0.001:
            continue
        scn.frame_set(f)
        for s_ in ('L', 'R'):
            tg = pbs['ik_arm.' + s_]
            a = b['arm.' + s_].length
            fo = b['forearm.' + s_].length
            sh = pbs['arm.' + s_].head                      # hombro (espacio del rig)
            m = tg.matrix.copy()
            cur = m.translation.copy()
            goal = cur.copy()
            largo = (a + fo) * 0.93                         # pata casi estirada (sin bloquear)
            dz = max(0.0, sh.z - 0.045)
            goal.y = sh.y - math.sqrt(max(largo * largo - dz * dz, 0.0))   # muneca delante del hombro
            goal.z = 0.045                                  # muneca a la altura del codo (antebrazo plano)
            goal.x = sh.x + (0.03 if s_ == 'L' else -0.03)
            m.translation = cur.lerp(goal, rev)
            tg.matrix = m
            tg.keyframe_insert('location', frame=f)
            bpy.context.view_layer.update()
    _malla_sobre_suelo(rig, [f for f in range(1, nframes + 1)
                             if track([(0, 0, 'io'), (T(4.1), 0, 'io'), (T(4.4), 1, 'io'), (T(5.35), 1, 'io'),
                                       (T(5.45), 0, 'io'), (T(8.0), 0, 'io')],
                                      25.0 * _video_t('victory', (f - 1) / 25.0)) > 0.001])


def _malla_sobre_suelo(rig, frames, margen=0.004):
    """La MALLA (no solo los huesos) no puede atravesar el suelo: mide el vertice mas bajo de cada
    zona y sube la mano (objetivo IK) o el cuerpo entero (cog) lo justo para que quede apoyada."""
    arm = rig.arm
    pbs = arm.pose.bones
    if 'cog' not in pbs:
        return
    scn = bpy.context.scene
    mesh = max((o for o in bpy.data.objects if o.type == 'MESH' and o.find_armature() == arm),
               key=lambda o: len(o.data.vertices), default=None)
    if mesh is None:
        return
    names = [g.name for g in mesh.vertex_groups]
    zona = {}
    for v in mesh.data.vertices:
        if v.groups:
            n = names[max(v.groups, key=lambda x: x.weight).group]
            if n.startswith('hand.'):
                zona.setdefault('mano.' + n[-1], []).append(v.index)
            elif n.startswith(('forearm.', 'arm.')):
                zona.setdefault('cuerpo', []).append(v.index)    # antebrazo plano: sube el cuerpo, no la mano
            elif not n.startswith(('foot.', 'shin.', 'thigh.', 'toe.', 'tail', 'jaw')):
                zona.setdefault('cuerpo', []).append(v.index)
    mw = mesh.matrix_world
    for f in frames:
        for _it in range(5):
            scn.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            ev = mesh.evaluated_get(dg)
            me = ev.to_mesh()
            low = {k: min((mw @ me.vertices[i].co).z for i in idx) for k, idx in zona.items()}
            ev.to_mesh_clear()
            hecho = True
            for s_ in ('L', 'R'):
                d = margen - low.get('mano.' + s_, 1.0)
                if d > 0.002:
                    tg = pbs['ik_arm.' + s_]
                    m = tg.matrix.copy(); m.translation.z += d; tg.matrix = m
                    tg.keyframe_insert('location', frame=f)
                    hecho = False
            d = margen - low.get('cuerpo', 1.0)
            if d > 0.002:
                cg = pbs['cog']
                m = cg.matrix.copy(); m.translation.z += d; cg.matrix = m
                cg.keyframe_insert('location', frame=f)
                hecho = False
            bpy.context.view_layer.update()
            if hecho:
                break


MAPAS_ATAQUE['defeat'] = [(0, 0), (0.8, 0.9), (2.6, 4.3), (3.4, 5.4), (4.2, 7.0), (4.6, 8.0)]


def derrota_perro(rig):
    """DERROTA (segundos del video de referencia):
    0-0.9   encaja el ultimo golpe: cabeza atras, una mano en el aire, gañido, chispas que se apagan
    0.9-4.3 mareado: agachado, cabeza colgando, se tambalea de lado a lado, pasitos torpes,
            una mano le falla (3.0) y por poco no se cae
    4.4-5.4 se le doblan las delanteras (pecho al suelo) y luego caen las traseras; queda de lado
    5.4-8   tumbado, ojos cerrados, un ultimo suspiro"""
    T = lambda t: t * 25.0
    PASOS = (                      # (inicio, objetivo IK, desplazamiento lateral, hacia delante)
        (1.55, 'ik_arm.L', 0.05, -0.03), (1.85, 'ik_leg.R', 0.04, -0.02),
        (2.35, 'ik_arm.R', -0.06, -0.03), (2.65, 'ik_leg.L', -0.05, -0.02),
        (3.45, 'ik_arm.L', 0.07, -0.04), (3.75, 'ik_leg.R', 0.05, -0.02))
    def fn(f):
        K = lambda keys: track(keys, f)
        t = f / 25.0
        golpe = K([(0, 0, 'io'), (T(0.12), 1, 'out'), (T(0.4), 1, 'io'), (T(0.9), 0, 'io'), (T(9), 0, 'io')])
        mano = K([(0, 0, 'io'), (T(0.2), 0, 'io'), (T(0.4), 1, 'out'), (T(0.65), 1, 'io'), (T(0.85), 0, 'in'), (T(9), 0, 'io')])
        mareo = K([(0, 0, 'io'), (T(0.7), 0, 'io'), (T(1.1), 1, 'io'), (T(4.4), 1, 'io'), (T(5.0), 0, 'io'), (T(9), 0, 'io')])
        agacha = K([(0, 0, 'io'), (T(0.75), 0, 'io'), (T(1.1), 1, 'out'), (T(9), 1, 'io')])
        falla = K([(0, 0, 'io'), (T(2.95), 0, 'io'), (T(3.08), 1, 'in'), (T(3.25), 0.8, 'io'), (T(3.6), 0, 'io'), (T(9), 0, 'io')])
        pecho = K([(0, 0, 'io'), (T(4.4), 0, 'io'), (T(4.85), 1, 'in'), (T(9), 1, 'io')])
        cadera = K([(0, 0, 'io'), (T(4.75), 0, 'io'), (T(5.3), 1, 'in'), (T(5.45), 0.93, 'out'), (T(5.6), 1, 'io'), (T(9), 1, 'io')])
        tumba = max(pecho, cadera)
        respira = K([(0, 0, 'io'), (T(6.6), 0, 'io'), (T(7.0), 1, 'io'), (T(7.6), 0, 'io'), (T(9), 0, 'io')])
        # balanceo de borracho: lento e irregular
        sw = math.sin(2 * math.pi * 0.55 * t) + 0.35 * math.sin(2 * math.pi * 1.3 * t + 1.1)
        sw2 = math.sin(2 * math.pi * 0.42 * t + 0.8)
        m = mareo * (1 - tumba)
        c = {
            ('ik', 'legs'): 1.0, ('ik', 'arms'): 1.0,
            ('root', 'locz'): 0.04 * golpe - 0.07 * agacha * (1 - tumba) - 0.06 * falla - 0.05 * pecho - 0.27 * cadera,
            ('root', 'left'): 7 * m * sw2,
            ('hips', 'up'): 6 * golpe - 7 * pecho + 24 * cadera,             # + = el trasero baja
            ('hips', 'roll'): 6 * m * sw,                       # acaba un poco de lado
            ('spine', 'up'): 8 * golpe - 4 * agacha - 6 * falla - 4 * pecho - 6 * cadera,
            ('spine', 'roll'): -7 * m * sw,
            ('spine', 'left'): 9 * m * sw2,
            ('neck', 'up'): 22 * golpe - 9 * agacha * (1 - tumba) - 8 * falla + 8 * pecho - 34 * cadera,   # al caer el pecho, la cabeza se apoya (no se hunde)
            ('neck', 'left'): -12 * m * math.sin(2 * math.pi * 0.45 * t + 0.3),
            ('head', 'up'): 30 * golpe - 14 * agacha * (1 - tumba) - 10 * falla + 4 * pecho - 14 * cadera,
            ('head', 'roll'): 12 * m * math.sin(2 * math.pi * 0.55 * t + 1.0) - 18 * cadera,
            ('jaw', 'up'): -4 - 30 * golpe - 9 * m * (0.5 + 0.5 * math.sin(2 * math.pi * 0.7 * t)) + 4 * tumba,
            ('wag', 'up'): -22 * agacha * (1 - cadera) - 10 * golpe + 48 * cadera,
            ('wag', 'left'): 10 * m * math.sin(2 * math.pi * 0.5 * t + 2.0),
            ('feet', 'lift'): 0.0,
        }
        # la mano que se levanta al encajar el golpe
        c[('ik_arm.R', 'wz')] = 0.10 * mano
        c[('ik_arm.R', 'wy')] = -0.04 * mano
        # pasitos torpes de lado: cada paso desplaza la pata y se queda ahi
        off = {}
        for t0, tg, dx, dy in PASOS:
            k = min(max((t - t0) / 0.22, 0.0), 1.0)
            k = k * k * (3 - 2 * k)
            o = off.setdefault(tg, [0.0, 0.0, 0.0])
            o[0] += dx * k
            o[1] += dy * k
            o[2] += 0.05 * math.sin(math.pi * k)
        for tg, o in off.items():
            c[(tg, 'wx')] = c.get((tg, 'wx'), 0.0) + o[0] * (1 - 0.6 * tumba)
            c[(tg, 'wy')] = c.get((tg, 'wy'), 0.0) + o[1]
            c[(tg, 'wz')] = c.get((tg, 'wz'), 0.0) + o[2]
        for s_ in ('L', 'R'):
            # al derrumbarse: delanteras se deslizan hacia delante, traseras hacia atras
            # (estiradas y planas: asi la malla gorda de la pata no se mete bajo el cuerpo)
            # delanteras: los antebrazos los tumba planos _brazos_planos; traseras dobladas bajo la cadera
            c[(f'ik_leg.{s_}', 'wy')] = c.get((f'ik_leg.{s_}', 'wy'), 0.0) - 0.16 * cadera
        # ultimo suspiro: el pecho sube y baja una vez
        c[('root', 'locz')] += 0.012 * respira
        return _comun_perro(rig, f, c, gru=0.0, tiembla=0.7 * m + 0.4 * falla, ojos_cerr=max(golpe, 0.5 * m, tumba))
    N = int(round(4.6 * 25))
    act = _bake(rig, 'defeat', N, lambda f: fn(25.0 * _video_t('defeat', f / 25.0)), loop=False)
    _brazos_planos(rig, N, lambda f: track([(0, 0, 'io'), (T(4.4), 0, 'io'), (T(4.85), 1, 'in'), (T(9), 1, 'io')],
                                           25.0 * _video_t('defeat', (f - 1) / 25.0)))
    if not bpy.app.driver_namespace.get('sin_suelo'):
        _malla_sobre_suelo(rig, [f for f in range(1, N + 1) if 25.0 * _video_t('defeat', (f - 1) / 25.0) > 25.0 * 4.3])
    return act



def _brazos_planos(rig, nframes, peso):
    """Antebrazos tumbados planos en el suelo por delante del hombro (como en la reverencia),
    mezclado con la pose horneada segun peso(f) en [0, 1]."""
    pbs = rig.arm.pose.bones
    b = rig.arm.data.bones
    scn = bpy.context.scene
    for f in range(1, nframes + 1):
        w = peso(f)
        if w <= 0.001:
            continue
        scn.frame_set(f)
        for s_ in ('L', 'R'):
            tg = pbs['ik_arm.' + s_]
            largo = (b['arm.' + s_].length + b['forearm.' + s_].length) * 0.93
            sh = pbs['arm.' + s_].head
            m = tg.matrix.copy()
            cur = m.translation.copy()
            goal = cur.copy()
            dz = max(0.0, sh.z - 0.045)
            goal.y = sh.y - math.sqrt(max(largo * largo - dz * dz, 0.0))
            goal.z = 0.045
            goal.x = sh.x + (0.03 if s_ == 'L' else -0.03)
            m.translation = cur.lerp(goal, w)
            tg.matrix = m
            tg.keyframe_insert('location', frame=f)
            bpy.context.view_layer.update()


def _pasos_planta(rig, frames, peso, ciclo=4.0, alto=0.07, agarre=0.14):
    """Generico: mientras el cuerpo se desplaza (peso(f) > 0) las patas dan pasitos de verdad:
    apoyadas se quedan agarradas al suelo (hasta 'agarre' m de retraso) y en el aire van en arco
    a su siguiente apoyo. Patas en diagonal a la vez."""
    pbs = rig.arm.pose.bones
    scn = bpy.context.scene
    fr = [f for f in frames if peso(f) > 0.001]
    if not fr:
        return
    lo, hi = max(1, fr[0] - int(ciclo) - 2), fr[-1] + int(ciclo) + 2
    TG = {'ik_arm.L': 0.0, 'ik_leg.R': 0.0, 'ik_arm.R': 0.5, 'ik_leg.L': 0.5}
    nat = {}
    for f in range(lo, hi + 1):
        scn.frame_set(f)
        for n in TG:
            nat[(n, f)] = pbs[n].matrix.copy()
    def npos(n, f):
        return nat[(n, min(max(int(round(f)), lo), hi))].translation.copy()
    def apoyo(n, ph, k, f):
        ancla = npos(n, (k + 0.75 - ph) * ciclo)
        cur = npos(n, f)
        d = ancla - cur
        d.z = 0.0
        if d.length > agarre:
            z = ancla.z
            ancla = cur + d.normalized() * agarre
            ancla.z = z
        return ancla
    for f in fr:
        w = peso(f)
        scn.frame_set(f)
        for n, ph in TG.items():
            u = f / ciclo + ph
            k = math.floor(u)
            fase = u - k
            if fase >= 0.5:
                p_ = apoyo(n, ph, k, f)
            else:
                s_ = fase / 0.5
                ini = apoyo(n, ph, k - 1, (k - ph) * ciclo)
                fin = apoyo(n, ph, k, (k + 0.5 - ph) * ciclo)
                p_ = ini.lerp(fin, s_ * s_ * (3 - 2 * s_))
                p_.z += alto * math.sin(math.pi * s_)
            m = nat[(n, f)].copy()
            m.translation = m.translation.lerp(p_, w)
            pbs[n].matrix = m
            pbs[n].keyframe_insert('location', frame=f)
        bpy.context.view_layer.update()


def escudo_perro(rig):
    """ESCUDO DE ENERGIA (bucle 1 s): plantado y agazapado, delanteras abiertas, cabeza baja
    mirando al rival, gruñendo con los dientes; respira y tiembla un poco de la tension."""
    N = 25
    def fn(f):
        t = f / N
        resp = math.sin(2 * math.pi * t)
        c = {
            ('ik', 'legs'): 1.0, ('ik', 'arms'): 1.0,
            ('root', 'locz'): -0.07 + 0.008 * resp,
            ('hips', 'up'): -3.0,
            ('spine', 'up'): -2.0 + 1.0 * resp,
            ('neck', 'up'): -9.0,
            ('head', 'up'): -4.0 + 1.5 * resp,
            ('jaw', 'up'): -9.0 - 2.0 * math.sin(2 * math.pi * 3 * t),
            ('wag', 'up'): -6.0,
            ('wag', 'left'): 5.0 * math.sin(2 * math.pi * t),
        }
        for s_, sx in (('L', 1.0), ('R', -1.0)):
            c[(f'ik_arm.{s_}', 'wx')] = 0.05 * sx
            c[(f'ik_arm.{s_}', 'wy')] = -0.04
            c[(f'ik_leg.{s_}', 'wx')] = 0.03 * sx
        return _comun_perro(rig, f, c, gru=0.85, tiembla=0.3, ojos_cerr=0.0)
    return _bake(rig, 'shield', N, fn, loop=True)


def esquiva_perro(rig):
    """ESQUIVA PERFECTA (1 s): coge impulso, sale corriendo HACIA ATRAS a pasitos rapidos,
    derrapa, y vuelve corriendo a su sitio."""
    N = 25
    K_ATRAS = [(0, 0, 'io'), (3, 0.03, 'io'), (10, -0.9, 'out'), (13, -0.95, 'io'), (23, 0, 'io'), (25, 0, 'io')]
    def fn(f):
        K = lambda keys: track(keys, f)
        atras = K(K_ATRAS)
        impulso = K([(0, 0, 'io'), (3, 1, 'out'), (5, 0, 'io'), (25, 0, 'io')])
        derrape = K([(0, 0, 'io'), (9, 0, 'io'), (11, 1, 'out'), (14, 0, 'io'), (25, 0, 'io')])
        vuelve = K([(0, 0, 'io'), (13, 0, 'io'), (16, 1, 'io'), (21, 1, 'io'), (24, 0, 'io'), (25, 0, 'io')])
        bote = abs(math.sin(math.pi * f / 4.0)) * K([(0, 0, 'io'), (4, 1, 'io'), (21, 1, 'io'), (24, 0, 'io'), (25, 0, 'io')])
        c = {
            ('ik', 'legs'): 1.0, ('ik', 'arms'): 1.0,
            ('root', 'locy'): atras,
            ('root', 'locz'): -0.07 * impulso - 0.04 + 0.03 * bote - 0.03 * derrape,
            ('hips', 'up'): -4 * impulso + 8 * derrape - 5 * vuelve,
            ('spine', 'up'): -3 * impulso + 4 * derrape - 3 * vuelve,
            ('neck', 'up'): 6 - 6 * impulso + 4 * derrape - 6 * vuelve,
            ('head', 'up'): 4 + 6 * derrape - 4 * vuelve,
            ('jaw', 'up'): -6 - 8 * derrape,
            ('wag', 'up'): 8 + 10 * derrape,
            ('wag', 'left'): 10 * math.sin(f * 0.9),
        }
        return _comun_perro(rig, f, c, gru=0.4, tiembla=0.0, ojos_cerr=0.0, sorpresa=0.4 * derrape)
    act = _bake(rig, 'dodge', N, fn, loop=False)
    _pasos_planta(rig, range(1, N + 1),
                  lambda f: track([(0, 0, 'io'), (3, 0, 'io'), (5, 1, 'io'), (21, 1, 'io'), (24, 0, 'io'), (26, 0, 'io')], f - 1))
    return act



MAPAS_ATAQUE['idle_action_colt'] = [(0, 0), (0.5, 1.0), (1.45, 3.4), (1.75, 4.25), (1.95, 4.45), (4.3, 6.8), (4.95, 8.0)]   # la risa, a velocidad real
RISA_COLT = [4.46, 4.71, 4.95, 5.18, 5.40, 5.63, 5.87, 6.09, 6.32, 6.54, 6.77]   # carcajadas medidas en el audio del video


def idle_action_colt(rig, nombre='idle_action'):
    """IDLE ACTION del Colt (video de Seedance, segundos del video): en vez de asustarse, PROVOCA el rayo
    y se rie arrogante.
    0-1 mirada chulesca (cabeza algo baja, cejas fruncidas); 1-3.4 se agazapa y carga, temblando de
    tension, cabeza baja; 3.5 le cae el rayo (se lo pide el): sacudida y cabeza arriba con la boca abierta;
    4.5-6.8 se RIE: cabeza alta, mandibula a golpes, pecho que rebota, cola enroscada arriba;
    7-8 vuelve a su postura, chulesco."""
    T = lambda t: t * 25.0
    def fn(f):
        K = lambda keys: track(keys, f)
        t = f / 25.0
        chulo = K([(0, 0, 'io'), (T(0.4), 1, 'io'), (T(1.0), 1, 'io'), (T(1.4), 0, 'io'), (T(7.0), 0, 'io'), (T(7.6), 1, 'io'), (T(8.0), 1, 'io')])
        carga = K([(0, 0, 'io'), (T(1.0), 0, 'io'), (T(2.0), 1, 'io'), (T(3.4), 1, 'io'), (T(3.55), 0, 'out'), (T(8.0), 0, 'io')])
        rayo = K([(0, 0, 'io'), (T(3.45), 0, 'io'), (T(3.6), 1, 'out'), (T(4.3), 0.7, 'io'), (T(4.6), 0, 'io'), (T(8.0), 0, 'io')])
        risa = K([(0, 0, 'io'), (T(3.9), 0, 'io'), (T(4.5), 1, 'io'), (T(6.7), 1, 'io'), (T(7.1), 0, 'io'), (T(8.0), 0, 'io')])
        alto = max(rayo, risa)                                     # cabeza arriba
        golpe = min(1.0, sum(math.exp(-((t - tk) / 0.055) ** 2) for tk in RISA_COLT)) * risa   # cada carcajada del audio
        tiembla = carga * math.sin(f * 3.3)
        c = {
            ('ik', 'legs'): 1.0, ('ik', 'arms'): 1.0,
            ('root', 'locz'): -0.07 * carga,
            ('hips', 'up'): -3 * carga,
            ('hips', 'roll'): 1.5 * tiembla,
            ('spine', 'up'): 6 * carga + 1.5 * alto,                   # lomo arqueado al cargar (el cuerpo no se mueve al reir)
            ('spine', 'roll'): 2 * tiembla,
            ('neck', 'up'): -4 * chulo - 16 * carga + 30 * alto + 3 * golpe,
            ('head', 'up'): -5 * chulo - 8 * carga + 16 * alto - 3 * golpe,
            ('head', 'roll'): 2 * tiembla + 6 * risa * math.sin(t * 2.2),
            ('jaw', 'up'): -3 * chulo - 4 * carga - 22 * rayo * (1 - risa) - risa * (7 + 13 * golpe),   # apertura como en el video
            ('wag', 'up'): 6 + 10 * carga + 34 * risa,               # cola enroscada hacia arriba al reir
            ('wag', 'left'): 8 * math.sin(f * 0.35) * (1 - carga) + 4 * tiembla,
        }
        return _comun_perro(rig, f, c, gru=max(0.6 * chulo, carga), tiembla=0.5 * carga,
                            ojos_cerr=0.35 * risa, sorpresa=0.0)
    return _bake(rig, nombre, 124, lambda f: fn(25.0 * _video_t('idle_action_colt', f / 25.0)), loop=True)


def _cola_sobre_suelo(rig, act, margen=0.012):
    """La cola NUNCA atraviesa el suelo: en cada fotograma, de la raiz a la punta, si un tramo de cola
    (su hueso menos el grosor de la malla por debajo) baja del suelo, se gira hacia arriba lo justo.
    Hace falta en criaturas de cola larga (el Colt) con animaciones pensadas para colas cortas."""
    arm = rig.arm
    mesh = next((o for o in arm.children if o.type == 'MESH'), None)
    cola = [n for n in ('tail1', 'tail2', 'tail3', 'tail4', 'tail5') if n in arm.pose.bones]
    if mesh is None or not cola:
        return 0
    # grosor por debajo de cada hueso (en reposo): lo que cuelga la malla bajo la linea del hueso
    gi = {g.name: g.index for g in mesh.vertex_groups}
    grosor = {}
    for n in cola:
        b = arm.data.bones[n]
        h, tl = b.head_local, b.tail_local
        bajo = 0.0
        for v in mesh.data.vertices:
            w = next((g.weight for g in v.groups if g.group == gi.get(n)), 0.0)
            if w < 0.5:
                continue
            d = (tl - h)
            u = max(0.0, min(1.0, (v.co - h).dot(d) / max(d.length_squared, 1e-9)))
            zl = h.z + d.z * u
            bajo = max(bajo, zl - v.co.z)
        grosor[n] = bajo
    scn = bpy.context.scene
    arm.animation_data.action = act
    a, b_ = int(act.frame_range[0]), int(act.frame_range[1])
    n_fix = 0
    for f in range(a, b_ + 1):
        scn.frame_set(f)
        for n in cola:
            pb = arm.pose.bones[n]
            for _ in range(4):
                bpy.context.view_layer.update()
                h = arm.matrix_world @ pb.head
                tl = arm.matrix_world @ pb.tail
                bajo = min(h.z, tl.z) - grosor[n] - margen
                if bajo >= 0:
                    break
                largo = max((tl - h).length, 1e-4)
                ang = math.asin(min(1.0, -bajo / largo)) + 0.01
                ax, sg = rig.axes[n]['up']
                i = 'xyz'.index(ax)
                pb.rotation_mode = 'XYZ'
                pb.rotation_euler[i] += ang * sg
                pb.keyframe_insert('rotation_euler', frame=f)
                n_fix += 1
    return n_fix

ALL = (idle, walk, attack0, impact, victory)


def build_all(arm):
    rig = Rig(arm)
    acts = {fn.__name__: fn(rig) for fn in ALL}
    if 'idle_action' in bpy.data.actions:
        # la idle_action definitiva es la copiada del video (sustituye a la procedural);
        # cada criatura puede tener la suya ('idle_action_tipo' en el rig)
        if arm.get('idle_action_tipo') == 'colt':
            acts['idle_action'] = idle_action_colt(rig, 'idle_action')
        else:
            acts['idle_action'] = idle_action_seedance(rig, 'idle_action')
        vieja = bpy.data.actions.get('idle_action_seedance')
        if vieja:
            bpy.data.actions.remove(vieja)
    if arm.get('ataques_extra'):
        for fn_ in (ataque_latido, ataque_pisoton, ataque_sobrecarga):
            acts[fn_.__name__] = fn_(rig)
        acts['victory'] = victoria_perro(rig)       # victoria copiada del video (cachorro enloquecido)
        acts['defeat'] = derrota_perro(rig)         # derrota copiada del video (se tambalea y cae)
        acts['shield'] = escudo_perro(rig)          # escudo de energia (bucle)
        acts['dodge'] = esquiva_perro(rig)          # esquiva perfecta: corre hacia atras y vuelve
        if arm.get('ataque_cola'):
            acts['ataque_mazazo'] = ataque_mazazo(rig)   # Max y Oscuro: maza de pinchos de la cola
    if arm.get('cola_suelo'):
        for nombre_, act_ in acts.items():
            print('[anim] %s: cola levantada del suelo en %d pasos' % (nombre_, _cola_sobre_suelo(rig, act_)))
    arm.animation_data.action = acts['idle']
    return acts
