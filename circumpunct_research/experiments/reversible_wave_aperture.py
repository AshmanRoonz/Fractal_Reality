"""Reciprocal vortex with directed pulse. Probe absorbing exterior; dimensionless units."""
import numpy as np,csv
from pathlib import Path
from scipy.ndimage import map_coordinates
from resonant_vortex_shells import radial
P=Path(__file__).parent

def run(r,f,M,k0,N=128,L=128.,dt=.1,T=80.,back=True,seed=0,angle=0.):
 dx=L/N;x=(np.arange(N)-N//2)*dx;X,Y=np.meshgrid(x,x);R=np.hypot(X,Y);th=np.arctan2(Y,X);rng=np.random.default_rng(seed)
 p=np.interp(R,r,f,left=0,right=0)*np.exp(3j*th);p*=1+.015*rng.normal(size=p.shape);p*=np.sqrt(600/(dx**2*np.sum(abs(p)**2)))
 c=np.exp(-R**2/50+1j*k0*(X*np.cos(angle)+Y*np.sin(angle)));c*=np.sqrt(M/(dx**2*np.sum(abs(c)**2)))
 k=2*np.pi*np.fft.fftfreq(N,dx);K=k[:,None]**2+k[None,:]**2;prop=np.exp(-1j*dt*K);damp=np.exp(-dt*.12*np.maximum((R-48)/10,0)**2)
 ri,ro=r[f*f>max(f*f)/2][[0,-1]];ann=(R>=ri-3)&(R<=ro+5);inside=R<ri;outside=R>ro+5
 theta=np.arange(96)*2*np.pi/96+angle;rr=np.arange(max(0,ri-5),ro+8,.5)
 coords=np.array([N//2+np.sin(theta)[:,None]*rr[None,:]/dx,N//2+np.cos(theta)[:,None]*rr[None,:]/dx])
 def metric(t):
  a,b=abs(p)**2,abs(c)**2;peaks=map_coordinates(a,coords,order=1).max(axis=1);sectors=peaks.reshape(24,4).mean(axis=1);front=np.mean(peaks[np.r_[0:5,92:96]]);other=np.median(peaks[12:84]);
  return dict(t=t,front_ratio=float(front/other),weakest=float(sectors.min()/np.median(sectors)),annulus=float(a[ann].sum()/a.sum()),inside=float(b[inside].sum()*dx**2/M) if M else 0.,escape=float(1-b[~outside].sum()*dx**2/M) if M else 0.,ring_mass=float(a.sum()*dx**2))
 ts=[metric(0)];snaps={0:abs(p)**2}
 for i in range(round(T/dt)):
  a,b=abs(p)**2,abs(c)**2;p*=np.exp(-.5j*dt*(-a+a*a+(2*b if back else 0)));c*=np.exp(-1j*dt*a)
  p=np.fft.ifft2(prop*np.fft.fft2(p));c=np.fft.ifft2(prop*np.fft.fft2(c))
  a,b=abs(p)**2,abs(c)**2;p*=np.exp(-.5j*dt*(-a+a*a+(2*b if back else 0)));c*=np.exp(-1j*dt*a);c*=damp
  if (i+1)%round(2/dt)==0:
   t=(i+1)*dt;ts.append(metric(t));snaps[round(t)]=abs(p)**2
 worst=min(ts,key=lambda s:s['front_ratio']);late=[s for s in ts if s['t']>=T-20]
 row=dict(M=M,k=k0,N=N,dt=dt,seed=seed,angle=angle,reciprocal=back,initial_front=ts[0]['front_ratio'],min_front=worst['front_ratio'],min_t=worst['t'],final_front=ts[-1]['front_ratio'],late_front_min=min(s['front_ratio'] for s in late),late_weakest_min=min(s['weakest'] for s in late),late_annulus_min=min(s['annulus'] for s in late),escape=ts[-1]['escape'],inside=ts[-1]['inside'],masserr=abs(ts[-1]['ring_mass']/600-1))
 return row,ts,(x,snaps[0],snaps[round(worst['t'])],snaps[round(T)])
def save(name,rows):
 with open(P/name,'w') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
if __name__=='__main__':
 r,f,*_=radial(3,600);rows=[];times=[]
 for M,k,back in [(0,0,True),(20,.7,True),(35,.7,True),(50,.7,True),(20,1.,True),(35,1.,True),(50,1.,True),(35,.7,False)]:
  row,ts,arr=run(r,f,M,k,back=back);rows.append(row);times.extend([dict(case=len(rows),**s) for s in ts]);print(row,flush=True);save('reversible_wave_aperture.csv',rows);save('reversible_wave_aperture_timeseries.csv',times)
  np.savez(P/f'aperture_case_{len(rows)}.npz',x=arr[0],initial=arr[1],minimum=arr[2],final=arr[3])
