"""light grid and floor plan -> cat-room.bin, sun and surface heights -> cat-room.png"""
import numpy as np, shutil
from scipy.ndimage import distance_transform_edt
z=np.load('work/probes.npz'); L=np.nan_to_num(z['A']+z['B']); up=L.max((3,4)); bad=z['inside']|(up<.045)
i=distance_transform_edt(bad,sampling=(.6,1,1),return_distances=False,return_indices=True); L=L[i[0],i[1],i[2]]
L=np.clip(L,0,1.8); v=np.round(np.sqrt(L/1.8)*255).astype(np.uint8)
occ=np.load('work/nav.npz')['occ']; bits=np.packbits(occ.reshape(-1).astype(np.uint8),bitorder='little')
open('../../model/cat-room.bin','wb').write(v.tobytes()+bits.tobytes()); shutil.copy('work/heights.png','../../model/cat-room.png'); print(v.size,len(bits),bad.mean(),L.mean((0,1,2,4)))
