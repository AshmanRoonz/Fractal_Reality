import numpy as np
import matplotlib.pyplot as plt
# Three-level tree, each node has its own 2D reaction-diffusion field and center.
# Cross-scale coupling uses only mean field activity, not direct center-to-center transfer.
def run(coupling,seed=42,damage='parts',n=40):
 rng=np.random.default_rng(seed); N=13; parent=np.array([-1]+[0]*3+[1]*3+[2]*3+[3]*3); level=np.array([0]+[1]*3+[2]*9)
 y,x=np.indices((n,n)); r=np.hypot(x-n//2,y-n//2); S=.13*np.exp(-r*r/1.5); a=np.arange(6)*np.pi/3
 dy=y[None]-n//2-7*np.sin(a)[:,None,None]; dx=x[None]-n//2-7*np.cos(a)[:,None,None]; rr=np.hypot(dx,dy); w=np.exp(-rr**2/20); w/=w.sum(0)+1e-30
 vy=-.02*(.15*(y-n//2)/(r+2)+.85*(w*dy/(rr+2)).sum(0)); vx=-.02*(.15*(x-n//2)/(r+2)+.85*(w*dx/(rr+2)).sum(0))
 def lap(z):return sum(np.roll(z,k,axis=j) for j in (-1,-2) for k in (-1,1))-4*z
 def transport(z):
  out=0
  for axis,vel in [(-2,vy),(-1,vx)]:
   f=(vel+np.roll(vel,-1,axis))/2; q=np.maximum(f,0)*z+np.minimum(f,0)*np.roll(z,-1,axis);out=out+np.roll(q,1,axis)-q
  return out
 u=np.ones((N,n,n)); v=rng.random(u.shape)*.001; phi=np.zeros_like(v); old=phi.copy(); hist=[]; snaps=[]
 target=np.where(level== (2 if damage=='parts' else 0))[0]; target=target[:3] if damage=='parts' else target
 for t in range(1800):
  if t==700:v[target]*=.05;phi[target]*=.05;old[target]*=.05
  drive=not(1150<=t<1400); activity=v.mean((1,2)); signal=np.zeros(N); count=np.zeros(N)
  for i in range(1,N):
   j=parent[i];signal[i]+=activity[j];count[i]+=1;signal[j]+=activity[i];count[j]+=1
  signal/=count; gain=1+coupling*np.tanh(signal/.035)
  inj=S*u*drive*gain[:,None,None]; damp=.06+.25*v
  nxt=(2-damp)*phi-(1-damp)*old+.18*lap(phi)+.04*S*np.sin(t*.22)*drive*gain[:,None,None];old,phi=phi,nxt
  reaction=u*v*v; loss=.095+.035*np.tanh((phi/.015)**2)
  u+=.16*lap(u)-reaction+.035*(1-u)-inj
  v+=.08*lap(v)+reaction-loss*v+inj+transport(v)
  if t==699:base=v.copy()
  if t>=699 and (t%10==0 or t in (699,700,1149,1399,1799)):
   m=v>.12;b=base>.12; iou=(m&b).sum((1,2))/np.maximum(1,(m|b).sum((1,2))); hist.append([t,*[iou[level==l].mean() for l in range(3)],* [activity[level==l].mean() for l in range(3)],iou[target].mean()])
  if t in (699,700,1149,1399,1799):snaps.append(v.copy())
 return np.array(hist),snaps
if __name__=='__main__':
 fig,ax=plt.subplots(2,2,figsize=(11,7)); results=[]
 for row,damage in enumerate(['parts','whole']):
  for c in [0,1.5]:
   h,s=run(c,damage=damage);results.append((damage,c,h)); print(damage,c,h[np.isin(h[:,0],[699,700,1149,1399,1799])].round(4),flush=True)
   ax[row,0].plot(h[:,0],h[:,7],label=f'coupling {c}'); ax[row,1].plot(h[:,0],h[:,4 if damage=='parts' else 6],label=f'coupling {c}')
  ax[row,0].set_title(f'Damage to {damage}: damaged-node overlap');ax[row,1].set_title('Other scale: mean emerging field')
  for a in ax[row]:a.axvspan(1150,1400,alpha=.12);a.axvline(700,ls=':');a.legend();a.set_xlabel('Iteration')
 fig.tight_layout();fig.savefig('/mnt/data/circumpunct_experiment7.png',dpi=150)
