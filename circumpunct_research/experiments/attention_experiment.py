"""Experiment 5. Directional response and state-dependent transmission, dimensionless periodic 3D grid. Requires NumPy, SciPy, Numba."""
import numpy as np,json
from scipy.sparse.csgraph import connected_components
from scipy.sparse import csr_matrix
from numba import njit
from pathlib import Path
N=96; M=24; H=.6; L=M*H; DT=.05; C=2.; GAMMA=.8; STEPS=1200
@njit(cache=True)
def run(x,th,w,orient,K,A,B,steps,anti,directed,interface):
 x=x.copy();th=th.copy();orient=orient.copy();now=np.zeros((M,M,M,5));old=now.copy();new=now.copy();src=now.copy();sx=np.empty((steps//40+1,N,3));st=np.empty((steps//40+1,N));sx[0]=x;st[0]=th; so=np.empty((steps//40+1,N,3));so[0]=orient; slow=np.ones((M,M,M))
 for t in range(1,steps+1):
  src[:]=0
  for i in range(N):
   p=x[i]/H;idx=np.floor(p).astype(np.int64);f=p-idx;co=np.cos(th[i]);si=np.sin(th[i]);val=np.zeros(5);grad=np.zeros((5,3))
   for a in range(2):
    for b in range(2):
     for d in range(2):
      wt=(f[0] if a else 1-f[0])*(f[1] if b else 1-f[1])*(f[2] if d else 1-f[2]);u=(idx[0]+a)%M;v=(idx[1]+b)%M;z=(idx[2]+d)%M
      s=wt*4*np.pi*C*C/H**3;src[u,v,z,0]+=s*co;src[u,v,z,1]+=s*si;src[u,v,z,2]+=s;src[u,v,z,3]+=s*co;src[u,v,z,4]+=s*si
      for q in range(5):
       val[q]+=wt*now[u,v,z,q];grad[q,0]+=wt*(now[(u+1)%M,v,z,q]-now[(u-1)%M,v,z,q])/(2*H);grad[q,1]+=wt*(now[u,(v+1)%M,z,q]-now[u,(v-1)%M,z,q])/(2*H);grad[q,2]+=wt*(now[u,v,(z+1)%M,q]-now[u,v,(z-1)%M,q])/(2*H)
   drive=A*(co*grad[0]+si*grad[1])-B*grad[2]
   norm=np.sqrt(np.sum(drive*drive)); a=orient[i].copy()
   if norm>1e-8:
    target=drive/norm; a+=DT*(target-a*np.dot(a,target)); a/=max(1e-12,np.sqrt(np.sum(a*a)))
   orient[i]=a
   vel=(1-directed)*drive+directed*a*max(0.,np.dot(a,drive));vel=vel/(1+np.sqrt(np.sum(vel*vel)))
   phase_grad=co*grad[1]-si*grad[0]-anti*(co*grad[4]-si*grad[3]);phase=co*val[1]-si*val[0]-anti*(co*val[4]-si*val[3])
   x[i]=(x[i]+DT*vel)%L;th[i]+=DT*(w[i]+K*(phase+directed*.35*np.dot(a,phase_grad)))
  for i in range(M):
   for j in range(M):
    for k in range(M):slow[i,j,k]=1/(1+interface*max(0.,now[i,j,k,2]))
  for i in range(M):
   for j in range(M):
    for k in range(M):
     for q in range(5):
      v=now[i,j,k,q];lap=0.; b0=slow[i,j,k] if q!=2 else 1.
      for u,vv,z in (((i-1)%M,j,k),((i+1)%M,j,k),(i,(j-1)%M,k),(i,(j+1)%M,k),(i,j,(k-1)%M),(i,j,(k+1)%M)):
       b1=slow[u,vv,z] if q!=2 else 1.;lap+=.5*(b0+b1)*(now[u,vv,z,q]-v)/H**2
      inv=.65 if q<2 else (1.65 if q==2 else .35)
      new[i,j,k,q]=(2*v-(1-GAMMA*DT)*old[i,j,k,q]+DT**2*(C*C*(lap-inv*inv*v)+src[i,j,k,q]))/(1+GAMMA*DT)
  old,now,new=now,new,old
  if t%40==0:sx[t//40]=x;st[t//40]=th;so[t//40]=orient
 return sx,st,so,slow

def dist(x):
 d=np.abs(x[:,None,:]-x[None,:,:]);return np.sqrt(np.sum(np.minimum(d,L-d)**2,axis=-1))
def groups(x,cut):
 n,lab=connected_components(csr_matrix(dist(x)<cut),directed=False);return [np.flatnonzero(lab==i) for i in range(n) if np.sum(lab==i)>=4]
def metrics(x,t,cut):
 gs=groups(x[-1],cut);old=groups(x[-11],cut);sz=[len(g) for g in gs];z=np.exp(1j*t[-1]);p=sum(sz);d=dist(x[-1]);np.fill_diagonal(d,np.inf)
 return dict(sizes=sorted(sz,reverse=True),coverage=p/N,local_R=sum(len(g)*abs(z[g].mean()) for g in gs)/p if p else None,global_R=float(abs(z.mean())),stability=sum(len(g)*max([len(np.intersect1d(g,h))/len(np.union1d(g,h)) for h in old] or [0]) for g in gs)/p if p else None,median_nn=float(np.median(d.min(1))))

if __name__=='__main__':
 root=Path(__file__).parent; results={}
 for seed in range(2):
  rng=np.random.default_rng(seed);x=rng.uniform(L/2-4,L/2+4,(N,3));th=rng.uniform(-np.pi,np.pi,N);w=rng.normal(0,.35,N);a=rng.normal(size=(N,3));a/=np.linalg.norm(a,axis=1)[:,None]
  for name,d,b in [('baseline',0.,0.),('direction',.75,0.),('transmission',0.,.15),('both',.75,.15)]:
   xx,tt,aa,slow=run(x,th,w,a,.55,.65,1.5,STEPS,.07,d,b)
   m={str(c):metrics(xx,tt,c) for c in [.65,.9,1.2,1.5]};m['orient_persistence']=float(np.mean(np.sum(aa[-1]*aa[-6],axis=1)));m['min_speed_ratio']=float(np.sqrt(slow.min()));results[f'{seed}_{name}']=m; print(seed,name,m['0.9'],m['min_speed_ratio'],flush=True);np.savez_compressed(root/f'attention_{seed}_{name}.npz',x=xx,theta=tt,orientation=aa,transmission=slow);(root/'attention_results.json').write_text(json.dumps(results,indent=2))
