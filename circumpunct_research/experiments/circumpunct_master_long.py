"""Longer run of the multiscale model; tests nonlinear coarse-graining."""
from circumpunct_master_test import *

def main():
    step,k2,K=make_step(N,1.,'multiscale'); runs=[]; coarse=[]; frames=[]
    for seed in (1,2,3):
        u=.01*np.random.default_rng(seed).standard_normal((N,N));u-=u.mean();initial=u.mean(); hist=[]
        for t in range(6001):
            if t in (0,1000,2000,4000,5000,6000):
                rec=info(u,k2,K,'multiscale');rec['time']=t*DT;hist.append(rec)
                if seed==1:frames.append(u.copy())
            if t==5000:base=u.copy()
            if t<6000:u=step(u)
        runs.append(dict(seed=seed,history=hist,mass_error=float(abs(u.mean()-initial))))
        ref=base.copy()
        for _ in range(100):ref=step(ref)
        for b in (2,4,8):
            cstep,*_=make_step(N//b,b,'multiscale');c=avg(base,b)
            for _ in range(100):c=cstep(c)
            target=avg(ref,b);coarse.append(dict(seed=seed,block=b,error=rms(c-target)/target.std(),persistence_baseline=rms(avg(base,b)-target)/target.std()))
        print(seed,[(x['time'],x['std'],x['wavelength'],x['peaks']) for x in hist],flush=True)
    print(coarse,flush=True)
    (OUT/'circumpunct_master_long_results.json').write_text(json.dumps(dict(runs=runs,coarse_graining=coarse),indent=2))
    fig,ax=plt.subplots(2,3,figsize=(9,6.5),layout='constrained')
    for a,u,t in zip(ax.ravel(),frames,[0,400,800,1600,2000,2400]):
        im=a.imshow(u+1,vmin=.1,vmax=1.9,cmap='viridis');a.set_title(f't = {t}');a.set_xticks([]);a.set_yticks([])
    fig.colorbar(im,ax=ax,label='Density (1 + u)',shrink=.8);fig.suptitle('Multiscale convergence: extended run, seed 1');fig.savefig(OUT/'circumpunct_master_long.png',dpi=150)
if __name__=='__main__':main()
