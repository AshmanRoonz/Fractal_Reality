import numpy as np
from scipy.ndimage import laplace, gaussian_filter, label
import matplotlib.pyplot as plt
N=180; steps=1200
rng=np.random.default_rng(42)
y,x=np.indices((N,N)); centers=np.array([[90,90],[45,90],[135,90],[90,45],[90,135],[45,45],[135,135],[45,135],[135,45]])
# Periodic domain, localized sinks and sources at fixed centers.
S=np.array([np.exp(-((x-a)**2+(y-b)**2)/5) for a,b in centers]); sink=S.sum(0)
def run(coupling):
 u=np.ones((N,N)); v=np.zeros_like(S); prev=np.zeros((N,N)); wave=prev.copy(); snapshots=[]
 for t in range(steps):
  uptake=.12*S*u
  u+=.18*laplace(u,mode='wrap')+.008*(1-u)-uptake.sum(0)
  total=v.sum(0)
  v+=.19*laplace(v,mode='wrap',axes=(1,2)) if False else 0
  v+=.19*(np.roll(v,1,1)+np.roll(v,-1,1)+np.roll(v,1,2)+np.roll(v,-1,2)-4*v)+uptake-.002*v-coupling*v*(total-v)
  if t in [49,299,1199]: snapshots.append(v.sum(0).copy())
  # field wave driven by central uptake, damped by local overlap (not a hard wall)
  overlap=total-v.max(0); damping=.035+2*overlap
  nxt=(2-damping)*wave-(1-damping)*prev+.20*laplace(wave,mode='wrap')+.025*sink*np.sin(t*.22)
  prev,wave=wave,nxt
 return v,wave,snapshots
fig,ax=plt.subplots(2,3,figsize=(12,8)); results=[]
for row,k in enumerate([0.,.12]):
 v,w,s=run(k); total=v.sum(0); overlap=total-v.max(0); dominance=v.max(0)/(total+1e-12); mask=dominance>.8
 labs,n=label(mask); central=labs[90,90]; region=labs==central if central else np.zeros_like(mask); closed=bool(central and not (region[0].any() or region[-1].any() or region[:,0].any() or region[:,-1].any()))
 results.append((k,float(dominance[total>1e-4].mean()),int(region.sum()),closed,float(overlap.mean())))
 for a,z,title in zip(ax[row],[total,dominance,w],['Emergent amplitude','Dominance (diagnostic)','Driven wave']):
  im=a.imshow(z,cmap='viridis' if title!='Driven wave' else 'RdBu_r');a.set_title(f'{title}, competition={k}');a.axis('off');fig.colorbar(im,ax=a,shrink=.7)
fig.tight_layout();fig.savefig('/mnt/data/circumpunct_test.png',dpi=150);print(results)
