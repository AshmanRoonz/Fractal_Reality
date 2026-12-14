"""Moving-window continuity and finite-time identity tests."""
import numpy as np,json
from pathlib import Path
from scipy.signal import find_peaks
from scipy.optimize import linear_sum_assignment
from circumpunct_emergent_harmonics import ops,dist,feature
from circumpunct_mediated_partitions import solve
P=Path(__file__).parent; L=128.; T=8.
def generate(n,dt,seed):
 x,D,step=ops(n,L,dt);k=2*np.pi*np.fft.fftfreq(n,L/n);rng=np.random.default_rng(seed);u=np.zeros(n);v=u.copy()
 for j in range(1,25):
  u+=rng.normal()*np.cos(2*np.pi*j*x/L)+rng.normal()*np.sin(2*np.pi*j*x/L);v+=rng.normal()*np.cos(2*np.pi*j*x/L)+rng.normal()*np.sin(2*np.pi*j*x/L)
 p=.5+.001*(u+1j*v)/np.sqrt(np.mean(u*u+v*v));m=np.fft.fft(abs(p)**2)/D;w=np.zeros(n,complex);tracks={};last=np.array([]);ids=[];nxt=0;rs=[];js=[];energy=[]
 for i in range(round(112/dt)+1):
  t=round(i*dt,8)
  if t>=72:
   r=abs(p)**2;j=2*np.imag(p.conj()*np.fft.ifft(1j*k*np.fft.fft(p)));rs.append(r);js.append(j)
   if i%round(.2/dt)==0:
    pk,_=find_peaks(np.tile(r,3),height=.5,prominence=.25,distance=round(2*n/L));idx=pk[(pk>=n)&(pk<2*n)]-n;pos=x[idx];new=[None]*len(pos)
    if len(last) and len(pos):
     dd=abs(dist(last[:,None],pos[None,:],L));a,b=linear_sum_assignment(dd)
     for aa,bb in zip(a,b):
      if dd[aa,bb]<=.75:new[bb]=ids[aa]
    for z in range(len(pos)):
     if new[z] is None:new[z]=nxt;nxt+=1
    left=r[(idx-1)%n];right=r[(idx+1)%n];den=left+right-2*r[idx];offset=np.divide(.5*(left-right),den,out=np.zeros_like(den),where=den!=0);ref=(pos+np.clip(offset,-.5,.5)*L/n)%L
    tracks[t]=dict(zip(new,ref.tolist()));last=pos;ids=new
   if abs(t-round(t))<1e-8:energy.append(float(L/n*(np.sum(abs(np.fft.ifft(1j*k*np.fft.fft(p)))**2-.5*r*r-np.fft.ifft(m).real*r)+np.sum(D*abs(m)**2+16*abs(w)**2)/(2*n))))
  if i<round(112/dt):p,m,w=step(p,m,w)
 return x,np.array(rs),np.array(js),tracks,energy

def measures(x,rs,js,c,dt,R):
 n=len(x);L=n*(x[1]-x[0]);dx=L/n;c=np.asarray(c);d=dist(x[None,:],c[:,None],L);W=np.exp(-.5*(d/R)**2);Wp=-d*W/R**2;Q=dx*np.sum(W*rs,axis=1);vel=np.diff(c)/dt;a=Wp*js;b=Wp*rs
 F=dx*.5*(np.sum(a[:-1]+a[1:],axis=1)-vel*np.sum(b[:-1]+b[1:],axis=1));gross=dx*.5*(np.sum(abs(a[:-1]-vel[:,None]*b[:-1]),axis=1)+np.sum(abs(a[1:]-vel[:,None]*b[1:]),axis=1))
 z=np.arange(-4*R,4*R+dx/2,dx);wz=np.exp(-.5*(z/R)**2);pr=np.array([np.interp((z+ci)%L,x,r,period=L) for ci,r in zip(c,rs)])*np.sqrt(wz);sim=(pr@pr[0])/(np.linalg.norm(pr,axis=1)*np.linalg.norm(pr[0]));q0=Q[0];contrast=Q/(dx*W.sum(axis=1)*rs.mean(axis=1));cum=np.r_[0,np.cumsum(F*dt)]
 return dict(shape_min=float(sim.min()),shape_end=float(sim[-1]),norm_range=float(np.ptp(Q)/q0),net_change=float((Q[-1]-q0)/q0),gross_exchange=float(gross.sum()*dt/q0),net_throughput=float(np.sum(abs(F))*dt/q0),flux_residual=float(np.max(abs(Q-q0-cum))/q0),contrast_min=float(contrast.min()),contrast_median=float(np.median(contrast)),q0=float(q0))
