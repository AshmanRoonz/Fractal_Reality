"""Dimensionless radial and conservative aggregation tests; Poisson coupling assumed."""
from pathlib import Path
import json
import numpy as np
from scipy.signal import fftconvolve
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
n=81; h=.3; m=n//2; x=(np.arange(n)-m)*h
r2=x[:,None,None]**2+x[None,:,None]**2+x[None,None,:]**2
rho=np.exp(-r2/(2*.65**2));rho/=rho.sum()*h**3
radial=[];curves=[]
for alpha in (.5,1.,1.5):
    phi=-fftconvolve(rho,np.maximum(r2,(h/2)**2)**(-alpha/2),mode='same')*h**3
    r=x[m+1:];g=-np.gradient(phi[:,m,m],h)[m+1:];flux=4*np.pi*r*r*abs(g);sel=(r>=2.7)&(r<=8.4)
    radial.append(dict(alpha=alpha,acceleration_slope=float(np.polyfit(np.log(r[sel]),np.log(abs(g[sel])),1)[0]),flux_slope=float(np.polyfit(np.log(r[sel]),np.log(flux[sel]),1)[0]),flux_relative_range=float(np.ptp(flux[sel])/np.mean(flux[sel]))));curves.append((alpha,r,flux))
print(radial,flush=True)
def evolve(L,seed,chi=.12):
    n=24;dt=.5;steps=400;a=.6;b=1.;kap=.5;S=16.
    k=2*np.pi*np.fft.fftfreq(n,d=L/n);k2=k[:,None,None]**2+k[None,:,None]**2+k[None,None,:]**2;nonzero=k2>0
    # dphi/dt = Laplacian(a phi+b phi^3-kap Laplacian(phi)-chi inv(-Laplacian)phi)
    rate=chi*nonzero-a*k2-kap*k2*k2
    den=1+dt*((a+S)*k2+kap*k2*k2);num=1+dt*(S*k2+chi*nonzero)
    phi=.03*np.random.default_rng(seed).standard_normal((n,n,n));phi-=phi.mean();initial=phi.mean();hist=[]
    for t in range(steps+1):
        if t in (0,100,200,400):
            p=abs(np.fft.fftn(phi))**2;p[0,0,0]=0;total=p.sum();low=nonzero&(k2<=1.00001*(2*np.pi/L)**2)
            hist.append(dict(time=t*dt,std=float(phi.std()),longest_shell_fraction=float(p[low].sum()/total),spectral_wavelength=float(2*np.pi*total/np.sum(np.sqrt(k2)*p))))
        if t<steps:phi=np.fft.ifftn((num*np.fft.fftn(phi)-dt*k2*b*np.fft.fftn(phi**3))/den).real
    return dict(L=L,seed=seed,chi=chi,linear_max_growth=float(rate.max()),mean_error=float(abs(phi.mean()-initial)),history=hist),phi
runs=[];slices=[]
for L in (16,32,64):
    for seed in (1,2):
        rec,phi=evolve(L,seed);runs.append(rec);print(L,seed,rec['history'][-1],flush=True)
        if seed==1:slices.append((L,phi[:,:,12]))
ctrl,phi=evolve(32,1,0.);runs.append(ctrl);print('control',ctrl['history'][-1],flush=True)
(OUT/'circumpunct_gravity_results.json').write_text(json.dumps(dict(radial=radial,runs=runs),indent=2))
fig,axs=plt.subplots(2,3,figsize=(11,7),layout='constrained')
for alpha,r,flux in curves:axs[0,0].plot(r,flux/(4*np.pi),label=f'alpha={alpha}')
axs[0,0].set(xlim=(2.7,8.4),xlabel='Radius',ylabel='Flux / 4π',title='Outside Gaussian source');axs[0,0].legend()
for L in (16,32,64):
    h=[r['history'] for r in runs if r['L']==L and r['chi']>0];t=[x['time'] for x in h[0]]
    axs[0,1].plot(t,np.mean([[x['std'] for x in j] for j in h],axis=0),label=f'L={L}')
    axs[0,2].plot(t,np.mean([[x['longest_shell_fraction'] for x in j] for j in h],axis=0),label=f'L={L}')
axs[0,1].set(xlabel='Time',ylabel='Field standard deviation',title='Growth of structure');axs[0,1].legend();axs[0,2].set(xlabel='Time',ylabel='Power fraction',title='Longest wavelength shell');axs[0,2].legend()
for ax,(L,sl) in zip(axs[1],slices):
    im=ax.imshow(sl,origin='lower',cmap='coolwarm',extent=(0,L,0,L),vmin=-max(abs(sl.min()),abs(sl.max())),vmax=max(abs(sl.min()),abs(sl.max())));ax.set_title(f'L={L}, final central slice');fig.colorbar(im,ax=ax,shrink=.75)
fig.suptitle('Scale-free convergence: radial flux and collective field organization');fig.savefig(OUT/'circumpunct_gravity_test.png',dpi=150)
