"""Local impulse-response signatures on the evolving coupled NLS field."""
import numpy as np,json,networkx as nx
from pathlib import Path
from scipy.signal import find_peaks
from scipy.optimize import linear_sum_assignment
from scipy.linalg import eigvals
from circumpunct_mediated_partitions import solve
OUT=Path(__file__).with_name('circumpunct_emergent_harmonics_results.json')
L=128.; sample=.2; duration=4.; freq=np.arange(1,9)*2*np.pi/duration

def ops(n,L,dt):
 x=np.arange(n)*L/n;k=2*np.pi*np.fft.fftfreq(n,L/n);D=1+16*k*k;om=np.sqrt(D)/4
 kin=np.exp(-.5j*dt*k*k);c=np.cos(om*dt);s=np.sin(om*dt);so=s/om;co=(1-c)/om**2
 def step(p,m,w):
  p=np.fft.ifft(np.fft.fft(p,axis=-1)*kin,axis=-1);r=abs(p)**2;eq=np.fft.fft(r,axis=-1)/D;old=m-eq
  integ=eq*dt+old*so+w*co;m=eq+old*c+w*so;w=-old*om*s+w*c
  p*=np.exp(1j*(r*dt+np.fft.ifft(integ,axis=-1).real));p=np.fft.ifft(np.fft.fft(p,axis=-1)*kin,axis=-1)
  return p,m,w
 return x,D,step

def dist(x,y,L):return (x-y+L/2)%L-L/2

def baseline(n,dt,seed):
 x,D,step=ops(n,L,dt);rng=np.random.default_rng(seed);u=np.zeros(n);v=u.copy()
 for j in range(1,25):
  u+=rng.normal()*np.cos(2*np.pi*j*x/L)+rng.normal()*np.sin(2*np.pi*j*x/L);v+=rng.normal()*np.cos(2*np.pi*j*x/L)+rng.normal()*np.sin(2*np.pi*j*x/L)
 p=.5+.001*(u+1j*v)/np.sqrt(np.mean(u*u+v*v));m=np.fft.fft(abs(p)**2)/D;w=np.zeros(n,complex);snaps={};traces={};last=np.array([]);ids=[];nxt=0
 for i in range(round(116/dt)+1):
  if i%round(sample/dt)==0 and i*dt>=71.999:
   t=round(i*dt,5);r=abs(p)**2;pk,_=find_peaks(np.tile(r,3),height=.5,prominence=.25,distance=round(2*n/L));pos=x[pk[(pk>=n)&(pk<2*n)]-n];new=[None]*len(pos)
   if len(last) and len(pos):
    d=abs(dist(last[:,None],pos[None,:],L));a,b=linear_sum_assignment(d)
    for j,k in zip(a,b):
     if d[j,k]<=.75:new[k]=ids[j]
   for j in range(len(pos)):
    if new[j] is None:new[j]=nxt;nxt+=1
   traces[t]=dict(zip(new,pos.tolist()));last=pos;ids=new
   if t in range(72,113,8):snaps[t]=(p.copy(),m.copy(),w.copy())
  if i<round(116/dt):p,m,w=step(p,m,w)
 return snaps,traces

def probe(state,tracks,t,n,dt,L,eps):
 x,D,step=ops(n,L,dt);times=np.arange(0,duration+sample/2,sample);ids=[i for i in tracks[t] if all(i in tracks[round(t+s,5)] for s in times)]
 if not ids:return []
 pos=np.array([tracks[t][i] for i in ids]);W=np.exp(-.5*(dist(x[None,:],pos[:,None],L)/.8)**2);p,m,w=state
 ps=np.concatenate([p[None,:]*np.exp(1j*eps*W),p[None,:]*np.exp(-1j*eps*W)]);ms=np.tile(m,(2*len(ids),1));ws=np.tile(w,(2*len(ids),1));mass=np.sum(W*abs(p)**2,axis=1)*L/n;resp=[]
 for j in range(round(duration/dt)+1):
  if j%round(sample/dt)==0:
   s=round(t+j*dt,5);pn=np.array([tracks[s][i] for i in ids]);win=np.exp(-.5*(dist(x[None,:],pn[:,None],L)/.8)**2);dr=(abs(ps[:len(ids)])**2-abs(ps[len(ids):])**2)/(2*eps);resp.append(np.sum(win*dr,axis=1)*L/n/mass)
  if j<round(duration/dt):ps,ms,ws=step(ps,ms,ws)
 resp=np.array(resp).T;H=(resp*np.hanning(len(times)))@np.exp(-1j*times[:,None]*freq[None,:])*sample
 return [dict(id=int(i),t=t,position=float(pos[j]),mass=float(mass[j]),response=resp[j].tolist(),Hreal=H[j].real.tolist(),Himag=H[j].imag.tolist()) for j,i in enumerate(ids)]

