import numpy as np
from scipy.ndimage import gaussian_filter,label,binary_fill_holes
import matplotlib.pyplot as plt
N=96; T=700; yy,xx=np.mgrid[:N,:N]; root=np.array([48.,48.])
def run(seed,coupled):
 rng=np.random.default_rng(seed); p=rng.uniform(12,84,(24,2)); initial=p.copy(); snapshots=[]; metrics=[]
 for t in range(T):
  rho=np.zeros((N,N)); np.add.at(rho,(p[:,1].astype(int)%N,p[:,0].astype(int)%N),1)
  field=gaussian_filter(rho,5,mode='wrap'); parent=np.exp(-((xx-48)**2+(yy-48)**2)/(2*19**2)); F=field*100+parent*0.65
  gy,gx=np.gradient(F); ix=p[:,0].astype(int)%N; iy=p[:,1].astype(int)%N
  delta=p[:,None,:]-p[None,:,:]; delta=(delta+N/2)%N-N/2; d2=(delta**2).sum(2); rep=(delta*np.exp(-d2[:,:,None]/(2*3**2))).sum(1)*.10
  drive=0 if 400<=t<500 else 1
  force=np.column_stack((gx[iy,ix],gy[iy,ix])) if coupled else np.zeros_like(p)
  # same parent attraction in both arms; only collective field gradient differs
  py,px=np.gradient(parent*.65); base=np.column_stack((px[iy,ix],py[iy,ix])); force=force if coupled else base
  p=(p+drive*2.5*force+rep+rng.normal(0,.12,p.shape))%N
  if t==300: p[:8]=rng.uniform(0,N,(8,2))
  if t in [0,299,301,399,499,699]:
   mask=field>0.003; labs,n=label(mask); counts=np.bincount(labs.ravel()); counts[0]=0; largest=counts.max()/max(1,mask.sum()); rootlabel=labs[48,48]; members=np.sum(labs[p[:,1].astype(int),p[:,0].astype(int)]==rootlabel) if rootlabel else 0
   metrics.append((largest,members)); snapshots.append((field.copy(),p.copy()))
 return metrics,snapshots
if __name__=='__main__':
 results={}
 for c in [False,True]:
  for seed in range(5):
   m,s=run(seed,c); results[c,seed]=m
   if seed==0:
    if not c: fig,axs=plt.subplots(2,6,figsize=(15,5))
    for j,(f,p) in enumerate(s):
     ax=axs[int(c),j]; ax.imshow(f,origin='lower',vmin=0,vmax=.025); ax.contour(f,levels=[.003],colors='white',linewidths=.6); ax.scatter(p[:,0],p[:,1],s=8,c='orange'); ax.scatter(48,48,marker='+',c='white'); ax.set_xticks([]);ax.set_yticks([]);ax.set_title(['Initial','Baseline','Damage','Recovery','Drive off','Restart'][j]);
    axs[int(c),0].set_ylabel('Collective coupling' if c else 'Control')
  print(c,np.array([results[c,i] for i in range(5)]).mean(0)); print('final members',[results[c,i][-1][1] for i in range(5)])
 fig.tight_layout();fig.savefig('/mnt/data/circumpunct_experiment8.png',dpi=150)
