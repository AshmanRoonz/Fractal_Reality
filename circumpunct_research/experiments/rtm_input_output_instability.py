"""Perturbation growth from an almost uniform field; same dynamics as primary experiment."""
import numpy as np,csv
from pathlib import Path

def main():
    rows=[]
    for h,dt in [(.25,.01),(.125,.005),(.0625,.0025)]:
      n=round(64/h);x=np.arange(n)*h;k=2*np.pi*np.fft.fftfreq(n,d=h); lin=np.exp(-1j*(1-np.cos(k*h))/h**2*dt)
      for seed in range(8):
        rng=np.random.default_rng(seed); noise=np.zeros(n,complex)
        # Same low frequency physical perturbation at every resolution.
        for m in range(1,21):
          noise+=rng.normal()*np.cos(2*np.pi*m*x/64)+rng.normal()*np.sin(2*np.pi*m*x/64)
        noise=noise.real/np.std(noise.real)
        for g in [-1,0,1]:
          u=(1+.001*noise).astype(complex); initial=np.mean(abs(u)**2); steps=round(10/dt)
          for step in range(steps+1):
            if step%round(2/dt)==0:
              rho=abs(u)**2;rows.append(dict(h=h,dt=dt,seed=seed,g=g,t=step*dt,density_cv=rho.std()/rho.mean(),peak=rho.max(),norm_rel_error=abs(rho.mean()-initial)/initial))
            if step==steps:break
            u*=np.exp(.5j*g*abs(u)**2*dt);u=np.fft.ifft(lin*np.fft.fft(u));u*=np.exp(.5j*g*abs(u)**2*dt)
    with (Path(__file__).parent/'rtm_input_output_instability.csv').open('w',newline='') as f:
      w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    for g in [-1,0,1]:
      for t in [0,2,4,6,8,10]:
        r=[a for a in rows if a['g']==g and a['t']==t and a['h']==.125]; print(g,t,np.mean([a['density_cv'] for a in r]),np.mean([a['peak'] for a in r]))
    print('fine/coarse final focusing cv',[(h,np.mean([a['density_cv'] for a in rows if a['g']==1 and a['t']==10 and a['h']==h])) for h in [.25,.125,.0625]])
    print('max relative norm error',max(a['norm_rel_error'] for a in rows))
if __name__=='__main__':main()
