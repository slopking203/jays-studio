"""What the cat needs to know about the room, from the same Blender scene the room was baked from:
   light.json  the light arriving from six sides on a grid of places, without direct sun
   heights.png r = where the sun ray through a floor point is first stopped, g = highest surface below 1.25 m
   nav.npz     floor cells taken up by furniture at cat height"""
import sys, os, json, math, time
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.dirname(HERE)); sys.path.insert(0,HERE)
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import build, bake
from lib import *
t0=time.time(); part=sys.argv[1]
sc,M,cams=build.build_all(); panes=bake.close_room(M); build.render_settings(sc,256,256); bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
def geo(pred):
    V=[];F=[];own=[]
    for o in sc.objects:
        if o.type not in('MESH','CURVE') or not pred(o): continue
        e=o.evaluated_get(dg); m=e.to_mesh(); b=len(V); mw=o.matrix_world
        V+= [mw@v.co for v in m.vertices]; F+=[[b+i for i in p.vertices] for p in m.polygons]; own+=[o.name]*len(m.polygons); e.to_mesh_clear()
    return V,F,own
SUN=Vector((-.12,.81,-.575)).normalized()
if part=='maps':
    V,F,own=geo(lambda o:o.visible_shadow and not o.name.startswith(('Backdrop','Shell','SlatWall')))
    T=BVHTree.FromPolygons(V,F); print('bvh',time.time()-t0,flush=True)
    s=.025; x0,z0,w,h=-.5,-7.2,272,300; im=np.zeros((h,w,3),np.uint8)
    for j in range(h):
        for i in range(w):
            x=x0+(i+.5)*s; y=-(z0+(j+.5)*s); f=Vector((x,y,.0005)); up=f-SUN*(2.75/-SUN.z)
            hit=T.ray_cast(up,SUN,(f-up).length-.002)
            if hit[0] is not None: im[j,i,0]=min(255,max(1,round(hit[0].z*100)))
            hit=T.ray_cast(Vector((x,y,1.25)),Vector((0,0,-1)),1.249)
            if hit[0] is not None: im[j,i,1]=min(255,max(0,round(hit[0].z*200)))
    from PIL import Image
    Image.fromarray(im).save('work/heights.png',optimize=True); print('heights',os.path.getsize('work/heights.png'),time.time()-t0,flush=True)
    c=.04; nx,nz=150,130; occ=np.zeros((nz,nx),bool)
    A=np.array([list(v) for v in V])
    tri=[(p[0],p[k],p[k+1]) for p in F for k in range(1,len(p)-1)]; tri=np.array(tri); P=A[tri]
    lo=P[...,2].min(1); hi=P[...,2].max(1); keep=(hi>.03)&(lo<.36); P=P[keep]
    rug=np.array([o.startswith('Rug') for o,p in zip(own,F) for k in range(1,len(p)-1)])[keep]; P=P[~rug]
    e=np.maximum(np.linalg.norm(P[:,1]-P[:,0],axis=1),np.linalg.norm(P[:,2]-P[:,0],axis=1)); n=np.clip((e/.012).astype(int)+1,1,400)
    for k in np.unique(n):
        Q=P[n==k]; a,b=np.meshgrid(np.arange(k+1)/k,np.arange(k+1)/k); m=a+b<=1.0001; a,b=a[m],b[m]
        for st in range(0,len(Q),2000):
            q=Q[st:st+2000]; X=q[:,None,0]*(1-a-b)[None,:,None]+q[:,None,1]*a[None,:,None]+q[:,None,2]*b[None,:,None]; X=X.reshape(-1,3); X=X[(X[:,2]>.03)&(X[:,2]<.36)]
            i=(X[:,0]/c).astype(int); j=((-X[:,1]+5.2)/c).astype(int); ok=(i>=0)&(i<nx)&(j>=0)&(j<nz); occ[j[ok],i[ok]]=True
    np.savez('work/nav.npz',occ=occ); print('nav',occ.mean(),time.time()-t0,flush=True)
