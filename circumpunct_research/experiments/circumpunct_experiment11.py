import numpy as np
from scipy.spatial.distance import cdist
from scipy.ndimage import label,binary_fill_holes,gaussian_filter
import matplotlib.pyplot as plt
N=100; T=700

def run(seed,coupled):
 r=np.random.default_rng(seed); p=r.uniform(-1,1,(N,2)); a=r.uniform(.2,.8,N); hist=[]
 for t in range(T):
  d=p[:,None]-p[None,:]; q=np.linalg.norm(d,axis=2); w=np.exp(-(q/.23)**2); np.fill_diagonal(w,0)
  drive=0 if 400<=t<500 else 1
  incoming=w@a/(w.sum(1)+1e-9)
  a+=.08*(np.tanh(drive*.7+( .8*incoming if coupled else 0))-a)
  rep=(d*np.exp(-(q/.095)**2)[:,:,None]).sum(1)*.035
  attr=-(d*w[:,:,None]*a[None,:,None]).sum(1)*(.003 if coupled else 0)
  p+=rep+attr-.002*drive*p+r.normal(0,.002,p.shape); p=np.clip(p,-1.2,1.2)
  if t==300:p[:20]=r.uniform(-1,1,(20,2))
  if t in [0,299,399,499,699]:
   x=np.linspace(-1.3,1.3,100); X,Y=np.meshgrid(x,x); f=np.exp(-((X[:,:,None]-p[:,0])**2+(Y[:,:,None]-p[:,1])**2)/.075**2)@a
   mask=f>.25; lab,k=label(mask); sizes=np.bincount(lab.ravel())[1:]; holes,h=label(binary_fill_holes(mask)&~mask); hs=np.bincount(holes.ravel())[1:]; hist.append((p.copy(),f, max(sizes,default=0)/max(1,mask.sum()),sum(hs>=12)))
 return hist
if __name__=='__main__':
 results=[[run(s,c) for s in range(5)] for c in [False,True]]
 for c,rs in enumerate(results): print(c,np.mean([[(z[2],z[3]) for z in h] for h in rs],axis=0))
 fig,axs=plt.subplots(2,5,figsize=(14,6));
 for i in range(2):
  for j,(p,f,frac,holes) in enumerate(results[i][0]):
   ax=axs[i,j]; ax.imshow(f,extent=(-1.3,1.3,-1.3,1.3),origin='lower',vmin=0,vmax=2); ax.scatter(*p.T,s=4,c='white'); ax.set_title(['Initial','Baseline','Recovery','Sleep','Wake'][j]+f'\nIntegration {frac:.0%}, holes {holes}'); ax.set_xticks([]); ax.set_yticks([])
 axs[0,0].set_ylabel('Independent'); axs[1,0].set_ylabel('Coupled'); fig.tight_layout(); fig.savefig('/mnt/data/circumpunct_experiment11.png',dpi=150)
