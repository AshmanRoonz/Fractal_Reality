import numpy as np
from scipy.ndimage import binary_fill_holes,label
import matplotlib.pyplot as plt

def run(comp=1,feedback=1,seed=42,n=96):
 rng=np.random.default_rng(seed); y,x=np.indices((n,n)); p=np.array([[25,25],[67,30],[47,70]])+rng.integers(-4,5,(3,2)); S=np.zeros((3,n,n)); S[np.arange(3),p[:,0],p[:,1]]=.12
 u=np.ones((n,n)); v=rng.random(S.shape)*.001; w=np.zeros_like(v); old=w.copy(); snaps=[]
 def lap(a):return sum(np.roll(a,k,axis=j) for j in (-1,-2) for k in (-1,1))-4*a
 for t in range(2600):
  if t==1200:v[:,(y-p[0,0])**2+(x-p[0,1])**2<12**2]*=.05
  drive=not(1800<=t<2100); total=v.sum(0); inj=S*u*drive
  damp=.04+.4*(total-v)+.25*v
  nxt=(2-damp)*w-(1-damp)*old+.18*lap(w)+.04*S*np.sin(t*.22)*drive; old,w=w,nxt
  reaction=u*v*v; loss=.095+.035*feedback*np.tanh((w/.015)**2)
  u+=.16*lap(u)-reaction.sum(0)+.035*(1-u)-inj.sum(0)
  v+=.08*lap(v)+reaction-loss*v+inj-.35*comp*v*(total-v)
  if t in (1199,1200,1799,2099,2599):snaps.append((v.copy(),w.copy()))
 return snaps,p

def metrics(s):
 base=s[0][0]>.12; out=[]
 for v,w in s:
  m=v>.12; iou=(m&base).sum()/max(1,(m|base).sum()); holes=sum(sum(np.bincount(label(binary_fill_holes(a)&~a)[0].ravel())[1:]>=4) for a in m); out.append((round(float(iou),3),int(holes),round(float(v.sum()/s[0][0].sum()),3),round(float(np.sqrt(np.mean(w*w))),6)))
 return out
if __name__=='__main__':
 fig,ax=plt.subplots(3,5,figsize=(13,8));
 for row,(c,f) in enumerate([(0,0),(1,0),(1,1)]):
  s,p=run(c,f); print(c,f,metrics(s),flush=True)
  for j,(v,w) in enumerate(s):
   a=ax[row,j]; rgb=np.moveaxis(np.clip(v/.35,0,1),0,-1); a.imshow(rgb); a.scatter(p[:,1],p[:,0],s=5,c='white'); a.set_title(['Baseline','Damage','Recovery','Drive off','Restart'][j]); a.set_xticks([]);a.set_yticks([])
  ax[row,0].set_ylabel(['Nonlinear only','Competition','Competition + feedback'][row])
 fig.tight_layout();fig.savefig('/mnt/data/circumpunct_experiment4.png',dpi=150)
