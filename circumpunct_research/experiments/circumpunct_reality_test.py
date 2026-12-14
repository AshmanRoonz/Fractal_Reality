"""Exploratory pattern formation, not a physical law. Requires numpy, scipy, matplotlib."""
import numpy as np
from scipy.ndimage import maximum_filter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
import json
OUT=Path(__file__).resolve().parent
N=96; F=.074; K=.062; DU=1.6; DV=.4; DT=.12; STEPS=4800
A=F+K
V0=(F+np.sqrt(F*F-4*F*A*A))/(2*A); U0=A/V0

def nbr(x): return np.roll(x,1,0)+np.roll(x,-1,0)+np.roll(x,1,1)+np.roll(x,-1,1)
def lap(x): return nbr(x)-4*x
def conv(x): return .6*x+.1*nbr(x)
def run(seed,mode='feedback'):
    rng=np.random.default_rng(seed)
    u=U0+.002*rng.standard_normal((N,N)); v=V0+.002*rng.standard_normal((N,N))
    frames=[v.copy()]; history=[]; earlier=None; min_u=u.min(); min_v=v.min()
    for t in range(1,STEPS+1):
        if mode=='linear': r=u*V0**2; loss=r
        elif mode=='nonlocal': r=conv(u)*v*v; loss=conv(v*v)*u
        else: r=u*v*v; loss=r
        du=DU*lap(u)+F*(1-u)-loss
        dv=(DU if mode=='equal_diffusion' else DV)*lap(v)+r-A*v
        u+=DT*du; v+=DT*dv
        min_u=min(min_u,u.min()); min_v=min(min_v,v.min())
        if t in (1200,2400,3600,4800): frames.append(v.copy())
        if t==3600: earlier=v.copy()
        if t%400==0: history.append([t*DT,float(v.std())])
    mask=v>V0+.08
    peaks=(v==maximum_filter(v,size=5,mode='wrap')) & mask
    ps=np.abs(np.fft.fft2(v-v.mean()))**2
    freq=np.fft.fftfreq(N)*N
    rr=np.rint(np.hypot(freq[:,None],freq[None,:])).astype(int)
    radial=np.bincount(rr.ravel(),weights=ps.ravel())/np.maximum(1,np.bincount(rr.ravel()))
    peak_k=int(np.argmax(radial[1:N//2])+1)
    corr=float(np.corrcoef(earlier.ravel(),v.ravel())[0,1]) if v.std()>1e-8 and earlier.std()>1e-8 else None
    result=dict(seed=seed,mode=mode,std=float(v.std()),centers=int(peaks.sum()),occupied=float(mask.mean()),correlation=corr,wavelength=float(N/peak_k) if v.std()>1e-8 else None,min_u=float(min_u),min_v=float(min_v),history=history)
    return result,frames,v

def main():
    data=[]; plots={}
    for mode in ('feedback','nonlocal','equal_diffusion','linear'):
        for seed in (1,2,3):
            res,frames,v=run(seed,mode); data.append(res)
            print({k:res[k] for k in res if k!='history'},flush=True)
            if seed==1: plots[mode]=(frames,v)
    (OUT/'circumpunct_reality_results.json').write_text(json.dumps(dict(parameters=dict(N=N,F=F,K=K,DU=DU,DV=DV,DT=DT,steps=STEPS,u0=U0,v0=V0),runs=data),indent=2))
    fig,ax=plt.subplots(2,4,figsize=(12,6.3),layout='constrained')
    for j,(mode,(frames,v)) in enumerate(plots.items()):
        im=ax[1,j].imshow(v,vmin=0,vmax=.6,cmap='viridis');ax[1,j].set_title(mode.replace('_',' ').title());ax[1,j].axis('off')
    for j,idx in enumerate((0,1,2,4)):
        ax[0,j].imshow(plots['feedback'][0][idx],vmin=0,vmax=.6,cmap='viridis');ax[0,j].set_title(f't = {[0,144,288,432,576][idx]}');ax[0,j].axis('off')
    fig.colorbar(im,ax=ax,shrink=.8,label='Constituent field v')
    fig.suptitle('Spontaneous pattern formation from a noisy uniform field\nTop: local feedback over time | Bottom: final comparisons (seed 1)')
    fig.savefig(OUT/'circumpunct_reality_test.png',dpi=160)
if __name__=='__main__':main()
