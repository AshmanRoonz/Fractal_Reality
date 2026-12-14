import numpy as np
import matplotlib.pyplot as plt
from scipy.ndimage import label
# Square lattice of active sites; bonds regulate diffusive exchange.
# Local field contrast reinforces bonds; no ring is prescribed.
N=48; T=1800
Y,X=np.indices((N,N)); r=np.hypot(X-N/2,Y-N/2)
source=np.exp(-r*r/65)
def run(seed,mode):
 rng=np.random.default_rng(seed); u=rng.random((N,N))*.05; w=rng.random((2,N,N))*.05
 hist=[]; snaps=[]
 for t in range(T):
  drive=0 if 1000<=t<1400 else 1
  if t==700: w[:,20:28,23:26]=0; u[20:28,23:26]=0
  delta=np.array([np.roll(u,-1,axis=a)-u for a in (0,1)])
  flux=(1-.97*w if mode!='open' else 1)*delta
  u+=.18*sum(flux[a]-np.roll(flux[a],1,axis=a) for a in (0,1))+.035*drive*source-.018*u
  target=np.clip(abs(delta)*12,0,1)
  if mode=='shuffled': target=np.roll(target,13,axis=1)
  w=np.clip(w+.025*(target-w),0,1)
  hist.append([u.sum(),w.mean(),(w>.5).sum()])
  if t in (699,999,1399,1799): snaps.append((u.copy(),w.copy()))
 return np.array(hist),snaps
modes=['open','feedback','shuffled']; results={m:[run(s,m) for s in range(5)] for m in modes}
for m in modes:
 h=np.mean([v[0] for v in results[m]],axis=0)
 print(m, h[[699,999,1399,1799]], 'sleep retention',h[1399,0]/h[699,0])
fig,ax=plt.subplots(3,4,figsize=(12,9))
for i,m in enumerate(modes):
 for j,(u,w) in enumerate(results[m][0][1]):
  ax[i,j].imshow(u,cmap='viridis',vmin=0,vmax=1.5); ax[i,j].contour(w.max(0),levels=[.5],colors='white',linewidths=.7) if w.max()>.5 else None
  ax[i,j].set_title(m+' / '+['baseline','recovery','sleep','wake'][j]); ax[i,j].axis('off')
fig.tight_layout(); fig.savefig('/mnt/data/circumpunct_experiment13.png',dpi=150)
np.savez('/mnt/data/circumpunct_experiment13.npz',**{m:np.array([v[0] for v in results[m]]) for m in modes})