def hd(a,b):
 a=feature(a);b=feature(b);return float(np.linalg.norm(a/np.linalg.norm(a)-b/np.linalg.norm(b)))
def main():
 old=json.loads((P/'circumpunct_emergent_harmonics_results.json').read_text());out={'runs':[],'controls':[],'thresholds':{'shape_min':.9,'norm_range':.2,'contrast_min':2.,'gross_exchange':.5,'harmonic_distance':.3}}
 for run in old['runs']:
  n,dt,seed=run['n'],run['dt'],run['seed'];x,rs,js,tr,energy=generate(n,dt,seed);rows={(r['t'],r['id']):r for r in run['rows']};results=[]
  for t in range(72,105,8):
   tt=np.round(np.arange(t,t+T+.01,.2),8);common=set.intersection(*(set(tr[float(v)]) for v in tt))
   for ident in sorted(common):
    c0=np.array([tr[float(v)][ident] for v in tt]);c0=c0[0]+np.r_[0,np.cumsum(dist(c0[1:],c0[:-1],L))];c=np.interp(np.arange(round(T/dt)+1)*dt,tt-t,c0);i=round((t-72)/dt);sl=slice(i,i+len(c));a=rows.get((t,ident));b=rows.get((t+T,ident));h=hd(a,b) if a is not None and b is not None else None
    for R in [.8,1.6,3.2]:results.append(dict(t=t,id=int(ident),R=R,harmonic_distance=h,**measures(x,rs[sl],js[sl],c,dt,R)))
  r=dict(n=n,dt=dt,seed=seed,rows=results,late_energy_range=float(np.ptp(energy)/max(abs(energy[0]),1e-12)));out['runs'].append(r);print(n,seed,'tracks',len(results)//3,'energy',r['late_energy_range'],flush=True)
  for R in [.8,1.6,3.2]:
   rr=[v for v in results if v['R']==R];print(R,{k:round(float(np.median([v[k] for v in rr])),4) for k in ['shape_min','norm_range','gross_exchange','flux_residual','contrast_min']},flush=True)
  (P/'circumpunct_identity_results.json').write_text(json.dumps(out,indent=2))
 for n,dt in [(256,.01),(384,.005)]:
  length=48.;x,D,step=ops(n,length,dt);k=2*np.pi*np.fft.fftfreq(n,length/n);t=np.arange(round(T/dt)+1)*dt
  for typ,Q in [('stationary',2.),('stationary',4.),('stationary',6.),('odd_pair',8.),('uniform',None),('standing_wave',None),('free_gaussian',None),('moving_plane',None)]:
   sr=None;c=np.full(len(t),24.)
   if typ in ('stationary','odd_pair'):
    sr,(_,a,_,ker)=solve(n,length,1.,1.,4.,Q,typ=='odd_pair');p=a.astype(complex);m=np.fft.fft(a*a)/D;w=np.zeros(n,complex)
   elif typ=='uniform':p=np.full(n,.5,complex);m=np.fft.fft(abs(p)**2)/D;w=np.zeros(n,complex)
   elif typ=='standing_wave':p=np.cos(2*np.pi*6*(x-24)/length).astype(complex)
   elif typ=='free_gaussian':p=np.exp(-.5*((x-24)/.8)**2).astype(complex)
   elif typ=='moving_plane':p=.5*np.exp(1j*2*np.pi*4*x/length);c=24+2*(2*np.pi*4/length)*t
   rs=[];js=[];free=np.exp(-1j*dt*k*k)
   for z in range(len(t)):
    rs.append(abs(p)**2);js.append(2*np.imag(p.conj()*np.fft.ifft(1j*k*np.fft.fft(p))))
    if z+1<len(t):
     if typ in ('stationary','odd_pair','uniform'):p,m,w=step(p,m,w)
     else:p=np.fft.ifft(np.fft.fft(p)*free)
   for R in [.8,1.6,3.2]:out['controls'].append(dict(n=n,dt=dt,kind=typ,Q=Q,R=R,stationary_residual=sr['residual'] if sr else None,**measures(x,np.array(rs),np.array(js),c,dt,R)))
  print('controls',n,flush=True)
  (P/'circumpunct_identity_results.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
