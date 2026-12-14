"""Reciprocal cubic-quintic vortex and inner field, periodic FFT split step."""
import numpy as np, csv
from pathlib import Path
from resonant_vortex_shells import radial
P=Path(__file__).parent

def simulate(r,f,M,mode,seed=0,k0=0.,N=96,L=96.,dt=.08,T=32.,pert=.08):
 dx=L/N;x=(np.arange(N)-N//2)*dx; X,Y=np.meshgrid(x,x); R=np.hypot(X,Y); th=np.arctan2(Y,X)
 p=np.interp(R,r,f,left=0,right=0)*np.exp(3j*th);rng=np.random.default_rng(seed);p*=1+pert*np.cos(2*th+.37)+.015*rng.normal(size=R.shape);p*=np.sqrt(600/(dx**2*np.sum(abs(p)**2)))
 c=np.exp(-R**2/50+1j*k0*X);c*=np.sqrt(M/(dx**2*np.sum(abs(c)**2)))
 k=2*np.pi*np.fft.fftfreq(N,dx);K=k[:,None]**2+k[None,:]**2;prop=np.exp(-1j*dt*K)
 ri,ro=r[f*f>max(f*f)/2][[0,-1]];ann=(R>=ri)&(R<=ro);inside=R<ri;core=R<ri*.6
 sec=np.floor((th+np.pi)/(2*np.pi)*24).astype(int)%24;counts=np.bincount(sec[ann],minlength=24)
 g=2. if mode!='uncoupled' else 0.;back=g if mode=='reciprocal' else 0.
 def energy(p,c):
  a,b=abs(p)**2,abs(c)**2;grad=lambda z:np.sum(K*abs(np.fft.fft2(z))**2)/N**2
  return dx**2*(grad(p)+grad(c)+np.sum(-.5*a*a+a*a*a/3+g*a*b))
 def metric(p,c):
  a,b=abs(p)**2,abs(c)**2;s=np.bincount(sec[ann],weights=a[ann],minlength=24)/counts
  return dict(sector=float(s.min()/s.max()),annulus=float(a[ann].sum()/a.sum()),core=float(a[core].mean()/a.max()),radius=float((a*R).sum()/a.sum()),retention=float(b[inside].sum()/b.sum()))
 e0=energy(p,c);initial=metric(p,c);series=[]
 for i in range(round(T/dt)):
  a,b=abs(p)**2,abs(c)**2;p*=np.exp(-.5j*dt*(-a+a*a+back*b));c*=np.exp(-.5j*dt*g*a)
  p=np.fft.ifft2(prop*np.fft.fft2(p));c=np.fft.ifft2(prop*np.fft.fft2(c))
  a,b=abs(p)**2,abs(c)**2;p*=np.exp(-.5j*dt*(-a+a*a+back*b));c*=np.exp(-.5j*dt*g*a)
  if (i+1)%round(4/dt)==0 or i+1==round(T/dt):series.append(dict(t=(i+1)*dt,**metric(p,c)))
 final=series[-1];late=series[len(series)//2:]
 row=dict(mode=mode,inner_mass=M,seed=seed,k=k0,N=N,dt=dt,T=T,pert=pert,initial_sector=initial['sector'],final_sector=final['sector'],min_sector=min(v['sector'] for v in series),final_annulus=final['annulus'],final_core=final['core'],initial_radius=initial['radius'],final_radius=final['radius'],final_retention=final['retention'],late_retention=np.mean([v['retention'] for v in late]),energy_relative_error=abs(energy(p,c)-e0)/max(abs(e0),1),mass_error_psi=abs(dx**2*np.sum(abs(p)**2)/600-1),mass_error_chi=abs(dx**2*np.sum(abs(c)**2)/M-1))
 return row,series,(x,p,c)
if __name__=='__main__':
 r,f,*_=radial(3,600);rows=[];times=[]
 cases=[(m,mode,0,0.,96,.08) for m in [10,50,150] for mode in ['uncoupled','oneway','reciprocal']]
 cases += [(50,mode,0,1.2,96,.08) for mode in ['oneway','reciprocal']]
 cases += [(50,'reciprocal',1,0.,96,.08),(50,'reciprocal',0,0.,144,.04),(150,'reciprocal',0,0.,144,.04)]
 for m,mode,seed,k,N,dt in cases:
  row,series,arr=simulate(r,f,m,mode,seed,k,N=N,dt=dt);rows.append(row);times.extend([dict(mode=mode,inner_mass=m,seed=seed,k=k,N=N,dt=dt,**s) for s in series]);print({k:round(v,5) if isinstance(v,float) else v for k,v in row.items()},flush=True)
  if m==50 and mode=='reciprocal' and N==96 and seed==0 and k==0:np.savez(P/'reciprocal_vortex_example.npz',x=arr[0],psi=arr[1],chi=arr[2])
  for name,data in [('reciprocal_vortex_results.csv',rows),('reciprocal_vortex_timeseries.csv',times)]:
   with open(P/name,'w') as fp:w=csv.DictWriter(fp,fieldnames=data[0]);w.writeheader();w.writerows(data)
 # Directional comparison, including a finer-grid check of the strongest wave.
 directional=[]
 for k,N,dt in [(0.35,96,.08),(.7,96,.08),(1.,96,.08),(1.2,144,.04)]:
  for mode in ['oneway','reciprocal']:
   row,_,_=simulate(r,f,50,mode,k0=k,N=N,dt=dt);directional.append(row)
 with open(P/'reciprocal_vortex_directional.csv','w') as fp:
  w=csv.DictWriter(fp,fieldnames=directional[0]);w.writeheader();w.writerows(directional)
