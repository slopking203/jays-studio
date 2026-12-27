import numpy as np, time, sys
from skimage.measure import marching_cubes
from shape import *
t=time.time()
s=.0017
lo=np.array([-.092,-.004,-.515]); hi=np.array([.092,.40,.295])
n=((hi-lo)/s).astype(int)+1; n[0]|=1
ax=[lo[i]+np.arange(n[i])*s for i in range(3)]; ax[0]=(np.arange(n[0])-(n[0]//2))*s
half=ax[0][n[0]//2:]
def layer(x): Y,Z=np.meshgrid(ax[1],ax[2],indexing='ij'); return body(np.stack([np.full_like(Y,x),Y,Z],-1)).astype(np.float32)
from multiprocessing import Pool
with Pool() as q: V=np.array(q.map(layer,half))
F=np.concatenate([V[:0:-1],V],0)
v,f,_,_=marching_cubes(F,0,spacing=(s,s,s)); v+=np.array([ax[0][0],lo[1],lo[2]])
print(len(v),len(f),time.time()-t)
np.savez('work/dense.npz',v=v.astype(np.float32),f=f.astype(np.int32))
