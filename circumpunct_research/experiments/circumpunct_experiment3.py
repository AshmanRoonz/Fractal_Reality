import numpy as np
from scipy.ndimage import label, binary_fill_holes, convolve
import matplotlib.pyplot as plt
# Gray-Scott local autocatalysis, fixed point sources, periodic domain.
def run(seed=42, nonlinear=True,n=128):
 rng=np.random.default_rng(seed); y,x=np.indices((n,n)); u=np.ones((n,n)); v=np.zeros_like(u); source=np.zeros_like(u)
 for a,b in [(n//2,n//2),(n//4,n//4),(3*n//4,n//3)]: source[a,b]=.12
 v+=rng.random(v.shape)*.001
 def lap(a):return sum(np.roll(a,k,axis=j) for j in (0,1) for k in (-1,1))-4*a
 snaps=[]
 for t in range(4000):
  reaction=u*v*v if nonlinear else 0
  injection=source*u
  u+=.16*lap(u)-reaction+.035*(1-u)-injection
  v+=.08*lap(v)+reaction-(.035+.060)*v+injection
  if t in (99,499,1499,3999):snaps.append(v.copy())
 return snaps

def metrics(v):
 m=v>.12; holes=binary_fill_holes(m)&~m; labs,k=label(holes); sizes=np.bincount(labs.ravel())[1:]; return int(m.sum()),int((sizes>=4).sum()),int(sizes[sizes>=4].sum())
if __name__=='__main__':
 fig,ax=plt.subplots(2,4,figsize=(12,6))
 for i,nonlinear in enumerate((False,True)):
  for j,(t,v) in enumerate(zip((100,500,1500,4000),run(nonlinear=nonlinear))):
   ax[i,j].imshow(v,vmin=0,vmax=.4,cmap='viridis');ax[i,j].set_title(f'{"Autocatalysis" if nonlinear else "Control"}, {t}');ax[i,j].axis('off'); print(nonlinear,t,metrics(v),v.max())
 fig.tight_layout();fig.savefig('/mnt/data/circumpunct_experiment3.png',dpi=150)
 for seed in (7,19,83): print(seed,metrics(run(seed)[-1]))
