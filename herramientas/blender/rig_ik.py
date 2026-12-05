"""Anade al rig un hueso de centro de masas ('cog') y IK a las cuatro patas.

- cog: hijo de root y padre de hips, apunta hacia arriba (su Y local = arriba).
- ik_leg.L/R, ik_arm.L/R: objetivos en tobillo/muneca, hijos de root, sin deformar.
- IK en shin.* y forearm.* (cadena de 2), con polos para que rodillas y codos
  doblen hacia el lado correcto.
Uso (dentro de Blender): import rig_ik; rig_ik.add_ik(arm)
"""
import bpy
from mathutils import Vector


def add_ik(arm):
    if 'cog' in arm.data.bones:
        return False
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    hips = eb['hips']
    cog = eb.new('cog')
    cog.head = hips.head.copy()
    cog.tail = hips.head + Vector((0, 0, 0.3))
    cog.parent = eb['root']
    cog.use_deform = False
    hips.use_connect = False
    hips.parent = cog
    made = []
    for chain, upper in (('shin', 'thigh'), ('forearm', 'arm')):
        for s in ('L', 'R'):
            lower = eb[f'{chain}.{s}']
            up = eb[f'{upper}.{s}']
            tgt = eb.new(f"ik_{'leg' if chain == 'shin' else 'arm'}.{s}")
            tgt.head = lower.tail.copy()
            tgt.tail = lower.tail + Vector((0, 0, 0.15))
            tgt.parent = eb['root']
            tgt.use_deform = False
            # polo: delante/detras de la articulacion, hacia donde ya dobla en reposo
            knee = lower.head
            mid = (up.head + lower.tail) / 2
            pole_dir = (knee - mid)
            pole_dir.x = 0
            if pole_dir.length < 1e-4:
                pole_dir = Vector((0, -1 if chain == 'forearm' else 1, 0))
            if arm.get('ik_plano'):
                # cuadrupedo tipo perro: codos hacia atras (+Y), rodillas hacia delante (-Y)
                pole_dir = Vector((0, 1 if chain == 'forearm' else -1, 0))
            pole = eb.new(f"pole_{'leg' if chain == 'shin' else 'arm'}.{s}")
            pole.head = knee + pole_dir.normalized() * 0.6
            pole.tail = pole.head + Vector((0, 0, 0.1))
            pole.parent = eb['cog']
            pole.use_deform = False
            made.append((f'{chain}.{s}', tgt.name, pole.name))
    bpy.ops.object.mode_set(mode='POSE')
    for bone, tgt, pole in made:
        pb = arm.pose.bones[bone]
        c = pb.constraints.new('IK')
        c.name = 'IK'
        c.target = arm
        c.subtarget = tgt
        c.pole_target = arm
        c.pole_subtarget = pole
        c.chain_count = 2
        # angulo de polo: el que deja la pierna igual que en reposo
        best, ba = None, 0.0
        for ang in range(-180, 181, 15):
            c.pole_angle = ang * 3.14159265 / 180
            bpy.context.view_layer.update()
            d = sum((arm.pose.bones[n].matrix.to_translation() - arm.data.bones[n].head_local).length
                    + (arm.pose.bones[n].tail - arm.data.bones[n].tail_local).length
                    for n in (bone, pb.parent.name))
            if best is None or d < best:
                best, ba = d, c.pole_angle
        c.pole_angle = ba
        if arm.get('ik_plano'):
            # elegir el angulo que deja la pata como en reposo Y que al doblarla (objetivo
            # subido) la articulacion NO se vaya de lado: dobla en el plano de la pata
            tgt_pb = arm.pose.bones[c.subtarget]
            joint = bone
            best, ba = None, 0.0
            for ang in range(-180, 181, 5):
                c.pole_angle = ang * 3.14159265 / 180
                tgt_pb.location = (0, 0, 0)
                bpy.context.view_layer.update()
                d0 = sum((arm.pose.bones[n].matrix.to_translation() - arm.data.bones[n].head_local).length
                         for n in (bone, pb.parent.name))
                x0 = arm.pose.bones[joint].head.x
                tgt_pb.location = (0, 0.08, 0)          # el objetivo sube (pata doblada)
                bpy.context.view_layer.update()
                dx = abs(arm.pose.bones[joint].head.x - arm.data.bones[joint].head_local.x)
                score = d0 + 4.0 * dx
                if best is None or score < best:
                    best, ba = score, c.pole_angle
            tgt_pb.location = (0, 0, 0)
            c.pole_angle = ba
    if arm.get('ik_plano'):
        # ANATOMIA DE PERRO: hombro/codo y cadera/rodilla son bisagras en el plano de la pata
        # (vistas de frente, las patas son columnas rectas). El IK solo puede girar cada hueso
        # sobre su eje X local: la pata se dobla adelante/atras, nunca hacia dentro o fuera.
        for bone, tgt, pole in made:
            pb = arm.pose.bones[bone]
            c = pb.constraints['IK']
            c.pole_target = None
            for b_ in (pb, pb.parent):
                b_.lock_ik_y = True
                b_.lock_ik_z = True
            # el antebrazo/metatarso casi no gira: el angulo lo absorbe el hombro/muslo
            # (en un perro el antebrazo se queda vertical bajo el cuerpo)
            pb.ik_stiffness_x = 0.85
        # las patas (mano/pie) cuelgan del OBJETIVO del IK, no del antebrazo/metatarso:
        # asi se quedan quietas y planas en el suelo pase lo que pase con la pierna
        # (un Child Of no basta: sigue heredando el giro del hueso padre)
        bpy.ops.object.mode_set(mode='EDIT')
        eb2 = arm.data.edit_bones
        for paw, tgt in (('hand.L', 'ik_arm.L'), ('hand.R', 'ik_arm.R'), ('foot.L', 'ik_leg.L'), ('foot.R', 'ik_leg.R')):
            if paw in eb2 and tgt in eb2:
                eb2[paw].use_connect = False
                eb2[paw].parent = eb2[tgt]
        bpy.ops.object.mode_set(mode='POSE')
    bpy.ops.object.mode_set(mode='OBJECT')
    return True
