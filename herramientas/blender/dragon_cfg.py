"""Ajustes del dragon verde (fase 2, proporciones chibi) para repintar.py,
hueso_material.py y anim_aplicar.py. Se guardan como propiedades de la malla.
Uso: blender --background <archivo.blend> --python dragon_cfg.py
"""
import bpy
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm)
ob['repintar_cfg'] = {
    'BOCA_Y': -0.92, 'BOCA_Z0': 0.40, 'BOCA_Z1': 0.98, 'BOCA_EJE_Z': 0.70, 'BOCA_X': 0.26,
    'BOCA_FONDO': [-1.30, -0.95], 'BOCA_INT': [-0.95, 0.42, 0.95, 0.22],
    'PIEL_GARGANTA_Y': [-0.60, -0.90], 'COLA_PUNTA_Y': 0.90, 'BOCA_NZ_MAX': 0.3, 'OJOS_ISLAS': False,
}
ob['hueso_cfg'] = {'GARRA_Z': 0.16, 'DIENTES': [-0.95, 0.98, 0.30]}   # y_max, z_max, |x| max
ob['boca'] = [-0.95, 0.30, 0.90]
bpy.ops.wm.save_mainfile()
print('[cfg] ok')
