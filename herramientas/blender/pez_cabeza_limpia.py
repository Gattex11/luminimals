"""(SKYLANCE COLT) CABEZA LIMPIA: rehace la cabeza del pez como una malla cerrada y le corta una boca de verdad.

Por que: la boca del modelo de Tripo es un amasijo de laminas de piel cruzadas que se doblan hacia dentro (y
placas sueltas en la garganta). En la comisura esos pliegues salen afuera: losa oscura, trozos claros, huecos.
Ningun parche por encima lo arregla. Aqui se tira esa cabeza y se hace otra:
  1. SOLIDO: con la mandibula cerrada (GRADOS) se mide la distancia a la piel (sin dientes ni piezas sueltas) en
     una rejilla; todo hueco mas estrecho que 2*R (la raja de la boca, los pliegues, la comisura abierta) queda
     DENTRO (cierre morfologico) y OpenVDB saca la superficie: una cabeza cerrada, sin laminas
  2. la comisura (surco que deja el cierre) se alisa (Laplace con caida suave)
  3. BOCA: se corta la raja siguiendo la linea de los labios (de la punta de la mandibula a la comisura). Cada
     labio lleva su tapa: TECHO (con el pico) y SUELO (con la mandibula), que se juntan detras en una curva mas
     honda en el centro (la garganta). Cerrada es una linea limpia; al abrir se ve la boca por dentro
  4. se quita la cabeza vieja del pez (piel delante de YC, placas sueltas); ojos y dientes originales se quedan
  5. UV nuevos + HORNEADO de la textura original; donde la piel vieja estaba rota (comisura) el color se rellena
     suave desde la piel buena. Pesos del original + cabeza/mandibula segun la boca nueva. Se cose al cuerpo en YC.
En reposo la boca queda CERRADA (arm['boca_cerrada_grados']): las animaciones la abren desde ahi.
Sustituye a pez_boca.py + pez_cerrar_boca.py. Va DESPUES de pez_rig.py. Cada fase tiene su PERFIL (medidas).
Uso: blender --background colt_pez_rig.blend --python pez_cabeza_limpia.py -- <salida.blend> [colt|pup]
"""
import bpy, bmesh, sys, math, time
import numpy as np, openvdb as vdb
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

_a = sys.argv[sys.argv.index('--') + 1:]
OUT = _a[0]
PERFIL = _a[1] if len(_a) > 1 else 'colt'
H = 0.003                  # tamano de la rejilla
DIEZMA = 0.35              # densidad de la cabeza nueva
RES = 2048                 # textura horneada
# ---- parametros de cada fase (medidos en el modelo, con la mandibula cerrada GRADOS)
#  GRADOS: cierre de la mandibula en reposo (asi los labios se tocan de punta a comisura)
#  CAJA: rejilla del solido (min, max); la cara y-max es pared (el cuerpo sigue detras)
#  CY, CZ, CX, RAD, IT: surco de la comisura que se alisa;  Y_COM: comisura (fin de la raja)
#  HONDO: lo que la garganta se mete por detras de la comisura (en el centro)
#  YC: corte entre cabeza nueva y cuerpo viejo (seccion de un solo lazo)
#  LABIOS: linea de los labios (punto medio entre labio de arriba y de abajo); L_Y0: delante de esto la linea va
#    justo por debajo del pico (Z_PICO); Y_JT: pasada la punta de la mandibula la linea baja y sale por debajo
#  DIENTE_Z: alto minimo de una pieza suelta para contar como diente;  COLOR_COM: centro de la comisura vieja
#    (color roto que se rellena);  MANCHA: zona (y, z, ry, rz) de manchas pintadas en la comisura vieja (o None)
#  ROJO_MALO: (pez azul) piel horneada rojiza (r > b + esto) = encia/boca vieja: se rellena (None: no)
#  TAPADA: piel a menos de esto de una pieza suelta quitada que estaba POR FUERA (encima de la linea de la boca):
#    estaba tapada, su textura es basura (blanca): se rellena (None: no)
#  LADOS: al rellenar el color, la mandibula y la cabeza no se mezclan (si no, lo claro de abajo sube)
#  R: radio de cierre (por defecto 0.012). ALISAR: otros surcos/bolsas que se alisan como la comisura [(cx, cy, cz, radio, iteraciones)]
#  SEMILLA: tramo y de la barbilla (de ahi se reparte que es mandibula por conectividad)
#  D_MALO: (umbral, rampa) de separacion a la piel vieja para rellenar el color (pico fino: el cierre la separa mas)
#  NORMAL_MALO: si la piel vieja mas cercana mira al otro lado (producto de normales < esto) el color viene de
#    DENTRO del pico viejo (oscuro): se rellena (None: no se mira)
PERFILES = {
    'colt': dict(GRADOS=26.0, CAJA=((-0.19, -1.02, 0.80), (0.19, -0.42, 1.16)),
                 CY=-0.66, CZ=0.968, CX=0.075, RAD=0.04, IT=300, Y_COM=-0.655, HONDO=0.05, YC=-0.47,
                 LABIOS=[(-0.89, 1.0), (-0.86, .999), (-0.84, .9955), (-0.82, .9925), (-0.79, .9895), (-0.77, .987),
                         (-0.745, .983), (-0.72, .981), (-0.70, .9775), (-0.68, .971), (-0.66, .966)],
                 L_Y0=-0.89, Z_PICO=0.994, Y_JT=-0.93, DIENTE_Z=0.015, COLOR_COM=(0.075, -0.655, 0.966),
                 MANCHA=(-0.635, 0.932, 0.03, 0.016), SEMILLA=(-0.80, -0.76), D_MALO=(0.0015, 0.003), NORMAL_MALO=None),
    'pup': dict(GRADOS=17.0, CAJA=((-0.16, -1.05, 0.59), (0.16, -0.37, 0.93)),
                CY=-0.665, CZ=0.799, CX=0.052, RAD=0.03, IT=300, Y_COM=-0.665, HONDO=0.04, YC=-0.42,
                LABIOS=[(-0.97, 0.8705), (-0.95, 0.869), (-0.91, 0.854), (-0.85, 0.843), (-0.81, 0.8335),
                        (-0.77, 0.8245), (-0.73, 0.813), (-0.69, 0.801), (-0.67, 0.8)],
                L_Y0=-0.97, Z_PICO=0.873, Y_JT=-0.985, DIENTE_Z=0.006, COLOR_COM=(0.052, -0.665, 0.799),
                MANCHA=None, SEMILLA=(-0.84, -0.78), D_MALO=(0.008, 0.006), NORMAL_MALO=0.3, ROJO_MALO=0.04, TAPADA=0.037, LADOS=True,
                ALISAR=[(0.055, -0.62, 0.857, 0.035, 400)], R=0.02),
}
PF = PERFILES[PERFIL]
GRADOS = PF['GRADOS']
CY, CZ, CX, RAD, IT = PF['CY'], PF['CZ'], PF['CX'], PF['RAD'], PF['IT']
Y_COM, HONDO, YC = PF['Y_COM'], PF['HONDO'], PF['YC']
LABIOS = np.array(PF['LABIOS'])
L_Y0, Z_PICO, Y_JT = PF['L_Y0'], PF['Z_PICO'], PF['Y_JT']
R = PF.get('R', 0.012)     # radio de cierre de huecos (todo hueco mas estrecho que 2*R queda dentro)
print('[cabeza] perfil', PERFIL)

