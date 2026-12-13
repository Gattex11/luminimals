"""Lo comun a las animaciones de los isopodos (Pup, Colt...): ayudas de movimiento con los huesos que
comparten (hips, spine, head, boca, ant1/ant2, tail1..3), la inercia de antenas y cola, el horneado con
apoyo en el suelo, las hojas de prueba y la exportacion.

Uso desde el script de cada criatura:
    import iso_anim_comun as IC
    IC.preparar('IsoColt_rig', 'IsoColt')
    ... funciones fn(f, n) -> {canal: valor} que usan IC.mix, IC.respira, IC.antenas, IC.cola ...
    IC.hornear_todo(ANIMS, glb, dir_renders, tag)
"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim_v2 as A
import fase1_pulir as P

FPS = 25
T = A.track
sin, cos, PI2 = math.sin, math.cos, 2 * math.pi
LADOS = (('L', 1), ('R', -1))
arm = ob = rig = None


def preparar(nombre_rig, nombre_malla):
    global arm, ob, rig
    arm = bpy.data.objects[nombre_rig]
    ob = bpy.data.objects[nombre_malla]
    bpy.context.scene.render.fps = FPS
    rig = A.Rig(arm)


def mix(d, k, v):
    d[k] = d.get(k, 0.0) + v


def respira(ch, f, n, amp=1.0, vueltas=1):
    fa = PI2 * vueltas * f / n
    mix(ch, ('hips', 'up'), 1.2 * amp * sin(fa))
    mix(ch, ('spine', 'up'), 1.0 * amp * sin(fa - 0.5))
    mix(ch, ('head', 'up'), 1.5 * amp * sin(fa - 1.0))
    mix(ch, ('root', 'wz'), 0.003 * amp * sin(fa))
    return fa


def antenas(ch, fase, amp, abre=0.0, fwd=0.0):
    for lado, sg in LADOS:
        ph = fase + (0.0 if lado == 'L' else 1.7)
        mix(ch, (f'ant1.{lado}', 'fwd'), fwd + amp * sin(ph))
        mix(ch, (f'ant2.{lado}', 'fwd'), 0.5 * fwd + 1.3 * amp * sin(ph - 0.8))
        mix(ch, (f'ant1.{lado}', 'left'), sg * (abre + 0.6 * amp * sin(0.7 * ph + 0.4)))


def cola(ch, fase, amp, sube=0.0):
    for k in (1, 2, 3):
        mix(ch, (f'tail{k}', 'left'), amp * (0.4 + 0.3 * k) * sin(fase - 0.7 * k))
        mix(ch, (f'tail{k}', 'up'), sube * (0.5 + 0.25 * k))


def temblor(f, amp, vel=2.3):
    return amp * sin(f * vel) * cos(f * vel * 0.37)


def boca_late(ch, f, amp, vel=0.9):
    mix(ch, ('boca', 'locy'), amp * max(0.0, sin(f * vel)))


def secundario(frames, bucle):
    """inercia: las antenas y el abanico de la cola se quedan atras cuando el cuerpo cabecea o salta"""
    n = len(frames)
    cab = [-(fr.get(('head', 'up'), 0) + fr.get(('spine', 'up'), 0) + fr.get(('hips', 'up'), 0)) for fr in frames]
    sal = [fr.get(('root', 'wz'), 0.0) * 400 for fr in frames]
    for serie, destino in ((cab, ('ant', 'fwd')), (sal, ('tail', 'up'))):
        if bucle:
            muelle = A.spring(serie * 3, k=0.16, damp=0.70)[n:2 * n]
        else:
            muelle = A.spring(serie, k=0.16, damp=0.70)
        for i, fr in enumerate(frames):
            atras = max(-30.0, min(30.0, muelle[i] - serie[i]))
            if destino[0] == 'ant':
                for l, _ in LADOS:
                    mix(fr, ('ant1.' + l, 'fwd'), 0.5 * atras)
                    mix(fr, ('ant2.' + l, 'fwd'), 0.8 * atras)
            else:
                mix(fr, ('tail2', 'up'), 0.4 * atras)
                mix(fr, ('tail3', 'up'), 0.7 * atras)


def zmin():
    dg = bpy.context.evaluated_depsgraph_get()
    oe = ob.evaluated_get(dg)
    m = oe.to_mesh()
    z = min((ob.matrix_world @ v.co).z for v in m.vertices)
    oe.to_mesh_clear()
    return z


def hornear(nombre, fn, seg, bucle):
    """('root','wz') es la ALTURA SOBRE EL SUELO (saltos), no un desplazamiento: cada fotograma se
    mide la malla deformada y se apoya el punto mas bajo justo en z=0 (ni flota en bola ni se hunde
    al levantarse o al quedar panza arriba)."""
    n = int(round(seg * FPS))
    ad = arm.animation_data_create()
    old = bpy.data.actions.get(nombre)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(nombre)
    act.use_fake_user = True
    ad.action = act
    frames = [fn(f, n) for f in range(n if bucle else n + 1)]
    secundario(frames, bucle)
    if bucle:
        frames.append(dict(frames[0]))
    scn = bpy.context.scene
    huesos = arm.pose.bones
    for f, chans in enumerate(frames):
        for k in [k for k in chans if k[0] not in huesos]:       # huesos que esta criatura no tiene (antenas...)
            del chans[k]
        aire = max(0.0, chans.pop(('root', 'wz'), 0.0))
        rig.apply(f + 1, chans)
        scn.frame_set(f + 1)
        chans[('root', 'wz')] = aire - zmin()
        rig.apply(f + 1, chans)
    return act


def suelo(act, cada=2):
    """z minima de la malla deformada a lo largo de la animacion (para no meterse en el suelo)"""
    arm.animation_data.action = act
    scn = bpy.context.scene
    lo, peor = 9.0, 0
    f0, f1 = map(int, act.frame_range)
    for f in range(f0, f1 + 1, cada):
        scn.frame_set(f)
        z = zmin()
        if z < lo:
            lo, peor = z, f
    return lo, peor


def hoja(anims, acts, carpeta, centro=(0, -0.15, 0.25)):
    """6 fotogramas de cada animacion (para revisarlas sin abrir el juego)"""
    from mathutils import Vector, Euler
    scn = bpy.context.scene
    scn.render.engine = 'BLENDER_EEVEE'
    scn.render.resolution_x, scn.render.resolution_y = 360, 240
    for o in [o for o in scn.objects if o.type in ('CAMERA', 'LIGHT')]:
        bpy.data.objects.remove(o, do_unlink=True)
    w = bpy.data.worlds.new('w'); scn.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.12, 0.14, 0.2, 1)
    ld = bpy.data.lights.new('s', 'SUN'); ld.energy = 3.5
    lo_ = bpy.data.objects.new('s', ld); scn.collection.objects.link(lo_)
    lo_.rotation_euler = Euler((math.radians(50), 0, math.radians(35)))
    cd = bpy.data.cameras.new('c'); cam = bpy.data.objects.new('c', cd); scn.collection.objects.link(cam)
    scn.camera = cam; cd.lens = 45
    c = Vector(centro)
    cam.location = c + Vector((-0.9, -0.55, 0.35)).normalized() * 2.2
    cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0))
    for nombre, fn, seg, bucle in anims:
        arm.animation_data.action = acts[nombre]
        n = int(round(seg * FPS))
        for i in range(6):
            scn.frame_set(1 + int(i * n / 5))
            scn.render.filepath = os.path.join(carpeta, '%s_%d.png' % (nombre, i))
            bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(bpy.data.objects['Plane'], do_unlink=True)


def hornear_todo(anims, glb, renders=None, tag='iso'):
    """anims: [(nombre, fn, segundos, bucle)] -> acciones, comprobacion del suelo, hoja opcional y .glb"""
    acts = {}
    for nombre, fn, seg, bucle in anims:
        acts[nombre] = hornear(nombre, fn, seg, bucle)
        z, f = suelo(acts[nombre])
        print('[%s] %-18s %3d fotogramas  z min %+.3f (f%d)' % (tag, nombre, int(seg * FPS), z, f))
    if renders:
        hoja(anims, acts, renders)
    arm.animation_data.action = acts['idle']
    bpy.context.scene.frame_set(1)
    P.export(arm, ob, glb)
    bpy.ops.wm.save_mainfile()
    print('[%s] glb -> %s' % (tag, glb))
