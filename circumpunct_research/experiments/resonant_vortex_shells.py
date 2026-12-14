import numpy as np
from scipy.linalg import solve_banded
from pathlib import Path
import csv
P=Path(__file__).parent
# i psi_t=-lap psi-|psi|^2 psi+|psi|^4 psi. Radial imaginary time at fixed norm.
def radial(m,M,dr=.12,R=48,dt=.08,steps=16000):
 r=(np.arange(int(R/dr))+.5)*dr
 lo=(r-dr/2)/(r*dr**2); hi=(r+dr/2)/(r*dr**2)
 diag=-lo-hi-m*m/r**2; diag[-1]-=hi[-1]
 ab=np.zeros((3,len(r))); ab[0,1:]=-dt*hi[:-1]; ab[2,:-1]=-dt*lo[1:]; ab[1]=1-dt*diag
 norm=lambda f:np.sqrt(2*np.pi*dr*np.sum(r*f*f))
 rad=np.sqrt(M/(np.pi*.7)); f=np.exp(-((r-rad*.6)/(rad*.65+1))**2)*(r/(r+1))**m; f*=np.sqrt(M)/norm(f)
 for j in range(steps):
  z=solve_banded((1,1),ab,f+dt*(f**3-f**5)); z*=np.sqrt(M)/norm(z)
  err=np.max(abs(z-f)); f=z
  if err<1e-9:break
 return r,f,j+1,err

def run(m,M,seed=0,N=144,L=72,dt=.08,T=64):
 r,f,it,err=radial(m,M); x=(np.arange(N)-N//2)*L/N; X,Y=np.meshgrid(x,x); R=np.hypot(X,Y); th=np.arctan2(Y,X)
 prof=np.interp(R,r,f,right=0,left=0 if m else f[0]); psi=prof*np.exp(1j*m*th); rng=np.random.default_rng(seed); psi*=1+.02*rng.normal(size=psi.shape)
 k=2*np.pi*np.fft.fftfreq(N,L/N); K=k[:,None]**2+k[None,:]**2; prop=np.exp(-1j*dt*K)
 def step(z):
  a=abs(z)**2; z=z*np.exp(.5j*dt*(a-a*a)); z=np.fft.ifft2(prop*np.fft.fft2(z)); a=abs(z)**2; return z*np.exp(.5j*dt*(a-a*a))
 peak=r[np.argmax(f)]; half=r[f*f>max(f*f)/2]; ri,ro=half[0],half[-1]; ann=(R>=ri)&(R<=ro); inside=R<max(ri*.6,.6); sectors=np.floor((th+np.pi)/(2*np.pi)*24).astype(int)%24
 def metrics(z):
  a=abs(z)**2; sums=np.bincount(sectors[ann],weights=a[ann],minlength=24); counts=np.bincount(sectors[ann],minlength=24); s=sums/np.maximum(counts,1); return (a[ann].sum()/a.sum(),a[inside].mean()/a.max(),s.min()/s.max())
 init=metrics(psi); z0=psi.copy(); vals=[]
 for j in range(round(T/dt)):
  psi=step(psi)
  if (j+1)%round(8/dt)==0: vals.append(metrics(psi))
 final=metrics(psi); worst=min(v[2] for v in vals); masserr=abs(np.sum(abs(psi)**2)/np.sum(abs(z0)**2)-1)
 row=dict(m=m,M=M,seed=seed,dt=dt,N=N,iterations=it,relax_error=err,peak_radius=peak,inner_half=ri,outer_half=ro,initial_annulus=init[0],final_annulus=final[0],final_center=final[1],final_sector_ratio=final[2],min_sector_ratio=worst,mass_error=masserr)
 return row,(x,z0,psi,r,f)
if __name__=='__main__':
 rows=[]; best=None
 for m,M in [(0,100),(1,100),(1,300),(1,600),(2,300),(2,600),(3,600),(3,1000)]:
  row,arr=run(m,M); rows.append(row); print(row,flush=True)
  if m and (best is None or row['min_sector_ratio']>best[0]['min_sector_ratio']):best=(row,arr)
 with open(P/'resonant_vortex_shells.csv','w') as fp:
  w=csv.DictWriter(fp,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 np.savez(P/'resonant_vortex_example.npz',x=best[1][0],initial=best[1][1],final=best[1][2],r=best[1][3],f=best[1][4]);print('BEST',best[0],flush=True)
