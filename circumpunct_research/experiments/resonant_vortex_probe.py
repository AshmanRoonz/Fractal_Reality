import numpy as np
import csv
from pathlib import Path
from resonant_vortex_shells import radial,run
P=Path(__file__).parent
# Frozen radial vortex profile, linear weak probe, absorbing outer numerical region.
def probe(m=3,M=600,N=192,L=96,dt=.06,T=32):
 r,f,_,_=radial(m,M); ri,ro=r[f*f>max(f*f)/2][[0,-1]]
 x=(np.arange(N)-N//2)*L/N; X,Y=np.meshgrid(x,x); R=np.hypot(X,Y)
 V=2*np.interp(R,r,f,right=0,left=0)**2
 k=2*np.pi*np.fft.fftfreq(N,L/N); K=k[:,None]**2+k[None,:]**2; prop=np.exp(-1j*dt*K)
 sponge=.7*(np.clip((np.maximum(abs(X),abs(Y))-36)/10,0,1))**2
 out=[]
 for k0 in [.35,.7,1.2,1.8]:
  for wall in [False,True]:
   z=np.exp(-(X*X+Y*Y)/(2*2.5**2)+1j*k0*X); z/=np.linalg.norm(z); phase=np.exp(-.5*dt*(1j*V*wall+sponge)); vals=[]
   for j in range(round(T/dt)):
    z=phase*np.fft.ifft2(prop*np.fft.fft2(phase*z))
    if (j+1)%round(2/dt)==0 or j+1==round(T/dt):
     a=abs(z)**2; vals.append((a[R<ri].sum(),a[R>ro].sum()+1-a.sum(),a.sum()))
   out.append(dict(m=m,M=M,k=k0,barrier=wall,N=N,dt=dt,T=round(T/dt)*dt,inner_radius=ri,outer_radius=ro,retained=vals[-1][0],escaped_or_absorbed=vals[-1][1],norm=vals[-1][2],late_mean_retained=np.mean([v[0] for v in vals[-4:]])))
 return out
if __name__=='__main__':
 rows=probe()+probe(N=256,dt=.03)
 for row in rows:print(row,flush=True)
 with open(P/'resonant_vortex_probe.csv','w') as fp:
  w=csv.DictWriter(fp,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 # additional time/grid and seed controls for chosen ring
 checks=[]
 for seed,N,dt in [(1,144,.08),(2,144,.08),(0,192,.04)]:
  row,_=run(3,600,seed=seed,N=N,dt=dt); checks.append(row); print('CHECK',row,flush=True)
 with open(P/'resonant_vortex_checks.csv','w') as fp:
  w=csv.DictWriter(fp,fieldnames=checks[0]);w.writeheader();w.writerows(checks)
