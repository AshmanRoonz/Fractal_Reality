"""Experiment 27: collective scalar bond stiffness, static linear response.
Units a=c=K=g=1. Open (zero Dirichlet) outer boundary. A Gaussian source
models a fixed, normalized gradient-energy concentration, not a rest mass.
No Poisson gravity is input: invert Hessian of bond gradient energy.
"""
import json
from pathlib import Path
import numpy as np
from scipy.fft import dstn, idstn
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).resolve().parent

def response(n, mu, k=1., sigma=1.5):
    x=np.arange(n)-n//2
    r2=x[:,None,None]**2+x[None,:,None]**2+x[None,None,:]**2
    q=np.exp(-r2/(2*sigma**2)); q/=q.sum()
    eig=4*np.sin(np.pi*np.arange(1,n+1)/(2*(n+1)))**2
    denom=mu**2+k*(eig[:,None,None]+eig[None,:,None]+eig[None,None,:])
    u=idstn(-dstn(q,type=1,norm='ortho')/denom,type=1,norm='ortho')
    c=n//2; r=np.arange(1,c,dtype=float)
    # positive potential magnitude and inward unit scalar charge force magnitude
    v=-u[c+1:-1,c,c]; f=-np.gradient(v)
    mask=(r>=7)&(r<=20)
    slope=float(np.polyfit(np.log(r[mask]),np.log(f[mask]),1)[0])
    theory=(1+mu*r)*np.exp(-mu*r)/(4*np.pi*r**2)
    rel=float(np.mean(abs(f[mask]/theory[mask]-1)))
    # discrete divergence (outward grad u) through cube around center
    flux=[]
    for h in [5,10,15,20]:
        if h+1>=c: continue
        # symmetry: 6 identical faces
        face=np.s_[c-h:c+h+1,c-h:c+h+1]
        total=6*np.sum(u[c+h+1][face]-u[c+h][face])
        enclosed=q[c-h:c+h+1,c-h:c+h+1,c-h:c+h+1].sum()
        flux.append(dict(halfwidth=h,flux=float(total),source=float(enclosed)))
    return dict(n=n,mu=mu,k=k,r=r.tolist(),potential=v.tolist(),force=f.tolist(),force_log_slope=slope,mean_relative_force_error=rel,flux=flux)

def charge_test():
    # Normalized standing wave on periodic graph, averaged over one cycle.
    n=256; x=np.arange(n); Om=1.; results=[]
    for mode in [0,1,4,16,32,64,128]:
        k=2*np.pi*mode/n; lam=4*np.sin(k/2)**2; omega=np.sqrt(Om**2+lam)
        v=np.cos(k*x); v/=np.linalg.norm(v); A=np.sqrt(2)/omega
        theta=np.linspace(0,2*np.pi,256,endpoint=False)
        phi=A*np.cos(theta)[:,None]*v; vel=-A*omega*np.sin(theta)[:,None]*v
        Q=.5*np.sum((np.roll(phi,-1,axis=1)-phi)**2,axis=1)
        E=.5*np.sum(vel**2+Om**2*phi**2,axis=1)+Q
        results.append(dict(mode=mode,k=float(k),energy=float(E.mean()),charge=float(Q.mean()),expected=float(lam/(2*(Om**2+lam))),energy_error=float(max(abs(E-1)))))
    return results

def main():
    data=[response(n,0.) for n in [65,97,129]]+[response(129,m) for m in [.1,.2,.4]]
    # no coupling control gives u=-q/mu², strictly local
    x=np.arange(-64,65); local=np.exp(-x*x/(2*1.5**2)); local/=local[64]
    results=dict(static=data,charge=charge_test(),local_control=dict(r=x[65:].tolist(),normalized=local[65:].tolist()))
    (OUT/'circumpunct_recursive_relations_results.json').write_text(json.dumps(results,indent=2))
    fig,ax=plt.subplots(1,2,figsize=(11,4.6))
    for d in data[2:]:
        r=np.array(d['r']); f=np.array(d['force']); ax[0].loglog(r[3:30],f[3:30],label=f"restoring gap μ={d['mu']}")
    r=np.arange(4,31); ax[0].loglog(r,1/(4*np.pi*r**2),'k--',label='inverse square'); ax[0].set(xlabel='Distance (lattice units)',ylabel='Force per unit scalar charge',title='Collective relationship response');ax[0].legend(fontsize=8)
    c=results['charge']; ax[1].plot([v['k'] for v in c],[v['charge'] for v in c],'o-',label='Measured charge / energy');ax[1].axhline(1,linestyle='--',color='k',label='Energy-proportional target');ax[1].set(xlabel='Wave number (lattice units)',ylabel='Source charge / energy',title='Universal coupling test');ax[1].legend(fontsize=8);fig.tight_layout();fig.savefig(OUT/'circumpunct_recursive_relations.png',dpi=180);plt.close(fig)
    for d in data: print(d['n'],d['mu'],d['force_log_slope'],d['mean_relative_force_error'],d['flux'])
    print(results['charge'])
if __name__=='__main__':main()
