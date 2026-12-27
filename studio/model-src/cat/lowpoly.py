"""dense body -> full and lite meshes with skin weights and texture coordinates (Blender module)."""
import sys, json, time; sys.path.insert(0,'.')
import bpy, bmesh, numpy as np
from mathutils import Vector
from rig import BONES
from shape import body, grad, EARB, EART
t0=time.time()
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
z=np.load('work/dense.npz'); b=lambda p:(p[0],-p[2],p[1])            # to Blender: z up, facing -y
V=z['v'][:, [0,2,1]]*np.array([1,-1,1])
me=bpy.data.meshes.new('cat'); me.from_pydata(V.tolist(),[],z['f'].tolist()); me.update()
o=bpy.data.objects.new('cat',me); sc.collection.objects.link(o)
def act(x):
    bpy.ops.object.select_all(action='DESELECT'); x.select_set(True); bpy.context.view_layer.objects.active=x
act(o)
# keep more triangles on the head and paws
def dec(ob,target,fac=.55):
    vg=ob.vertex_groups.new(name='keep'); co=np.array([v.co for v in ob.data.vertices])
    zf=-co[:,1]; y=co[:,2]
    w=np.where((zf>.20)&(y>.26),1.0,0.0); w=np.maximum(w,np.where(y<.03,.3,0)); w=1-np.maximum(w,.10)
    for lev in np.unique(w): vg.add(np.nonzero(w==lev)[0].tolist(),float(lev),'REPLACE')
    m=ob.modifiers.new('d','DECIMATE'); m.vertex_group='keep'; m.vertex_group_factor=fac; m.use_symmetry=True; m.symmetry_axis='X'
    lo_,hi_=0.0,1.0
    for _ in range(9):
        m.ratio=(lo_+hi_)/2; bpy.context.view_layer.update(); c=m.face_count
        if c>target: hi_=m.ratio
        else: lo_=m.ratio
    m.ratio=lo_
    act(ob); bpy.ops.object.modifier_apply(modifier='d'); ob.vertex_groups.clear()
# a halfway mesh first, for clean weights
dec(o,30000,0.0); print('30k',time.time()-t0)
arm=bpy.data.armatures.new('rig'); ao=bpy.data.objects.new('rig',arm); sc.collection.objects.link(ao); act(ao)
bpy.ops.object.mode_set(mode='EDIT')
for n,h,t in BONES:
    e=arm.edit_bones.new(n); e.head=b(h); e.tail=b(t)
bpy.ops.object.mode_set(mode='OBJECT')
mid=o
out={}
def weights(ob):
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); ao.select_set(True); bpy.context.view_layer.objects.active=ao
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    names={g.index:g.name for g in ob.vertex_groups}; idx={n:i for i,(n,_,_) in enumerate(BONES)}
    W=np.zeros((len(ob.data.vertices),len(BONES)),np.float32)
    for v in ob.data.vertices:
        for g in v.groups: W[v.index,idx[names[g.group]]]=g.weight
    return W
