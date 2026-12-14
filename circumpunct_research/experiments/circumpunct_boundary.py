import numpy as np,json
from pathlib import Path
from scipy.spatial import cKDTree
OUT=Path(__file__).parent

def step(a,c,dt):
 def f(z):return z+sum(np.roll(z,s,k) for k in [-2,-1] for s in [-1,1])-4*z-(1+1j*c)*abs(z)**2*z
 return a+dt*f(a+.5*dt*f(a))
def domains(a):
 n=len(a); x=np.angle(np.roll(a,-1,1)*a.conj()); y=np.angle(np.roll(a,-1,0)*a.conj()); q=np.rint((x+np.roll(y,-1,1)-np.roll(x,-1,0)-y)/(2*np.pi)); p=np.argwhere(q!=0)+.5
 d,l=cKDTree(p,boxsize=n).query(np.indices(a.shape).reshape(2,-1).T); d=d.reshape(a.shape); l=l.reshape(a.shape)
 e=[l!=np.roll(l,-1,k) for k in range(2)]; b=e[0]|e[1]|np.roll(e[0],1,0)|np.roll(e[1],1,1)
 return p,d,l,e,b,np.sqrt(x*x+y*y)
def box(b):
 p=np.argwhere(b); n=len(b); sc=[2,4,8,16]; cnt=[np.mean([len(np.unique(((p+[x,y])%n)//s,axis=0)) for x,y in [(0,0),(s//2,0),(0,s//2),(s//2,s//2)]]) for s in sc]; return [float(x) for x in cnt],float(-np.polyfit(np.log(sc),np.log(cnt),1)[0])
def response(a,d,l,e,c,seed,dt):
 n=len(a); rng=np.random.default_rng(seed+1000); cand=[]; grid=np.indices(a.shape)
 for k,edge in enumerate(e):
  v0=np.eye(2,dtype=int)[k]
  for p in np.argwhere(edge):
   for sign in [1,-1]:
    v=sign*v0; start=p if sign==1 else (p+v0)%n; s=(start-4*v)%n; cross=(s+9*v)%n; inward=(s-9*v)%n; tag=l[tuple(s)]; tang=np.array([-v[1],v[0]]); ts=[cross,inward]
    for t in [tang,-tang]:
     z=(s+9*t)%n
     if l[tuple(z)]==tag:ts.append(z)
    if len(ts)<3 or l[tuple(cross)]==tag or l[tuple(inward)]!=tag or l[tuple(start)]!=tag or min(d[tuple(t)] for t in [s]+ts)<5:continue
    cand.append((s,ts))
 rng.shuffle(cand); chosen=[]
 for s,ts in cand:
  if any(np.linalg.norm(np.minimum(abs(s-z[0]),n-abs(s-z[0])))<8 for z in chosen):continue
  chosen.append((s,ts))
  if len(chosen)==10:break
 if not chosen:return []
 pert=[]; targets=[]
 for s,ts in chosen:
  delta=abs(grid-s[:,None,None]); delta=np.minimum(delta,n-delta); g=np.exp(-np.sum(delta**2,axis=0)/(2*1.5**2)); pert.append(a*np.exp(.1j*g));targets.append(ts)
 states=np.stack([a]+pert).astype(np.complex64); sums=[np.zeros(len(t)) for t in targets]
 for i in range(1,round(20/dt)+1):
  states=step(states,c,dt)
  if i%round(.5/dt)==0 and i*dt>=2:
   delta=abs(states[1:]-states[0])**2
   for j,ts in enumerate(targets):
    for k,t in enumerate(ts):
     ii=(t[0]+np.arange(-1,2))%n; jj=(t[1]+np.arange(-1,2))%n; sums[j][k]+=delta[j][np.ix_(ii,jj)].mean()*.5
 return [dict(cross=float(np.sqrt(s[0])),inward=float(np.sqrt(s[1])),tangent=float(np.sqrt(np.mean(s[2:]))),source=chosen[j][0].tolist()) for j,s in enumerate(sums)]
def run(seed,c,n=128,T=160,dt=.05):
 rng=np.random.default_rng(seed); a=(.15*(rng.normal(size=(n,n))+1j*rng.normal(size=(n,n)))).astype(np.complex64)
 for k in range(round(T/dt)):a=step(a,c,dt)
 p,d,l,e,b,grad=domains(a); valid=d>5; band=b&valid; wide=np.logical_or.reduce([np.roll(np.roll(b,i,0),j,1) for i in [-1,0,1] for j in [-1,0,1]]); inner=valid&~wide; amp=abs(a)
 r=dict(seed=seed,c=c,n=n,T=T,dt=dt,centers=len(p),boundary_amp=float(amp[band].mean()),interior_amp=float(amp[inner].mean()),boundary_grad=float(grad[band].mean()),interior_grad=float(grad[inner].mean()),box=box(b),responses=response(a,d,l,e,c,seed,dt))
 return r,(a,p,l,b)
if __name__=='__main__':
 import sys
 c=float(sys.argv[1]);seed=int(sys.argv[2]);n=int(sys.argv[3]) if len(sys.argv)>3 else 128;dt=float(sys.argv[4]) if len(sys.argv)>4 else .05
 r,(a,p,l,b)=run(seed,c,n=n,dt=dt); suffix=f'{c}_{seed}_{n}_{dt}';(OUT/f'boundary_{suffix}.json').write_text(json.dumps(r,indent=2));np.savez_compressed(OUT/f'boundary_{suffix}.npz',a=a,p=p,l=l,b=b);print(json.dumps({**r,'responses':len(r['responses'])}),flush=True)