def solido():
    """1. cabeza cerrada (cierre morfologico + OpenVDB)"""
    t0=time.time()
    arm=bpy.data.objects['Pez_rig']; ob=bpy.data.objects['Pez']; me=ob.data
    # REPOSO de verdad: si el blend trae una accion (p. ej. idle) su pose (giros Y desplazamientos: el root sube)
    # se quedaria horneada en la malla. Se quita la accion mientras se trabaja y se pone todo a cero.
    if arm.animation_data and arm.animation_data.action:
        arm['_accion']=arm.animation_data.action.name; arm.animation_data.action=None
    for pb in arm.pose.bones: pb.rotation_mode='XYZ'; pb.rotation_euler=(0,0,0); pb.location=(0,0,0); pb.scale=(1,1,1)
    arm.pose.bones['jaw'].rotation_euler=(math.radians(-GRADOS),0,0)
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get(); ev=ob.evaluated_get(dg).to_mesh()
    for v,c in zip(me.vertices,[v.co.copy() for v in ev.vertices]): v.co=c
    ob.evaluated_get(dg).to_mesh_clear(); arm.pose.bones['jaw'].rotation_euler=(0,0,0); me.update()
    # piel principal (sin dientes, ojos ni placas sueltas)
    bm=bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    seen=set(); isl=[]
    for v in bm.verts:
        if v.index in seen: continue
        st=[v]; I=[]
        while st:
            x=st.pop()
            if x.index in seen: continue
            seen.add(x.index); I.append(x.index); st.extend(e.other_vert(x) for e in x.link_edges)
        isl.append(I)
    isl.sort(key=len,reverse=True); main=set(isl[0])
    bm.faces.ensure_lookup_table()
    V=np.array([v.co[:] for v in me.vertices])
    F=[tuple(p.vertices) for p in me.polygons if p.vertices[0] in main]
    bvh=BVHTree.FromPolygons([tuple(v) for v in V],F)
    # grid
    lo=np.array(PF['CAJA'][0]); hi=np.array(PF['CAJA'][1])
    n=np.ceil((hi-lo)/H).astype(int)+1
    xs,ys,zs=[lo[i]+H*np.arange(n[i]) for i in range(3)]
    xs-= (xs[0]+xs[-1])/2   # simetrico en x
    print('grid',n, n.prod())
    D=np.full(n,9.0,np.float32)
    lim=R+3*H
    for i,x in enumerate(xs):
        for j,y in enumerate(ys):
            for k,z in enumerate(zs):
                h=bvh.find_nearest(Vector((x,y,z)),lim)
                if h[0] is not None: D[i,j,k]=h[3]
    print('dist %.1fs'%(time.time()-t0))
    libre=D>R; libre[:,-1,:]=False   # el cuerpo sigue detras: esa cara de la caja es pared
    O=np.zeros(n,bool); O[0,:,:]=O[-1,:,:]=O[:,0,:]=O[:,-1,:]=O[:,:,0]=O[:,:,-1]=True; O&=libre
    while True:
        P=np.pad(O,1)
        N=(P[2:,1:-1,1:-1]|P[:-2,1:-1,1:-1]|P[1:-1,2:,1:-1]|P[1:-1,:-2,1:-1]|P[1:-1,1:-1,2:]|P[1:-1,1:-1,:-2])&libre
        N|=O
        if N.sum()==O.sum(): break
        O=N
    print('fuera %d (de %d libres) %.1fs'%(O.sum(),libre.sum(),time.time()-t0))
    # boundary points of O at subvoxel (where D crosses R between O voxel and non-O neighbour)
    pts=[]
    for ax in range(3):
        sl0=[slice(None)]*3; sl1=[slice(None)]*3; sl0[ax]=slice(0,-1); sl1[ax]=slice(1,None)
        a0=O[tuple(sl0)]; a1=O[tuple(sl1)]
        for A,B,s in ((a0,a1,0),(a1,a0,1)):
            idx=np.argwhere(A&~B)
            for p in idx:
                pi=p.copy(); po=p.copy()
                if s==0: po[ax]+=1
                else: pi[ax]+=1
                di=D[tuple(pi)]; do=D[tuple(po)]
                t=np.clip((di-R)/max(di-do,1e-6),0,1)
                q=np.array([xs[pi[0]],ys[pi[1]],zs[pi[2]]])*(1-t)+np.array([xs[po[0]],ys[po[1]],zs[po[2]]])*t
                pts.append(q)
    pts=np.array(pts); print('borde', len(pts))
    kd=KDTree(len(pts))
    for i,p in enumerate(pts): kd.insert(p,i)
    kd.balance()
    LS=np.where(O, 3*H, -3*H).astype(np.float32)
    for i,j,k in np.argwhere(~O):
        c,_,d=kd.find((xs[i],ys[j],zs[k]))
        v=R-d
        if v>-3*H: LS[i,j,k]=v
        if v>3*H: LS[i,j,k]=3*H
    print('campo %.1fs'%(time.time()-t0))
    g=vdb.FloatGrid(); g.copyFromArray(LS); g.background=3*H
    g.transform=vdb.createLinearTransform(np.array([[H,0,0,0],[0,H,0,0],[0,0,H,0],[xs[0],ys[0],zs[0],1]]))
    P_,Q_=g.convertToQuads(0.0)
    print('malla', len(P_), len(Q_))
    nm=bpy.data.meshes.new('cabeza'); nm.from_pydata([tuple(p) for p in P_],[],[tuple(q) for q in Q_]); nm.update()
    co=bpy.data.objects.new('Cabeza',nm); bpy.context.scene.collection.objects.link(co)
    print('ok %.1fs'%(time.time()-t0))

