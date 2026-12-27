"""low-poly mesh + eyes + whiskers -> plain arrays for the packer"""
import numpy as np, json, sys
from shape import *
from rig import BONES
from settle import settle, along, TRUNK
SPAN=.08                                                       # the furthest a settled point may move, metres (also in look.js)
SETTLED=['sit','loaf','curl','side','groom']
I={n:i for i,(n,_,_) in enumerate(BONES)}
def ao(p,n):
    a=np.zeros(len(p)); rng=np.random.default_rng(1); D=rng.normal(size=(40,3)); D/=np.linalg.norm(D,axis=1)[:,None]; wt=np.zeros(len(p))
    for d in D:
        dd=np.where((n@d)[:,None]<0,-d,d); c=np.abs(n@d); o=np.ones(len(p))
        for s in (.012,.03,.06): o=np.minimum(o,np.clip(.35+body(p+n*.002+dd*s)/s*1.2,0,1))
        a+=o*c; wt+=c
    return a/wt
def earness(p,n):
    q=p.copy(); q[:,0]=abs(q[:,0]); up=EART-EARB; H=np.linalg.norm(up); up=up/H; out=np.array([.5,.1,.86]); out-=up*(out@up); out/=np.linalg.norm(out)
    h=(q-EARB)@up/H; w=(q-EARB)@np.cross(up,out); m=n.copy(); m[:,0]*=np.sign(p[:,0]); f=m@out
    W=.0215*(1-np.clip(h,0,1))**.72
    return np.clip((f-.25)/.4,0,1)*np.clip(h/.12,0,1)*np.clip((1-h)/.2,0,1)*np.clip((1.05-np.abs(w)/np.maximum(W,1e-4))/.35,0,1)*(np.abs(p[:,0])>.012)