else:
    xs=np.linspace(.15,5.85,20); zs=np.linspace(-5.05,-.15,18); ys=np.array([.10,.45,.80]); r=.012
    V=[];F=[];uv=[]; n=len(xs)*len(zs)*len(ys)*6; side=math.ceil(math.sqrt(n)); PX=3; k=0
    ax=[((1,0,0),(0,1,0),(0,0,1)),((-1,0,0),(0,0,1),(0,1,0)),((0,0,1),(1,0,0),(0,1,0)),((0,0,-1),(0,1,0),(1,0,0)),((0,-1,0),(1,0,0),(0,0,1)),((0,1,0),(0,0,1),(1,0,0))]   # +x -x up down +z(three) -z(three)
    for y in ys:
        for z in zs:
            for x in xs:
                c=Vector((x,-z,y))
                for nn,a,b in ax:
                    nn,a,b=Vector(nn),Vector(a),Vector(b)
                    if a.cross(b).dot(nn)<0: a,b=b,a
                    i0=len(V); q=[(-1,-1),(1,-1),(1,1),(-1,1)]; V+=[c+nn*r+(a*u+b*v)*r*.9 for u,v in q]; F.append([i0,i0+1,i0+2,i0+3])
                    cx,cy=k%side,k//side; uv+=[((cx+(u+1)/2)/side,(cy+(v+1)/2)/side) for u,v in q]; k+=1
    me=bpy.data.meshes.new('probes'); me.from_pydata(V,[],F); l=me.uv_layers.new(name='LM')
    for i,u in enumerate(uv): l.data[i].uv=u
    o=bpy.data.objects.new('probes',me); sc.collection.objects.link(o); mat=bpy.data.materials.new('white'); mat.use_nodes=True; nt=mat.node_tree; nt.nodes.clear()
    out=nt.nodes.new('ShaderNodeOutputMaterial'); d=nt.nodes.new('ShaderNodeBsdfDiffuse'); d.inputs[0].default_value=(1,1,1,1); nt.links.new(d.outputs[0],out.inputs[0]); me.materials.append(mat)
    o.visible_shadow=False; o.visible_diffuse=False; o.visible_glossy=False
    im=bpy.data.images.new('b',side*PX,side*PX,float_buffer=True); t=nt.nodes.new('ShaderNodeTexImage'); t.image=im; nt.nodes.active=t; t.select=True
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
    sc.cycles.samples=192; sc.cycles.use_adaptive_sampling=False; sc.cycles.use_denoising=False; sc.render.bake.margin=0; sc.render.bake.target='IMAGE_TEXTURES'
    sun=bpy.data.objects['Sun']; res=[]
    def go():
        bpy.ops.object.bake(type='COMBINED'); a=np.array(im.pixels[:],np.float32).reshape(side*PX,side*PX,4)[...,:3]
        return np.array([a[(q//side)*PX:(q//side)*PX+PX,(q%side)*PX:(q%side)*PX+PX].mean((0,1)) for q in range(k)])
    E=sun.data.energy; sun.data.energy=0; A=go(); print('no sun',time.time()-t0,flush=True); sun.data.energy=E
    F_=bpy.data.objects['WindowFill']; F_.data.energy=0; sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
    sc.render.bake.use_pass_direct=False; B=go(); print('bounce',time.time()-t0,flush=True)
    inside=np.zeros(k//6,bool); VV,FF,_=geo(lambda q:q.name!='probes' and q.visible_shadow and not q.name.startswith('Backdrop')); T=BVHTree.FromPolygons(VV,FF); q=0
    for y in ys:
        for z in zs:
            for x in xs:
                c=Vector((x,-z,y)); hits=0
                for dv in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1)):
                    h=T.ray_cast(c,Vector(dv),3)
                    if h[0] is not None and h[1].dot(Vector(dv))>0: hits+=1
                inside[q]=hits>=3; q+=1
    np.savez('work/probes.npz',A=A.reshape(3,18,20,6,3),B=B.reshape(3,18,20,6,3),inside=inside.reshape(3,18,20),xs=xs,zs=zs,ys=ys,sunE=E,sunC=np.array(sun.data.color)); print('done',time.time()-t0,inside.mean())