def alisar_comisura():
    """2. surco de la comisura"""
    co=bpy.data.objects['Cabeza']; me=co.data
    V=np.array([v.co[:] for v in me.vertices]); E=np.array([e.vertices[:] for e in me.edges])
    deg=np.bincount(E.ravel(),minlength=len(V)).astype(float)
    def lap(V):
        S_=np.zeros_like(V); np.add.at(S_,E[:,0],V[E[:,1]]); np.add.at(S_,E[:,1],V[E[:,0]])
        return S_/deg[:,None]-V
    for cx,cy,cz,rad,it in [(CX,CY,CZ,RAD,IT)]+PF.get('ALISAR',[]):
        dist=np.sqrt((np.abs(V[:,0])-cx)**2+((V[:,1]-cy)*0.8)**2+(V[:,2]-cz)**2)
        f=np.clip(1-dist/rad,0,1); f=f*f*(3-2*f); f=f[:,None]
        print('zona',int((f>0).sum()))
        for _ in range(int(it)): V=V+0.5*f*lap(V)
    for v,c in zip(me.vertices,V): v.co=c
    me.update()

def cortar_boca():
    """3. raja, techo, suelo y garganta"""
    C=np.polyfit(LABIOS[:,0],LABIOS[:,1],2)
    def zb(y):
        z=np.polyval(C,min(max(y,L_Y0),-0.6))
        if y<L_Y0+0.02: z=min(z,Z_PICO+(z-Z_PICO)*max(0.0,(y-L_Y0)/0.02))   # delante: justo por debajo del pico
        if y<Y_JT: z-= (Y_JT-y)*6.0             # pasada la mandibula baja y sale por debajo del pico
        return float(z)
    co=bpy.data.objects['Cabeza']; me=co.data
    md=co.modifiers.new('d','DECIMATE'); md.ratio=DIEZMA; md.use_symmetry=True; md.symmetry_axis='X'
    bpy.context.view_layer.objects.active=co; bpy.ops.object.modifier_apply(modifier='d')
    print('caras tras diezmar',len(me.polygons))
    bm=bmesh.new(); bm.from_mesh(me); dl=bm.verts.layers.int.new('boca')   # 1 techo/labio arriba, 2 suelo/labio abajo, 3 fondo
    for v in bm.verts: v.co.z-=zb(v.co.y)          # espacio "doblado": la linea de la boca es el plano z=0
    r=bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=(0,0,0),plane_no=(0,0,1))
    cut=[e for e in r['geom_cut'] if isinstance(e,bmesh.types.BMEdge)]
    raja=[e for e in cut if all(v.co.y<Y_COM for v in e.verts)]
    print('cortes',len(cut),'raja',len(raja))
    # extremos de la raja (comisuras): vertices de la raja con una sola arista de raja
    cnt={}
    for e in raja:
        for v in e.verts: cnt[v]=cnt.get(v,0)+1
    ext=[v for v,c in cnt.items() if c==1]
    print('extremos',[(round(v.co.x,3),round(v.co.y,3)) for v in ext])
    bmesh.ops.split_edges(bm,edges=raja)
    bm.verts.ensure_lookup_table()
    # bordes abiertos = labio de arriba y de abajo
    bd=[e for e in bm.edges if e.is_boundary]
    def lado(v):
        zs=[f.calc_center_median().z for f in v.link_faces]
        return 1 if np.mean(zs)>0 else -1
    arriba=set(); abajo=set()
    for e in bd:
        for v in e.verts:
            if len(v.link_faces)==0: continue
            (arriba if lado(v)>0 else abajo).add(v)
    com=list(ext); arriba|=set(com); abajo|=set(com)
    print('labio arriba',len(arriba),'abajo',len(abajo),'comisuras',len(com))
    # cadena ordenada de cada labio (de comisura derecha a izquierda)
    def cadena(S):
        adj={}
        for e in bd:
            a_,b_=e.verts
            if a_ in S and b_ in S and (lado_e(e)==lado_S(S)):
                adj.setdefault(a_,[]).append(b_); adj.setdefault(b_,[]).append(a_)
        ini=max(com,key=lambda v:v.co.x); fin=min(com,key=lambda v:v.co.x)
        out=[ini]; prev=None; cur=ini
        while cur is not fin:
            nx=[w for w in adj[cur] if w is not prev]
            prev,cur=cur,nx[0]; out.append(cur)
            if len(out)>5000: raise Exception('cadena')
        return out
    def lado_e(e): return 1 if e.link_faces[0].calc_center_median().z>0 else -1
    def lado_S(S): return 1 if S is arriba else -1
    ca=cadena(arriba); cb=cadena(abajo)
    # borde de los labios sin dientes de sierra: suavizado a lo largo de la cadena (en espacio doblado z=0)
    for _ in range(25):
        nuevo=[ca[0].co.copy()]+[(ca[i-1].co+ca[i].co*2+ca[i+1].co)/4 for i in range(1,len(ca)-1)]+[ca[-1].co.copy()]
        for v,c in zip(ca,nuevo): v.co=c; v.co.z=0.0
    for v_a,v_b in zip(ca,cb):
        if v_b is not v_a: v_b.co=v_a.co.copy()
    print('cadenas',len(ca),len(cb))
    # curva del fondo (garganta): de la comisura derecha a la izquierda, por dentro, mas honda en el centro
    xr=ca[0].co.x; xl=ca[-1].co.x; yc=(ca[0].co.y+ca[-1].co.y)/2
    nB=max(int((xr-xl)/0.006),6)
    fondo=[]
    for i in range(1,nB):
        x=xr+(xl-xr)*i/nB; t=(x-(xr+xl)/2)/((xr-xl)/2)
        fondo.append(bm.verts.new((x,yc+HONDO*(1-t*t),0.0)))
    pal=bm.verts.new((0,0,0)) # placeholder no usado
    bm.verts.remove(pal)
    def tapa(chain,dz,mat):
        loop=chain+fondo[::-1] if dz>0 else chain+fondo[::-1]
        f=bm.faces.new(loop if dz<0 else loop[::-1])
        f.material_index=mat
        res=bmesh.ops.triangulate(bm,faces=[f],quad_method='BEAUTY',ngon_method='BEAUTY')
        return res['faces']
    nmat=1
    techo=tapa(ca,1,nmat); suelo=tapa(cb,-1,nmat)
    # orientar: el techo mira hacia abajo (a la boca), el suelo hacia arriba
    for fs,want in ((techo,-1),(suelo,1)):
        if np.mean([f.normal.z for f in fs])*want<0:
            for f in fs: f.normal_flip()
    # separar un pelo techo y suelo en reposo (sin caras coincidentes), salvo labios y fondo
    lab=set(ca)|set(cb)|set(fondo)
    vt=set(v for f in techo for v in f.verts if v not in lab); vs=set(v for f in suelo for v in f.verts if v not in lab)
    for v in vt: v.co.z+=0.0015
    for v in vs: v.co.z-=0.0015
    for v in bm.verts: v.co.z+=zb(v.co.y)
    # marcar grupos para los pasos siguientes

    for v in ca: v[dl]=1
    for v in vt: v[dl]=1
    for v in cb: v[dl]=2
    for v in vs: v[dl]=2
    for v in fondo+com: v[dl]=3
    # lado de cada vertice de FUERA delante de la comisura: por conectividad (la raja separa arriba y abajo)
    bm.verts.ensure_lookup_table()
    semilla=min((v for v in bm.verts if PF['SEMILLA'][0]<v.co.y<PF['SEMILLA'][1] and v[dl]==0), key=lambda v: v.co.z)   # barbilla
    Y_CORTE=min(v.co.y for v in com)-0.0003
    pila=[semilla]; vis={semilla}
    while pila:
        x=pila.pop()
        for e in x.link_edges:
            o=e.other_vert(x)
            if o in vis or o.co.y>=Y_CORTE or o[dl] in (1,3): continue
            vis.add(o); pila.append(o)
    n2=0
    for v in vis:
        if v[dl]==0: v[dl]=2; n2+=1
    print('vertices de fuera de la mandibula', n2)
    me.materials.clear()
    mp=bpy.data.materials.new('piel_cabeza'); mp.diffuse_color=(0.75,0.75,0.8,1); me.materials.append(mp)
    m=bpy.data.materials.get('boca_interior') or bpy.data.materials.new('boca_interior')
    m.diffuse_color=(0.05,0.008,0.012,1)
    me.materials.append(m)
    bm.to_mesh(me); bm.free()