for name in ('full','lite'):
    z=np.load('work/low_%s.npz'%name); p,W,tri,uv=z['p'],z['W'],z['tri'],z['uv']
    W=W+1e-6*0; W/=np.maximum(W.sum(1),1e-6)[:,None]
    # ears move as one with a soft root; head carries the rest
    for s,k in (("L",1),("R",-1)):
        q=p.copy(); q[:,0]*=k; up=EART-EARB; H=np.linalg.norm(up); h=(q-EARB)@up/H/H; e=np.clip((h-.02)/.22,0,1)*(q[:,0]>.010)*(np.linalg.norm(q-EARB-np.clip(h,0,1)[:,None]*up,axis=1)<.03)*(p[:,1]>.33)
        W[:,I["ear"+s]]=0; W*=(1-e)[:,None]; W[:,I["ear"+s]]=e
    hd=(p[:,2]>.215)&(p[:,1]>.262); er=W[:,I["earL"]]+W[:,I["earR"]]; W[hd]=0; W[hd,I["head"]]=(1-er[hd]);
    for s in "LR":
        k=1 if s=="L" else -1; q=p.copy(); q[:,0]*=k; up=EART-EARB; H=np.linalg.norm(up); h=(q-EARB)@up/H/H; e=np.clip((h-.02)/.22,0,1)*(q[:,0]>.010)*(p[:,1]>.33); W[hd,I["ear"+s]]=e[hd]
    W/=np.maximum(W.sum(1),1e-6)[:,None]
    # skin of the trunk that merely lies next to a leg goes with the trunk
    leg=[I[b+L] for L in 'LR' for b in ('uarm','farm','thigh','shin')]; b=np.clip(1.5-np.abs(torso(p))/.007,0,1)*np.clip((p[:,2]+.17)/.03,0,1)*np.clip((.14-p[:,2])/.03,0,1)*np.clip((p[:,1]-.118)/.01,0,1)*np.clip((.066-abs(p[:,0]))/.012,0,1)*.75
    w_=W[:,leg]*b[:,None]; W[:,leg]-=w_; W[:,:TRUNK]+=along(p[:,2])*w_.sum(1)[:,None]
    n=grad(p,8e-4); SET=[settle(q,p,n,W,tri) for q in SETTLED]; A=ao(p,n); E=earness(p,n)
    nose=np.clip((.0068-np.linalg.norm((p-[0,.3003,.2785])*[1,1.15,1],axis=1))/.002,0,1)*(p[:,2]>.272)
    key={}; idx=[]; vs=[]
    for t in range(len(tri)):
        for c in range(3):
            k=(int(tri[t,c]),round(float(uv[t,c,0])*4096),round(float(uv[t,c,1])*4096))
            if k not in key: key[k]=len(vs); vs.append(k)
            idx.append(key[k])
    vi=np.array([k[0] for k in vs]); P=p[vi]; N=n[vi]; UV=np.array([[k[1]/4096,k[2]/4096] for k in vs]); w=W[vi]
    order=np.argsort(-w,1)[:,:4]; ww=np.take_along_axis(w,order,1); ww/=ww.sum(1)[:,None]
    M=np.stack([A[vi],np.maximum(nose,0)[vi],E[vi],np.clip((.0190-np.linalg.norm(p[vi]*np.sign(np.stack([p[vi][:,0],1+0*vi,1+0*vi],1))-EYE,axis=1))/.005,0,1)*.15],1)              # shade, nose, inner ear, kind
    P,N,UV,order,ww,M=[list(a) for a in (P,N,UV,order,ww,M)]
    def add(pp,nn,uu,kind,bone=I["head"],flag=0): P.append(pp);N.append(nn);UV.append(uu);order.append([bone,0,0,0]);ww.append([1,0,0,0]);M.append([1,flag,0,kind]);return len(P)-1
    seg,rg=((18,9) if name=='full' else (10,5))
    for k in (1,-1):                                           # eyes: uv = place on the eye, centre .5
        gaze=np.array([.27,.04,.96]); gaze/=np.linalg.norm(gaze); rt=np.cross([0,1,0],gaze); rt/=np.linalg.norm(rt); u2=np.cross(gaze,rt); c=EYE.copy()
        base=[]
        for i in range(rg+1):
            th=1.45*i/rg
            for j in range(seg):
                ph=2*np.pi*j/seg; dx,dy=np.sin(th)*np.cos(ph),np.sin(th)*np.sin(ph); d=gaze*np.cos(th)+rt*dx+u2*dy; q=c+d*EYER
                S=np.array([k,1,1]); base.append(add(q*S,d*S,[.5+.5*dx*k,.5+.5*dy],1/3,I['head'],k>0))
        for i in range(rg):
            for j in range(seg):
                a,b,c1,d1=base[i*seg+j],base[i*seg+(j+1)%seg],base[(i+1)*seg+j],base[(i+1)*seg+(j+1)%seg]
                for t in ((a,c1,b),(b,c1,d1)): idx+= t if k==1 else (t[0],t[2],t[1])
    if name=='full':
        rng=np.random.default_rng(3)
        for k in (1,-1):
            for r in range(7):
                a=.35-.13*r+rng.normal()*.03; o=np.array([.0135+.002*(r%3),.2925-.0012*r,.2705-.0012*(r%3)]); L=.050+.012*rng.random()
                d=np.array([.93,a*.55,-.12+.1*rng.normal()]); d/=np.linalg.norm(d); prev=None
                for s in range(5):
                    t=s/4; c=o+d*L*t+np.array([0,-.016*t*t,-.012*t*t]); wd=.00042*(1-.85*t); S=np.array([k,1,1])
                    v=[add((c+[0,wd,0])*S,np.array([.2*k,.6,.75]),[t,0],2/3),add((c-[0,wd,0])*S,np.array([.2*k,.6,.75]),[t,1],2/3)]
                    if prev: idx+=[prev[0],prev[1],v[0],v[0],prev[1],v[1],prev[0],v[0],prev[1],v[0],v[1],prev[1]]
                    prev=v
    P,N,UV,order,ww,M=[np.array(a,float) for a in (P,N,UV,order,ww,M)]
    for si,(D,DN) in enumerate(SET):
        o=np.zeros((len(P),8),np.int8); o[:len(vi),:3]=np.round(np.clip(D[vi]/SPAN,-1,1)*127); o[:len(vi),4:7]=np.round(np.clip(DN[vi]/2,-1,1)*127); o.tofile('work/%s.s%d'%(name,si))
    nv=len(P); buf=np.zeros(nv,np.dtype([('p','<i2',3),('m3','<i2'),('n','i1',4),('uv','<u2',2),('b','u1',4),('w','u1',4),('m','u1',4)]))
    buf['p']=np.round(P/.55*32767); buf['n'][:,:3]=np.round(N/np.linalg.norm(N,axis=1)[:,None]*127); buf['uv']=np.round(np.clip(UV,0,1)*65535)
    wq=np.round(ww*255); wq[:,0]+=255-wq.sum(1); buf['b']=order; buf['w']=wq; buf['m']=np.round(np.clip(M,0,1)*255)
    buf.tofile('work/%s.v'%name); np.array(idx,'<u4').tofile('work/%s.i'%name); print(name,nv,len(idx)//3,buf.dtype.itemsize)
