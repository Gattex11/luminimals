"""(SKYLANCE) CIERRA LA BOCA EN REPOSO. El modelo de Tripo viene con la boca muy abierta y las animaciones
la abren AUN MAS encima (hasta ~50 grados): se ve todo el interior roto. Aqui se gira la mandibula hacia
arriba en la propia malla (con los pesos del rig, igual que el esqueleto) para que el reposo sea la boca
cerrada; las animaciones la abren desde ahi.
Va DESPUES de pez_rig.py y ANTES de pez_boca.py.
Uso: blender --background pez_rig.blend --python pez_cerrar_boca.py -- <salida.blend> [grados=15]
"""
import bpy, sys, math
_a = sys.argv[sys.argv.index('--') + 1:]
OUT = _a[0]
GRADOS = float(_a[1]) if len(_a) > 1 else 15.0
arm = bpy.data.objects['Pez_rig']
ob = bpy.data.objects['Pez']
for pb in arm.pose.bones:
    pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, 0)
arm.pose.bones['jaw'].rotation_euler = (math.radians(-GRADOS), 0, 0)      # x negativo = cerrar
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
ev = ob.evaluated_get(dg).to_mesh()
co = [v.co.copy() for v in ev.vertices]
ob.evaluated_get(dg).to_mesh_clear()
for v, c in zip(ob.data.vertices, co):
    v.co = c
ob.data.update()
arm.pose.bones['jaw'].rotation_euler = (0, 0, 0)
arm['boca_cerrada_grados'] = GRADOS
print('[boca] cerrada %.1f grados en reposo' % GRADOS)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
