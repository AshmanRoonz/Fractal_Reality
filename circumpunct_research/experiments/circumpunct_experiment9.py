import numpy as np
import matplotlib.pyplot as plt
from scipy.ndimage import zoom, label, binary_fill_holes
# Same local reaction-diffusion and wave rules at every node; spatial field exchange.
N=13; n=32; parent=np.array([-1]+[0]*3+[1]*3+[2]*3+[3]*3); levels=np.array([0]+[1]*3+[2]*9)
y,x=np.indices((n,n)); S=.13*np.exp(-((x-16)**2+(y-16)**2)/1.5)
# Three child footprints per parent, fixed for this test.
patches=[(slice(3,15),slice(10,22)),(slice(17,29),slice(2,14)),(slice(17,29),slice(18,30))]
def lap(z):return sum(np.roll(z,k,axis=j) for j in (-1,-2) for k in (-1,1))-4*z
def exchange(v):
 q=np.zeros_like(v)
 for i in range(1,N):
  p=parent[i]; a,b=patches[(i-1)%3]; small=zoom(v[i],12/32,order=1); big=v[p,a,b]; delta=small-big
  q[p,a,b]+=delta; q[i]-=zoom(delta,32/12,order=1)
 return q
def run(mode,seed):
 rng=np.random.default_rng(seed); u=np.ones((N,n,n)); v=rng.random(u.shape)*.001; phi=np.zeros_like(v); old=phi.copy(); hist=[]; snaps=[]
 for t in range(1600):
  if t==700:v[4:7]*=.05;phi[4:7]*=.05;old[4:7]*=.05
  drive=not(1050<=t<1300); inj=S*u*drive; damp=.08+.2*v
  nxt=(2-damp)*phi-(1-damp)*old+.18*lap(phi)+.04*S*np.sin(t*.22)*drive;old,phi=phi,nxt
  reaction=u*v*v; loss=.095+.02*np.tanh((phi/.015)**2)
  q=exchange(v) if mode else 0
  u+=.16*lap(u)-reaction+.035*(1-u)-inj
  v+=.08*lap(v)+reaction-loss*v+inj+.035*q
  if t==699:base=v.copy()
  if t in (699,700,1049,1299,1599):
   m=v>.12;b=base>.12; iou=(m&b).sum((1,2))/np.maximum(1,(m|b).sum((1,2))); err=np.linalg.norm((v-base).reshape(N,-1),axis=1)/np.maximum(1e-9,np.linalg.norm(base.reshape(N,-1),axis=1)); holes=[(binary_fill_holes(z)&~z).sum() for z in m];hist.append([t,*[iou[levels==l].mean() for l in range(3)],iou[4:7].mean(),err.mean(),sum(h>3 for h in holes),v.mean()]);snaps.append(v.copy())
 return np.array(hist),snaps
if __name__=='__main__':
 results=[]
 for seed in [42,7,19]:
  for mode in [0,1]:
   h,s=run(mode,seed);results.append((seed,mode,h));print(seed,mode,h.round(3),flush=True)
   if seed==42:
    if mode==0: fig,ax=plt.subplots(6,5,figsize=(11,12))
    for l,i in enumerate([0,1,4]):
     for j,z in enumerate(s):
      a=ax[mode*3+l,j];a.imshow(z[i],vmin=0,vmax=.5);a.axis('off');a.set_title(f'{["Independent","Coupled"][mode]} L{l}: {int(h[j,0])}',fontsize=9)
 fig.tight_layout();fig.savefig('/mnt/data/circumpunct_experiment9.png',dpi=130)
 np.savez('/mnt/data/circumpunct_experiment9_results.npz',results=np.array([r[2] for r in results]))
