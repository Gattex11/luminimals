"""(PHARADRAX) Ayuda para sacar fotos rapidas en Cycles sin ventana: setup(tamano, muestras) y shot(camara, vista, ruta, centro, ancho)"""
import bpy,math,sys
from mathutils import Vector
def setup(res=500,samples=12):
    s=bpy.context.scene
    s.render.engine='CYCLES'; s.cycles.samples=samples; s.cycles.use_denoising=True; s.cycles.device='CPU'
    s.render.resolution_x=res; s.render.resolution_y=res; s.render.resolution_percentage=100
    s.view_settings.view_transform='Standard'
    w=bpy.data.worlds.new('W'); s.world=w; w.use_nodes=True
    w.node_tree.nodes['Background'].inputs[0].default_value=(.75,.78,.85,1); w.node_tree.nodes['Background'].inputs[1].default_value=.8
    l=bpy.data.objects.new('sol',bpy.data.lights.new('sol','SUN')); l.data.energy=2; l.rotation_euler=(.7,.3,-.5); s.collection.objects.link(l)
    c=bpy.data.objects.new('camx',bpy.data.cameras.new('camx')); s.collection.objects.link(c); s.camera=c; c.data.type='ORTHO'
    return c
VIS={'front':(0,-1,.05),'back':(0,1,.1),'left':(-1,0,.05),'right':(1,0,.05),'top':(0,-.01,1),'tq':(.7,-1,.35),'bot':(0,-.3,-1),'tq2':(-.8,.9,.4)}
def shot(c,view,path,center=(0,0,.36),size=1.15):
    d=Vector(VIS[view] if isinstance(view,str) else view).normalized(); ce=Vector(center)
    c.location=ce+d*5; c.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); c.data.ortho_scale=size
    bpy.context.scene.render.filepath=path; bpy.ops.render.render(write_still=True)
