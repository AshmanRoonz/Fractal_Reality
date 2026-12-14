"""Three-field split-step experiment. Control and data couple only through a vortex.
Dimensionless periodic grid; absorbing layer on travelling fields; no absorber on ring.
"""
import numpy as np, csv
from pathlib import Path
from scipy.ndimage import map_coordinates
from resonant_vortex_shells import radial
P=Path(__file__).parent

def run(r,f,M,kc,ks,delay=0,N=128,dt=.1,T=80,seed=0,back=True,angle=0):
 L=128; dx=L/N; x=(np.arange(N)-N//2)*dx; X,Y=np.meshgrid(x,x); R=np.hypot(X,Y); th=np.arctan2(Y,X)
 p=np.interp(R,r,f,left=0,right=0)*np.exp(3j*th);p*=1+.015*np.random.default_rng(seed).normal(size=p.shape);p*=np.sqrt(600/(dx*dx*np.sum(abs(p)**2)))
 def packet(m,k,ang):
  z=np.exp(-R**2/50+1j*k*(X*np.cos(ang)+Y*np.sin(ang)));return z*np.sqrt(m/(dx*dx*np.sum(abs(z)**2)))
 c=packet(M,kc,angle); s=np.zeros_like(c); S=.05
 k=2*np.pi*np.fft.fftfreq(N,dx); prop=np.exp(-1j*dt*(k[:,None]**2+k[None,:]**2)); damp=np.exp(-dt*.12*np.maximum((R-48)/10,0)**2)
 ri,ro=r[f*f>max(f*f)/2][[0,-1]]; outside=R>ro+5; ann=(R>=ri-3)&(R<=ro+5)
 theta=np.arange(96)*2*np.pi/96; rr=np.arange(max(0,ri-5),ro+8,.5);coords=np.array([N//2+np.sin(theta)[:,None]*rr[None,:]/dx,N//2+np.cos(theta)[:,None]*rr[None,:]/dx])
 def kick(p,c,s):
  a=abs(p)**2; b=abs(c)**2; d=abs(s)**2
  return p*np.exp(-.5j*dt*(-a+a*a+2*(b if back else 0)+2*d)),c*np.exp(-1j*dt*a),s*np.exp(-1j*dt*a)
 def metrics(t):
  a=abs(p)**2; d=abs(s)**2; peaks=map_coordinates(a,coords,order=1).max(axis=1).reshape(24,4).mean(axis=1)
  return dict(t=t,weakest=peaks.min()/np.median(peaks),annulus=a[ann].sum()/a.sum(),escape=1-d[~outside].sum()*dx*dx/S if t>=delay else 0,absorbed=1-d.sum()*dx*dx/S if t>=delay else 0,inside=d[R<ri].sum()*dx*dx/S,ring_mass=a.sum()*dx*dx)
 ts=[]
 for i in range(round(T/dt)):
  if i==round(delay/dt):s=packet(S,ks,0)
  p,c,s=kick(p,c,s)
  p,c,s=[np.fft.ifft2(prop*np.fft.fft2(z)) for z in (p,c,s)]
  p,c,s=kick(p,c,s);c*=damp;s*=damp
  if (i+1)%round(2/dt)==0:ts.append(metrics((i+1)*dt))
 late=[z for z in ts if z['t']>=T-20];return dict(M=M,kc=kc,ks=ks,delay=delay,N=N,dt=dt,seed=seed,back=back,angle=angle,escape=ts[-1]['escape'],absorbed=ts[-1]['absorbed'],inside=ts[-1]['inside'],weakest_min=min(z['weakest'] for z in ts),late_weakest=min(z['weakest'] for z in late),late_annulus=min(z['annulus'] for z in late),masserror=abs(ts[-1]['ring_mass']/600-1)),ts

def main():
 import sys
 from concurrent.futures import ProcessPoolExecutor
 r,f,*_=radial(3,600)
 cases=[dict(M=M,kc=.7,ks=ks,delay=delay) for ks in [1.,1.15,1.3] for delay in [0,8] for M in [0,5,10]]
 if len(sys.argv)>1 and sys.argv[1]=='check':
  ks=float(sys.argv[2]);delay=float(sys.argv[3]);M=float(sys.argv[4]);
  cases=[dict(M=m,kc=.7,ks=ks,delay=delay,N=N,dt=dt,seed=seed,back=back,angle=angle) for m,N,dt,seed,back,angle in [(0,192,.05,0,True,0),(M,192,.05,0,True,0),(M,128,.1,1,True,0),(M,128,.1,0,False,0),(M,128,.1,0,True,np.pi)]]
  name='wave_control_gate_checks'
 else:name='wave_control_gate_results'
 def save(path,rows):
  with open(P/path,'w') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 rows=[];times=[]
 with ProcessPoolExecutor(max_workers=4) as pool:
  futures=[pool.submit(run,r,f,**kw) for kw in cases]
  for j,fu in enumerate(futures):
   row,ts=fu.result();rows.append(row);times.extend(dict(case=j,**v) for v in ts);print(row,flush=True);save(name+'.csv',rows);save(name+'_timeseries.csv',times)
if __name__=='__main__':main()
