import numpy as np
from scipy.ndimage import label
import matplotlib.pyplot as plt

def run(n=96, feedback=1, seed=42):
 rng=np.random.default_rng(seed); y,x=np.indices((n,n)); p=np.array([[.49,.51],[.22,.25],[.73,.18],[.81,.57],[.65,.83],[.24,.78],[.12,.48]])*n
 p+=rng.normal(0,n*.025,p.shape); S=np.array([np.exp(-(((x-a+n/2)%n-n/2)**2+((y-b+n/2)%n-n/2)**2)/(n/48)**2) for a,b in p]); u=np.ones((n,n)); v=np.zeros_like(S); w=u*0; old=w.copy(); snaps={}; hist=[]
 def lap(a): return sum(np.roll(a,k,axis=j) for j in [-1,-2] for k in [-1,1])-4*a
 for t in range(1800):
  if t==900: v[:,(x-n*.49)**2+(y-n*.51)**2<(n*.15)**2]*=.05
  drive=0 if 1200<=t<1450 else 1
  uptake=.12*S*u*drive; u+=.18*lap(u)+.008*(1-u)-uptake.sum(0)
  total=v.sum(0); overlap=total-v.max(0); damp=np.clip(.04+1.5*overlap,.04,.7)
  nxt=(2-damp)*w-(1-damp)*old+.19*lap(w)+.035*S.sum(0)*np.sin(t*.22)*drive; old,w=w,nxt
  # wave-dependent local loss: bounded feedback, no prescribed membrane
  loss=.003*(1+feedback*2*np.tanh((w/.06)**2)); v+=.19*lap(v)+uptake-loss*v-.15*v*(total-v)
  if t in [899,900,1199,1449,1799]: snaps[t]=(v.copy(),w.copy())
  if t%10==0: hist.append((t,v.sum(),np.sqrt(np.mean(w*w))))
 base=snaps[899][0]; mask=base.argmax(0)==0; active=base.max(0)>.002; mask &= active
 def metrics(a):
  m=(a.argmax(0)==0)&(a.max(0)>.002); return float((m&mask).sum()/max(1,(m|mask).sum())),float(a.sum()/base.sum())
 return snaps,np.array(hist),[metrics(snaps[t][0]) for t in snaps],p
if __name__=='__main__':
 fig,ax=plt.subplots(2,5,figsize=(15,6)); times=[899,900,1199,1449,1799]
 for row,f in enumerate([0,1]):
  s,h,m,p=run(feedback=f); print('feedback',f,'IoU,mass',m,'wave RMS', [round(float(np.sqrt(np.mean(s[t][1]**2))),5) for t in times]);
  for a,t in zip(ax[row],times):
   v,w=s[t]; a.imshow(np.ma.masked_where(v.max(0)<.002,v.argmax(0)),vmin=0,vmax=6,cmap='tab10'); a.contour(w,levels=[-.02,.02],colors='white',linewidths=.35,alpha=.65); a.set_title(f'{["Baseline","Damage","Recovery","Drive off","Restart"][times.index(t)]}\nfeedback={f}'); a.axis('off')
 fig.tight_layout(); fig.savefig('/mnt/data/circumpunct_experiment2.png',dpi=150)
 for n in [64,128]:
  s,h,m,p=run(n=n); print('grid',n,m)