Wm=weights(mid); print('weights',time.time()-t0,'empty',int((Wm.sum(1)<.01).sum()))
Pm=np.array([v.co for v in mid.data.vertices])
from scipy.spatial import cKDTree
T=cKDTree(Pm)
for name,target in [a for a in (('full',8200),('lite',2700)) if a[0] in sys.argv[1:]]:
    ob=mid.copy(); ob.data=mid.data.copy(); ob.modifiers.clear(); ob.vertex_groups.clear(); ob.parent=None; sc.collection.objects.link(ob); dec(ob,target,0.0)
    # back onto the true surface
    P=np.array([v.co for v in ob.data.vertices]); p=np.stack([P[:,0],P[:,2],-P[:,1]],-1).astype(float)
    for _ in range(3):
        g=grad(p); p-=np.clip(body(p),-.002,.002)[:,None]*g*.8
    p[:,1]=np.maximum(p[:,1],0)
    for v,q in zip(ob.data.vertices,p): v.co=(q[0],-q[2],q[1])
    ob.data.update(); act(ob)
    d,i=T.query(np.stack([p[:,0],-p[:,2],p[:,1]],-1),k=8); w=1/(d+1e-3)**2; W=(Wm[i]*w[...,None]).sum(1)/w.sum(1)[:,None]
    # cut the skin into a few large pieces along lines that stay out of sight
    bm=bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.triangulate(bm,faces=bm.faces[:]); bm.faces.ensure_lookup_table(); fc=np.array([list(f.calc_center_median()) for f in bm.faces]); fc=np.stack([fc[:,0],fc[:,2],-fc[:,1]],-1); fn=grad(fc)
    x,y,zz=fc.T; sg=np.where(x>0,1,-1); part=np.zeros(len(fc),int); side=np.zeros(len(fc),int)
    q=fc.copy(); q[:,0]=abs(x); up=EART-EARB; H=np.linalg.norm(up); up=up/H; e=(q-EARB)@up/H; near=np.linalg.norm(q-EARB-np.clip(e,0,1)[:,None]*H*up,axis=1)
    ear=(e>.10)&(near<.032)&(y>.335); out=np.array([.5,.1,.86]); m=fn.copy(); m[:,0]*=sg
    head_=(np.linalg.norm(fc-[0,.306,.226],axis=1)<.066)&~ear; tail_=(zz<-.187)&(y>.1); fl=(y<.128)&(zz>.0)&~tail_; hl=(y<.128)&(zz<=0)&~tail_
    part[head_]=1; part[tail_]=2; part[fl&(x>0)]=3; part[fl&(x<=0)]=4; part[hl&(x>0)]=5; part[hl&(x<=0)]=6; part[ear]=np.where(x>0,7,8)[ear]+2*((m@out)>0)[ear]
    side=np.where(part<=2,(x>0)*1,0); ax=np.where(zz>0,np.interp(y,[.01,.045,.128],[.108,.091,.075]),np.interp(y,[.01,.07,.12],[-.146,-.172,-.115])); lg=(part>=3)&(part<=6); side[lg]=(zz>ax)[lg]
    hide=np.where(part<=2,fn[:,1]<-.25,(m[:,0]<0)); hide[part==1]=(fn[:,1]<-.25)[part==1]&(zz<.262)[part==1]
    lab=part*2+side*np.where(hide,1,1)
    def comps(key):
        seen=np.full(len(fc),-1); out=[]
        for st in range(len(fc)):
            if seen[st]>=0: continue
            c=[st]; seen[st]=len(out)
            for i in c:
                for e2 in bm.faces[i].edges:
                    for g in e2.link_faces:
                        if seen[g.index]<0 and key[g.index]==key[i]: seen[g.index]=len(out); c.append(g.index)
            out.append(c)
        return out
    for _ in range(3):
        for arr in (part,side):
            for c in comps(arr):
                if len(c)<25:
                    nb=[g.index for i in c for e2 in bm.faces[i].edges for g in e2.link_faces if arr[g.index]!=arr[c[0]]]
                    if nb: arr[c]=np.bincount(arr[nb]).argmax()
    for ed in bm.edges:
        if len(ed.link_faces)<2: continue
        i,j=[f.index for f in ed.link_faces]; ed.seam=bool(part[i]!=part[j] or (side[i]!=side[j] and hide[i] and hide[j]))
    isl=np.full(len(fc),-1); small=set(); ni=0
    for st in range(len(fc)):
        if isl[st]>=0: continue
        c=[st]; isl[st]=ni
        for i in c:
            for e2 in bm.faces[i].edges:
                if e2.seam: continue
                for g in e2.link_faces:
                    if isl[g.index]<0: isl[g.index]=ni; c.append(g.index)
        if len(c)<12: small|=set(c)
        ni+=1
    print(name,'islands',ni,'stray faces',len(small))
    bm.to_mesh(ob.data); bm.free(); ob.data.uv_layers.new(name='UV')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='ANGLE_BASED',margin=.006); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode='OBJECT')
    lay=ob.data.uv_layers['UV'].data
    for f in ob.data.polygons:
        k={1:1.9}.get(int(part[f.index]),1.25 if part[f.index]>=7 else 1.0)
        for l in f.loop_indices: lay[l].uv=lay[l].uv*(0.0 if f.index in small else k)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=True,margin=.008)
    bpy.ops.object.mode_set(mode='OBJECT')
    uvl=ob.data.uv_layers['UV'].data; tris=[]; uv=[]
    for f in ob.data.polygons:
        for k in range(1,len(f.loop_indices)-1):
            for l in (f.loop_indices[0],f.loop_indices[k],f.loop_indices[k+1]): tris.append(ob.data.loops[l].vertex_index); uv.append(tuple(uvl[l].uv))
    np.savez('work/low_%s.npz'%name,p=p,W=W,tri=np.array(tris).reshape(-1,3),uv=np.array(uv).reshape(-1,3,2))
    print(name,len(p),len(tris)//3,time.time()-t0,flush=True)