TAPADAS = []
def quitar_cabeza_vieja():
    """4. fuera la piel vieja delante de YC y las placas sueltas"""
    Cf=np.polyfit(LABIOS[:,0],LABIOS[:,1],2); zb=lambda y: float(np.polyval(Cf,min(max(y,L_Y0),-0.6)))
    ob=bpy.data.objects['Pez']; me=ob.data; arm=bpy.data.objects['Pez_rig']
    co=bpy.data.objects['Cabeza']; mc=co.data
    def sm(a_,b_,x): t=min(max((x-a_)/(b_-a_),0.0),1.0); return t*t*(3-2*t)
    # ---------- islas del pez
    bm=bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    seen=set(); isl=[]
    for v in bm.verts:
        if v.index in seen: continue
        st=[v]; I=[]
        while st:
            x=st.pop()
            if x.index in seen: continue
            seen.add(x.index); I.append(x.index); st.extend(e.other_vert(x) for e in x.link_edges)
        isl.append(I)
    isl.sort(key=len,reverse=True)
    V=np.array([v.co[:] for v in me.vertices])
    main=isl[0]
    # pesos originales (para pasarlos a la cabeza nueva)
    NG=len(ob.vertex_groups); Wo=np.zeros((len(V),NG))
    for v in me.vertices:
        for g in v.groups: Wo[v.index,g.group]=g.weight
    kd=KDTree(len(main))
    for i in main: kd.insert(V[i],i)
    kd.balance()
    basura=[]; nd=0; no=0
    for I in isl[1:]:
        c=V[I].mean(0); p=np.ptp(V[I],0)
        if c[1]>YC: continue
        ojo=len(I)>=80 and p.max()<0.1
        diente=p[0]<0.03 and p[1]<0.03 and PF['DIENTE_Z']<p[2]<0.05
        if ojo: no+=1
        elif diente: nd+=1
        else: basura+=I
    print('ojos',no,'dientes',nd,'piezas sueltas fuera',len(basura))
    # piezas quitadas que tapaban piel por fuera (encima de la boca): esa piel no se veia y su textura no vale
    TAPADAS.clear()
    for I in isl[1:]:
        c=V[I].mean(0)
        if c[1]<=YC and set(I)<=set(basura) and c[2]>zb(c[1])+0.02: TAPADAS.extend(V[I].tolist())
    print('[cabeza] piel tapada por piezas quitadas: %d puntos'%len(TAPADAS))
    # ---------- fuente para el horneado: copia de la piel original
    src=ob.copy(); src.data=me.copy(); src.name='Fuente'; bpy.context.scene.collection.objects.link(src)
    src.modifiers.clear(); src.parent=None; src.matrix_world=ob.matrix_world.copy()
    bs=bmesh.new(); bs.from_mesh(src.data); bs.verts.ensure_lookup_table(); ms=set(main)
    bmesh.ops.delete(bs,geom=[v for v in bs.verts if v.index not in ms],context='VERTS'); bs.to_mesh(src.data); bs.free()
    # ---------- quitar la cabeza vieja (piel y piezas sueltas) del pez. Se marca con capas ANTES de cortar
    #            (los indices cambian al cortar)
    fl=bm.faces.layers.int.new('es_main'); vl=bm.verts.layers.int.new('basura')
    bm.faces.ensure_lookup_table()
    bas=set(basura)
    for f in bm.faces: f[fl]=1 if f.verts[0].index in ms else 0
    for v in bm.verts: v[vl]=1 if v.index in bas else 0
    caras_main=[f for f in bm.faces if f[fl]]
    bmesh.ops.bisect_plane(bm,geom=list({e for f in caras_main for e in f.edges})+caras_main+list({v for f in caras_main for v in f.verts}),plane_co=(0,YC,0),plane_no=(0,1,0))
    quitar=[f for f in bm.faces if f[fl] and f.calc_center_median().y<YC]
    bmesh.ops.delete(bm,geom=quitar,context='FACES')
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if v[vl]],context='VERTS')
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    print('caras de piel vieja quitadas',len(quitar))
    bm.faces.layers.int.remove(fl); bm.verts.layers.int.remove(vl)
    bm.to_mesh(me); bm.free()
    # ---------- cabeza nueva: cortar en YC
    b2=bmesh.new(); b2.from_mesh(mc)
    bmesh.ops.bisect_plane(b2,geom=b2.verts[:]+b2.edges[:]+b2.faces[:],plane_co=(0,YC,0),plane_no=(0,1,0))
    bmesh.ops.delete(b2,geom=[f for f in b2.faces if f.calc_center_median().y>YC],context='FACES')
    bmesh.ops.delete(b2,geom=[v for v in b2.verts if not v.link_faces],context='VERTS')
    b2.to_mesh(mc); b2.free()
    print('cabeza nueva caras',len(mc.polygons))

