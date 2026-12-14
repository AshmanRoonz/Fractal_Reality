import numpy as np
from scipy.ndimage import label,binary_fill_holes
import matplotlib.pyplot as plt

def run(mode,seed=42,n=96):
 rng=np.random.default_rng(seed); y,x=np.indices((n,n)); p=np.array([[25,25],[67,30],[47,70]])+rng.integers(-4,5,(3,2)); S=np.zeros((3,n,n)); S[np.arange(3),p[:,0],p[:,1]]=.12
 dy=(y-p[:,0,None,None]+n/2)%n-n/2; dx=(x-p[:,1,None,None]+n/2)%n-n/2; r=np.hypot(dx,dy)
 # Child centers are supplied, not discovered. Each parent has six children.
 a=np.arange(6)*np.pi/3; cy=p[:,0,None]+9*np.sin(a); cx=p[:,1,None]+9*np.cos(a)
 yy=(y-cy[:,:,None,None]+n/2)%n-n/2; xx=(x-cx[:,:,None,None]+n/2)%n-n/2; rr=np.hypot(xx,yy); weights=np.exp(-rr**2/32); weights/=weights.sum(1,keepdims=True)+1e-30
 speed=.02; vy=-speed*dy/(r+2); vx=-speed*dx/(r+2)
 if mode=='none':vy*=0;vx*=0
 if mode=='fractal':
  vy=.15*vy-speed*.85*(weights*yy/(rr+2)).sum(1); vx=.15*vx-speed*.85*(weights*xx/(rr+2)).sum(1)
 u=np.ones((n,n)); v=rng.random(S.shape)*.001; w=np.zeros_like(v); old=w.copy(); snaps=[]
 def lap(a):return sum(np.roll(a,k,axis=j) for j in (-1,-2) for k in (-1,1))-4*a
 def transport(a):
  out=np.zeros_like(a)
  for axis,vel in [(-2,vy),(-1,vx)]:
   face=(vel+np.roll(vel,-1,axis))/2; flux=np.maximum(face,0)*a+np.minimum(face,0)*np.roll(a,-1,axis); out+=np.roll(flux,1,axis)-flux
  return out
 for t in range(2600):
  if t==1200:v[:,r[0]<12]*=.05
  drive=not(1800<=t<2100); total=v.sum(0); inj=S*u*drive
  damp=.04+.4*(total-v)+.25*v
  nxt=(2-damp)*w-(1-damp)*old+.18*lap(w)+.04*S*np.sin(t*.22)*drive; old,w=w,nxt
  reaction=u*v*v; loss=.095+.035*np.tanh((w/.015)**2)
  u+=.16*lap(u)-reaction.sum(0)+.035*(1-u)-inj.sum(0)
  v+=.08*lap(v)+reaction-loss*v+inj-.35*v*(total-v)+transport(v)
  if t in (1199,1200,1799,2099,2599):snaps.append(v.copy())
 return snaps,p,cy,cx

def metrics(s):
 base=s[0]>.12; out=[]
 for v in s:
  m=v>.12; iou=(m&base).sum()/max(1,(m|base).sum()); holes=sum(sum(np.bincount(label(binary_fill_holes(a)&~a)[0].ravel())[1:]>=4) for a in m); out.append((round(float(iou),3),int(holes),int(m.sum())))
 return out
if __name__=='__main__':
 fig,ax=plt.subplots(3,5,figsize=(12,7))
 for i,mode in enumerate(['none','central','fractal']):
  s,p,cy,cx=run(mode); print(mode,metrics(s),flush=True)
  for j,v in enumerate(s):
   a=ax[i,j];a.imshow(np.moveaxis(np.clip(v/.35,0,1),0,-1));a.scatter(p[:,1],p[:,0],s=8,c='white');
   if mode=='fractal':a.scatter(cx,cy,s=5,c='white',marker='+')
   a.set_title(['Baseline','Damage','Recovery','Drive off','Restart'][j]);a.set_xticks([]);a.set_yticks([])
  ax[i,0].set_ylabel(mode)
 fig.tight_layout();fig.savefig('/mnt/data/circumpunct_experiment6.png',dpi=150)
