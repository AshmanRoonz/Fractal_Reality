"""Conservative nonlocal aggregation, exploratory model. Dimensionless periodic 2D domain."""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import maximum_filter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).resolve().parent
N=96; DT=.4; STEPS=1000; A=.6; B=1.; S=2.5; CHI=1.5
MODES={'diffusion':(0.,[(1.,2.)]),'single':(CHI,[(1.,2.)]),'multiscale':(CHI,[(1/3,2.),(1/3,6.),(1/3,18.)])}
def make_step(n,h,mode):
    chi,weights=MODES[mode]; k=2*np.pi*np.fft.fftfreq(n,d=h); k2=k[:,None]**2+k[None,:]**2
    K=sum(w*np.exp(-.5*sig**2*k2) for w,sig in weights)
    den=1+DT*k2*(A+S); num=1+DT*k2*(S+chi*K)
    def step(u):
        return np.fft.ifft2((num*np.fft.fft2(u)-DT*k2*B*np.fft.fft2(u*u*u))/den).real
    return step,k2,K
def rms(x): return float(np.sqrt(np.mean(x*x)))
def info(u,k2,K,mode):
    chi,_=MODES[mode]; q=np.fft.ifft2(K*np.fft.fft2(u)).real
    energy=np.mean(A*u*u/2+B*u**4/4-chi*u*q/2)
    ps=abs(np.fft.fft2(u-u.mean()))**2; ps[0,0]=0
    wave=float(2*np.pi*ps.sum()/np.sum(np.sqrt(k2)*ps)) if ps.sum()>1e-24 else None
    return dict(std=float(u.std()),mean=float(u.mean()),energy=float(energy),wavelength=wave,peaks=int(((u==maximum_filter(u,size=5,mode='wrap'))&(u>.2)).sum()),min_density=float(1+u.min()),max_density=float(1+u.max()))
def avg(u,b):
    n=u.shape[0];return u.reshape(n//b,b,n//b,b).mean((1,3))
def main():
    records=[]; coarse=[]; snapshots={}; rotation=[]
    for mode in MODES:
        step,k2,K=make_step(N,1.,mode); rate=k2*(MODES[mode][0]*K-A); idx=np.unravel_index(np.argmax(rate),rate.shape)
        predicted=float(2*np.pi/np.sqrt(k2[idx])) if rate[idx]>0 else None
        for seed in (1,2,3):
            u=.01*np.random.default_rng(seed).standard_normal((N,N)); u-=u.mean(); initial=u.copy(); hist=[]; frames=[]
            rotation.append(dict(mode=mode,seed=seed,error=rms(step(np.rot90(u))-np.rot90(step(u)))/rms(step(u))))
            for t in range(STEPS+1):
                if t in (0,250,500,750,1000):
                    rec=info(u,k2,K,mode);rec['time']=t*DT; hist.append(rec);frames.append(u.copy())
                if t==750: base=u.copy()
                if t<STEPS:u=step(u)
            records.append(dict(mode=mode,seed=seed,predicted_linear_wavelength=predicted,history=hist,mass_error=float(abs(u.mean()-initial.mean()))))
            print(mode,seed,hist[-1],flush=True)
            if seed==1:snapshots[mode]=frames
            if mode=='multiscale':
                ref=base.copy()
                for _ in range(100):ref=step(ref)
                for b in (2,4,8):
                    cstep,*_=make_step(N//b,b,mode);c=avg(base,b)
                    for _ in range(100):c=cstep(c)
                    target=avg(ref,b)
                    coarse.append(dict(seed=seed,block=b,error=rms(c-target)/target.std(),persistence_baseline=rms(avg(base,b)-target)/target.std()))
    results=dict(parameters=dict(N=N,DT=DT,STEPS=STEPS,A=A,B=B,S=S,MODES=MODES),runs=records,coarse_graining=coarse,quarter_turn_equivariance=rotation)
    (OUT/'circumpunct_master_results.json').write_text(json.dumps(results,indent=2));print('coarse',coarse,flush=True)
    fig,ax=plt.subplots(3,5,figsize=(12,7.5),layout='constrained')
    for i,(mode,frames) in enumerate(snapshots.items()):
        for j,u in enumerate(frames):
            im=ax[i,j].imshow(u+1,vmin=.1,vmax=1.9,cmap='viridis',origin='lower');ax[i,j].set_xticks([]);ax[i,j].set_yticks([])
            if i==0:ax[i,j].set_title(f't = {[0,100,200,300,400][j]}')
            if j==0:ax[i,j].set_ylabel(mode)
    fig.colorbar(im,ax=ax,label='Density (1 + u)',shrink=.8);fig.suptitle('Conservative collective integration: one seed, three models');fig.savefig(OUT/'circumpunct_master_test.png',dpi=155)
if __name__=='__main__':main()