def hornear_pesar_coser():
    """5. textura, pesos y costura con el cuerpo"""
    Cf=np.polyfit(LABIOS[:,0],LABIOS[:,1],2); zb=lambda y: float(np.polyval(Cf,min(max(y,L_Y0),-0.6)))
    def sm(a_,b_,x): t=min(max((x-a_)/(b_-a_),0.0),1.0); return t*t*(3-2*t)
    scn=bpy.context.scene
    ob=bpy.data.objects['Pez']; me=ob.data; arm=bpy.data.objects['Pez_rig']
    co=bpy.data.objects['Cabeza']; mc=co.data; src=bpy.data.objects['Fuente']
    def solo(*obs, activo=None):
        for o in bpy.context.view_layer.objects: o.select_set(False)
        for o in obs: o.select_set(True)
        bpy.context.view_layer.objects.active=activo or obs[0]
    # ---------- 1. UV de la cabeza nueva
    UVN=me.uv_layers.active.name
    mc.uv_layers.new(name=UVN)
    solo(co); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
    bpy.ops.object.mode_set(mode='OBJECT')
    for p in mc.polygons: p.use_smooth=True
    # ---------- 2. hornear la textura original (color) sobre la cabeza nueva
    img=bpy.data.images.new('cabeza_piel',RES,RES,alpha=False)
    mp=mc.materials[0]; mp.use_nodes=True; nt=mp.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    outp=nt.nodes.new('ShaderNodeOutputMaterial'); bs=nt.nodes.new('ShaderNodeBsdfPrincipled'); tx=nt.nodes.new('ShaderNodeTexImage'); tx.image=img
    nt.links.new(tx.outputs['Color'],bs.inputs['Base Color']); nt.links.new(bs.outputs['BSDF'],outp.inputs['Surface'])
    bs.inputs['Roughness'].default_value=1.0
    nt.nodes.active=tx
    mb=mc.materials[1]; mb.use_nodes=True; nb=mb.node_tree
    for n in list(nb.nodes): nb.nodes.remove(n)
    o2=nb.nodes.new('ShaderNodeOutputMaterial'); b2=nb.nodes.new('ShaderNodeBsdfPrincipled'); b2.inputs['Base Color'].default_value=(0.05,0.008,0.012,1)
    b2.inputs['Roughness'].default_value=1.0; nb.links.new(b2.outputs['BSDF'],o2.inputs['Surface'])
    t2=nb.nodes.new('ShaderNodeTexImage'); t2.image=img; nb.nodes.active=t2       # solo para el horneado
    scn.render.engine='CYCLES'; scn.cycles.samples=4; scn.cycles.device='CPU'
    bk=scn.render.bake; bk.use_selected_to_active=True; bk.cage_extrusion=0.02; bk.max_ray_distance=0.08; bk.margin=16
    bk.use_pass_direct=False; bk.use_pass_indirect=False; bk.use_pass_color=True
    solo(src,co,activo=co)
    bpy.ops.object.bake(type='DIFFUSE',pass_filter={'COLOR'})
    nb.nodes.remove(t2)
    print('[cabeza] horneado %dx%d'%(RES,RES))
    # ---------- 2b. donde la cabeza nueva NO coincide con la piel vieja (comisura rellenada, pliegues), el
    #      horneado copia colores de trozos rotos: ahi el color se rellena suave desde la piel buena de alrededor
    Vs_=[v.co.copy() for v in src.data.vertices]
    bvh_s=BVHTree.FromPolygons(Vs_,[tuple(p.vertices) for p in src.data.polygons])
    PX=np.array(img.pixels[:],dtype=np.float32).reshape(RES,RES,4)
    uvc=mc.uv_layers[UVN]
    NV=len(mc.vertices); col=np.zeros((NV,3)); cnt=np.zeros(NV)
    for l in mc.loops:
        u,v=uvc.data[l.index].uv
        col[l.vertex_index]+=PX[min(int(v*RES),RES-1),min(int(u*RES),RES-1),:3]; cnt[l.vertex_index]+=1
    col/=np.maximum(cnt,1)[:,None]
    bo_=np.array([x.value for x in mc.attributes['boca'].data])
    malo=np.zeros(NV)
    for v in mc.vertices:
        h=bvh_s.find_nearest(v.co)
        d=h[3] if h[0] is not None else 1.0
        c=v.co; ccx,ccy,ccz=PF['COLOR_COM']; dc=math.sqrt((abs(c.x)-ccx)**2+((c.y-ccy)*0.8)**2+(c.z-ccz)**2)
        d0,dr=PF['D_MALO']; m=max(min(max((d-d0)/dr,0),1), min(max((0.035-dc)/0.012,0),1))
        if PF['NORMAL_MALO'] is not None and h[0] is not None and d>0.0007 and h[1].dot(v.normal)<PF['NORMAL_MALO']: m=1.0
        if bo_[v.index] in (1,2,3) and c.y>Y_COM-0.045: m=1.0          # labios cerca de la comisura
        malo[v.index]=m
    # manchas de la comisura vieja pintadas en la textura (la superficie coincide, pero el color es de trozos
    # rotos): en una zona amplia alrededor, lo que se aparta mucho del color medio de alrededor tambien se rellena
    E0=np.array([e.vertices[:] for e in mc.edges]); dg0=np.bincount(E0.ravel(),minlength=NV).astype(float)
    lum=col@np.array([0.3,0.59,0.11]); ls=lum.copy()
    for _ in range(40):
        S_=np.zeros(NV); np.add.at(S_,E0[:,0],ls[E0[:,1]]); np.add.at(S_,E0[:,1],ls[E0[:,0]]); ls=0.5*ls+0.5*S_/dg0
    Vc_=np.array([v.co[:] for v in mc.vertices])
    if PF['MANCHA']:
        my,mz_,ry,rz=PF['MANCHA']; zona=np.sqrt(((Vc_[:,1]-my)/ry)**2+((Vc_[:,2]-mz_)/rz)**2)<1.0
    else:
        zona=np.zeros(NV,bool)
    zona2=(Vc_[:,1]>Y_COM-0.07)&(Vc_[:,1]<Y_COM)&(np.abs(Vc_[:,2]-np.array([zb(y) for y in Vc_[:,1]]))<0.022)
    mancha=(zona&(np.abs(lum-ls)>0.08))|(zona2&(lum<ls-0.1))
    for _ in range(2):
        S_=np.zeros(NV); np.add.at(S_,E0[:,0],mancha[E0[:,1]].astype(float)); np.add.at(S_,E0[:,1],mancha[E0[:,0]].astype(float)); mancha=mancha|((S_>0)&(zona|zona2))
    malo=np.maximum(malo,mancha.astype(float))
    if PF.get('TAPADA') and TAPADAS:
        kt=KDTree(len(TAPADAS))
        for i,q in enumerate(TAPADAS): kt.insert(q,i)
        kt.balance()
        tap=np.array([kt.find(v.co)[2]<PF['TAPADA'] for v in mc.vertices])
        malo=np.maximum(malo,tap.astype(float))
        print('[cabeza] piel que estaba tapada rellenada',int(tap.sum()))
    else:
        tap=np.zeros(NV,bool)
    if PF.get('ROJO_MALO') is not None:
        rojo=col[:,0]>col[:,2]+PF['ROJO_MALO']
        for _ in range(2):
            S_=np.zeros(NV); np.add.at(S_,E0[:,0],rojo[E0[:,1]].astype(float)); np.add.at(S_,E0[:,1],rojo[E0[:,0]].astype(float)); rojo=rojo|(S_>0)
        malo=np.maximum(malo,rojo.astype(float))
        print('[cabeza] piel rojiza (encia vieja) rellenada',int(rojo.sum()))
    print('[cabeza] manchas en la comisura',int(mancha.sum()))
    interior=np.array([0]*NV)
    for p in mc.polygons:
        if p.material_index==1:
            for vi in p.vertices: interior[vi]=1
    malo[interior==1]=np.where(bo_[interior==1]==0,malo[interior==1],malo[interior==1])
    E_=np.array([e.vertices[:] for e in mc.edges])
    # vecinos solo de piel (no a traves del interior de la boca)
    okE=~((interior[E_[:,0]]==1)&(bo_[E_[:,0]]==0)) 
    EF=E_
    if PF.get('LADOS'):
        # el color no cruza la linea de la boca (alargada recta por detras de la comisura): lo de debajo (mandibula,
        # mejilla clara) y lo de encima (cabeza azul) no se mezclan (cerrada, los labios se tocan)
        Vl=np.array([v.co[:] for v in mc.vertices])
        zl=np.array([float(np.polyval(Cf,min(max(y,L_Y0),Y_COM))) for y in Vl[:,1]])
        ab=(Vl[:,2]<=zl)|(bo_==2); EF=E_[ab[E_[:,0]]==ab[E_[:,1]]]
    deg_=np.maximum(np.bincount(EF.ravel(),minlength=NV).astype(float),1)
    fijo=malo<0.5
    C=col.copy()
    for _ in range(600):
        S_=np.zeros_like(C); np.add.at(S_,EF[:,0],C[EF[:,1]]); np.add.at(S_,EF[:,1],C[EF[:,0]])
        C=np.where(fijo[:,None],col,S_/deg_[:,None])
    # mezcla suave en el borde de la zona
    mz=malo.copy()
    for _ in range(3):
        S_=np.zeros(NV); np.add.at(S_,E_[:,0],mz[E_[:,1]]); np.add.at(S_,E_[:,1],mz[E_[:,0]]); mz=np.maximum(mz,0.6*S_/deg_)
    print('[cabeza] color rellenado en %d vertices'%int((mz>0.05).sum()))
    ca=mc.color_attributes.new('relleno','FLOAT_COLOR','POINT'); ma=mc.attributes.new('malo','FLOAT','POINT')
    for i in range(NV):
        ca.data[i].color=(*C[i],1.0); ma.data[i].value=float(mz[i])
    img2=bpy.data.images.new('cabeza_piel_ok',RES,RES,alpha=False)
    for n in list(nt.nodes): nt.nodes.remove(n)
    outp=nt.nodes.new('ShaderNodeOutputMaterial'); em=nt.nodes.new('ShaderNodeEmission'); t1=nt.nodes.new('ShaderNodeTexImage'); t1.image=img
    cr=nt.nodes.new('ShaderNodeVertexColor'); cr.layer_name='relleno'; at=nt.nodes.new('ShaderNodeAttribute'); at.attribute_name='malo'
    mx=nt.nodes.new('ShaderNodeMixRGB'); nt.links.new(at.outputs['Fac'],mx.inputs[0]); nt.links.new(t1.outputs['Color'],mx.inputs[1]); nt.links.new(cr.outputs['Color'],mx.inputs[2])
    nt.links.new(mx.outputs[0],em.inputs['Color']); nt.links.new(em.outputs[0],outp.inputs['Surface'])
    t3=nt.nodes.new('ShaderNodeTexImage'); t3.image=img2; nt.nodes.active=t3
    t4=nb.nodes.new('ShaderNodeTexImage'); t4.image=img2; nb.nodes.active=t4
    bk.use_selected_to_active=False
    solo(co); bpy.ops.object.bake(type='EMIT')
    nb.nodes.remove(t4)
    for n in list(nt.nodes): nt.nodes.remove(n)
    outp=nt.nodes.new('ShaderNodeOutputMaterial'); bs=nt.nodes.new('ShaderNodeBsdfPrincipled'); tx=nt.nodes.new('ShaderNodeTexImage'); tx.image=img2
    nt.links.new(tx.outputs['Color'],bs.inputs['Base Color']); nt.links.new(bs.outputs['BSDF'],outp.inputs['Surface']); bs.inputs['Roughness'].default_value=1.0
    img2.pack(); bpy.data.images.remove(img)
    mc.color_attributes.remove(mc.color_attributes['relleno']); mc.attributes.remove(mc.attributes['malo'])
    # ---------- 3. pesos: los del original por cercania; cabeza/mandibula segun la boca nueva
    Vs=np.array([v.co[:] for v in src.data.vertices])
    kd=KDTree(len(Vs))
    for i,p in enumerate(Vs): kd.insert(p,i)
    kd.balance()
    NG=len(ob.vertex_groups); names=[g.name for g in ob.vertex_groups]
    Ws=np.zeros((len(Vs),NG))
    for v in src.data.vertices:
        for g in v.groups: Ws[v.index,g.group]=g.weight
    gH=names.index('head'); gJ=names.index('jaw')
    for n in names: co.vertex_groups.new(name=n)
    bo=np.array([x.value for x in mc.attributes['boca'].data])
    Vc=np.array([v.co[:] for v in mc.vertices])
    for i,(p,g) in enumerate(zip(Vc,bo)):
        ws=[]; ds=[]
        for q,j,d in kd.find_n(p,4): ws.append(Ws[j]); ds.append(max(d,1e-4))
        w=np.average(ws,axis=0,weights=1/np.array(ds))
        tot=w[gH]+w[gJ]
        y,z=p[1],p[2]
        if g==1: f=0.0
        elif g==2: f=1.0
        elif g==3: f=0.5
        elif y<Y_COM-0.001: f=0.0
        else:
            f=sm(zb(y)+0.015,zb(y)-0.015,z)*sm(Y_COM+0.045,Y_COM,y)
            tj=w[gJ]/tot if tot>1e-6 else 0.0
            f=max(f,tj*sm(zb(y)-0.02,zb(y)-0.04,z))
        if tot>1e-6 and y<-0.50:
            w[gJ]=tot*f; w[gH]=tot*(1-f)
        for k in np.nonzero(w>0.004)[0]:
            co.vertex_groups[int(k)].add([i],float(w[k]),'REPLACE')
    # ---------- 4. unir y coser con el cuerpo
    nP=len(me.vertices)
    solo(ob,co,activo=ob); bpy.ops.object.join()
    bm=bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table()
    uvl=bm.loops.layers.uv[UVN]
    def lazo(cabeza):
        es=[e for e in bm.edges if e.is_boundary and all(abs(v.co.y-YC)<0.003 for v in e.verts) and ((e.verts[0].index>=nP)==cabeza)]
        adj={}
        for e in es:
            u,w_=e.verts; adj.setdefault(u,[]).append(w_); adj.setdefault(w_,[]).append(u)
        ini=next(iter(adj)); out=[ini]; prev=None; cur=ini
        while True:
            nx=[w_ for w_ in adj[cur] if w_ is not prev]
            if not nx or nx[0] is ini: break
            prev,cur=cur,nx[0]; out.append(cur)
        return out
    A=lazo(False); Bc=lazo(True)
    print('[cabeza] coser: lazo cuerpo %d, lazo cabeza %d'%(len(A),len(Bc)))
    cx=np.mean([v.co.x for v in A]); cz=np.mean([v.co.z for v in A])
    ang=lambda v: math.atan2(v.co.z-cz,v.co.x-cx)
    def ordena(L):
        if (ang(L[1])-ang(L[0]))%(2*math.pi)>math.pi: L=L[::-1]
        k=min(range(len(L)),key=lambda i: ang(L[i])%(2*math.pi)); return L[k:]+L[:k]
    A=ordena(A); Bc=ordena(Bc)
    ta=[ang(v)%(2*math.pi) for v in A]+[2*math.pi+ang(A[0])%(2*math.pi)]
    tb=[ang(v)%(2*math.pi) for v in Bc]+[2*math.pi+ang(Bc[0])%(2*math.pi)]
    A2=A+[A[0]]; B2=Bc+[Bc[0]]
    i=j=0; nuevas=[]
    while i<len(A) or j<len(Bc):
        if j>=len(Bc) or (i<len(A) and ta[i+1]<=tb[j+1]):
            f=bm.faces.new((A2[i],A2[i+1],B2[j])); i+=1
        else:
            f=bm.faces.new((A2[i],B2[j+1],B2[j])); j+=1
        nuevas.append(f)
    # orientacion: igual que la cara vecina del cuerpo
    f0=nuevas[0]; e0=[e for e in f0.edges if len(e.link_faces)==2][0]
    otra=[f for f in e0.link_faces if f is not f0][0]
    def dirr(f,e):
        for l in f.loops:
            if l.edge is e: return l.vert
    if dirr(f0,e0) is dirr(otra,e0):
        for f in nuevas: f.normal_flip()
    # material y UV de la cabeza en la costura: cada vertice del cuerpo toma el UV del vertice de cabeza mas cercano
    ic=[m.name for m in me.materials].index('piel_cabeza')
    uvB={}
    for v in Bc:
        for l in v.link_loops:
            if l.face not in nuevas: uvB[v]=l[uvl].uv.copy(); break
    for f in nuevas:
        f.material_index=ic; f.smooth=True
        for l in f.loops:
            v=l.vert
            l[uvl].uv=uvB[v] if v in uvB else uvB[min(Bc,key=lambda b:(b.co-v.co).length)]
    bm.to_mesh(me); bm.free()
    bpy.data.objects.remove(src)
    arm['boca_cerrada_grados']=GRADOS
    for pb in arm.pose.bones: pb.rotation_mode='XYZ'; pb.rotation_euler=(0,0,0); pb.location=(0,0,0); pb.scale=(1,1,1)
    if '_accion' in arm:
        arm.animation_data.action=bpy.data.actions.get(arm['_accion']); del arm['_accion']
    scn.render.engine='BLENDER_EEVEE'
    print('[cabeza] lista: %d vertices, %d caras'%(len(me.vertices),len(me.polygons)))

solido()
alisar_comisura()
cortar_boca()
quitar_cabeza_vieja()
hornear_pesar_coser()
bpy.ops.wm.save_as_mainfile(filepath=OUT)