def feature(r):return np.array(r['Hreal'])+1j*np.array(r['Himag'])
def norm(r):
 f=feature(r);return f/max(np.linalg.norm(f),1e-15)
def compare(rows):
 rng=np.random.default_rng(55);out=[]
 for t in range(72,105,8):
  a={r['id']:r for r in rows if r['t']==t};b={r['id']:r for r in rows if r['t']==t+8};ids=sorted(a.keys()&b.keys());n=len(ids)
  if n<2:continue
  X=np.array([norm(a[i]) for i in ids]);Y=np.array([norm(b[i]) for i in ids]);d=np.linalg.norm(X[:,None]-Y[None,:],axis=2);off=~np.eye(n,dtype=bool)
  D=np.linalg.norm(X[:,None]-X[None,:],axis=2)**2;E=np.linalg.norm(Y[:,None]-Y[None,:],axis=2)**2;G=nx.Graph();G.add_nodes_from(range(n));G.add_weighted_edges_from((i,j,float(D[i,j])) for i in range(n) for j in range(i+1,n));pairs=list(nx.min_weight_matching(G));random=[]
  for z in range(200):
   p=rng.permutation(n);random.append(float(np.mean([E[p[i],p[i+1]] for i in range(0,2*len(pairs),2)])))
  mass=np.array([a[i]['mass'] for i in ids]);mass2=np.array([b[i]['mass'] for i in ids]);md=abs(mass[:,None]-mass2[None,:]);out.append(dict(t=t,n=n,own=float(np.diag(d).mean()),other=float(d[off].mean()),nearest=int(sum(np.argmin(d,axis=1)==np.arange(n))),mass_nearest=int(sum(np.argmin(md,axis=1)==np.arange(n))),chance=1/n,matched_future=float(np.mean([E[i,j] for i,j in pairs])),random_future=float(np.mean(random)),pairs=len(pairs)))
 return out

def main():
 runs=[]
 for n,dt,seed in [(512,.02,0),(1024,.01,0),(512,.02,1),(512,.02,2)]:
  snaps,traces=baseline(n,dt,seed);rows=[];ref=[]
  for t,state in snaps.items():
   r=probe(state,traces,t,n,dt,L,1e-4);rows+=r
   if t==96:
    rr=probe(state,traces,t,n,dt/2,L,1e-5)
    for a,b in zip(r,rr):ref.append(float(np.linalg.norm(feature(a)-feature(b))/max(np.linalg.norm(feature(b)),1e-15)))
  c=compare(rows);runs.append(dict(n=n,dt=dt,seed=seed,rows=rows,comparisons=c,probe_refinement=ref));print('run',n,dt,seed,'rows',len(rows),'ref',ref,'comp',c,flush=True)
  OUT.write_text(json.dumps(dict(runs=runs,stationary=[]),indent=2))
 stat=[]
 for Q in [2.,4.,6.]:
  r,(xx,a,k2,ker)=solve(256,48,1.,1.,4.,Q,False);n=len(a);m=np.fft.fft(a*a)*ker;w=np.zeros(n,complex);tracks={round(float(t),5):{0:24.} for t in np.arange(0,duration+sample/2,sample)};state=(a.astype(complex),m,w)
  r['signature']=probe(state,tracks,0,n,.01,48.,1e-4)[0]
  # Translation and global phase invariance control on the same stationary profile.
  shift=32;shifted=(np.roll(state[0],shift)*np.exp(.7j),np.fft.fft(np.roll(np.fft.ifft(m).real,shift)),w.copy());tr={t:{0:24+shift*48/n} for t in tracks};rr=probe(shifted,tr,0,n,.01,48.,1e-4)[0]
  r['shift_relative_error']=float(np.linalg.norm(feature(rr)-feature(r['signature']))/np.linalg.norm(feature(r['signature'])))
  I=np.eye(n);Z=np.zeros_like(I);K=np.fft.ifft(k2[:,None]*np.fft.fft(I,axis=0),axis=0).real;A=np.diag(a);Lm=K-np.diag(a*a+np.fft.ifft(m).real+r['mu']);Lp=Lm-2*A@A;D=I+16*K
  B=np.block([[Z,Lm,Z,Z],[-Lp,Z,A,Z],[Z,Z,Z,I],[2*A/16,Z,-D/16,Z]])
  eig=eigvals(B);r['max_growth_tau4']=float(eig.real.max());r['unstable_count_tau4']=int(sum(eig.real>1e-5));stat.append(r);print('stationary',Q,r['residual'],r['mu'],r['shift_relative_error'],r['max_growth_tau4'],flush=True)
 OUT.write_text(json.dumps(dict(runs=runs,stationary=stat,probe=dict(duration=duration,sample=sample,angular_frequencies=freq.tolist(),width=.8,eps=1e-4)),indent=2))
if __name__=='__main__':main()
