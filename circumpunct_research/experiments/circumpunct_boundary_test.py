import numpy as np, json, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
from circumpunct_spatial_test import groups
OUT=Path(__file__).parent
MODES=['open','adaptive','uniform','shuffled','frozen']
N=40; G=.20; REP=.8; A=.65; FLOOR=.15; TAU=.8

def run(seed,mode,dt=.05):
    steps=round(60/dt); shock=steps//2; every=round(1/dt)
    rng=np.random.default_rng(seed); p=(1+.025*rng.normal(size=(N,N)))*np.exp(.12j*rng.normal(size=(N,N))); p/=np.sqrt(np.mean(abs(p)**2))
    mask=rng.random((N,N))<.25; phase=rng.uniform(-np.pi,np.pi,(N,N)); perm=np.random.default_rng(10000+seed).permutation(N*N)
    k=2*np.pi*np.fft.fftfreq(N); k2=4*(np.sin(k[:,None]/2)**2+np.sin(k[None,:]/2)**2); inv=np.divide(1,k2,out=np.zeros_like(k2),where=k2>0)
    mem=np.zeros((2,N,N),complex); B=np.zeros((2,N,N)); histories=[]; old=[]; snaps={}; err=0
    def actual():
        if mode=='open': return np.ones_like(B)
        if mode=='uniform': return np.broadcast_to(1-B.mean(),B.shape)
        if mode=='shuffled': return 1-B.reshape(2,-1)[:,perm].reshape(B.shape)
        return 1-B
    for t in range(steps+1):
        if t==shock: p*=np.exp(1j*mask*phase)
        r=abs(p)**2; z=p/np.maximum(abs(p),1e-12); P=actual()
        if t%every==0:
            gs=groups(r); gm=np.logical_or.reduce(gs) if gs else np.zeros_like(r,dtype=bool); gl=np.zeros_like(r,dtype=int)
            for j,m in enumerate(gs,1): gl[m]=j
            def persist(prev):
                return np.mean([max([np.sum(m&q)/np.sum(m|q) for q in prev],default=0)>=.5 for m in gs]) if gs else 0.
            per1=persist(old[-1]) if old else 0.; per5=persist(old[-5]) if len(old)>=5 else 0.
            old.append(gs); old=old[-5:]
            edges=[]; inner=[]; pin=[]; pout=[]
            for a in (0,1):
                nxt=np.roll(gl,-1,a); edge=(gl!=nxt)&((gl>0)|(nxt>0)); inside=(gl==nxt)&(gl>0)
                j=np.abs(P[a]*np.imag(p.conj()*np.roll(p,-1,a)))
                edges.extend(j[edge]); inner.extend(j[inside]); pout.extend(P[a][edge]); pin.extend(P[a][inside])
            mean=lambda x:float(np.mean(x)) if len(x) else float('nan')
            histories.append([t*dt,float(r.std()),len(gs),float(r[gm].sum()/r.sum()),float(np.average([abs(z[m].mean()) for m in gs],weights=[m.sum() for m in gs])) if gs else 0.,per1,per5,float(P.mean()),mean(pin),mean(pout),mean(inner),mean(edges)])
            if t in (0,shock-every,steps): snaps[str(t)]=(r.copy(),P.mean(0).copy())
        if t==steps: break
        torque=np.zeros_like(r)
        for a in (0,1):
            c=np.roll(z,-1,a)*z.conj(); mem[a]+=(dt/2)*(c-mem[a]); edge=abs(mem[a])**2*c.imag; torque+=edge-np.roll(edge,1,a)
            contrast=np.abs(np.log(r+.15)-np.log(np.roll(r,-1,a)+.15)); target=(1-FLOOR)*(contrast/(contrast+.5))*(.5+.5*(1-abs(mem[a])**2))
            if not(mode=='frozen' and t>=shock): B[a]+=(dt/TAU)*(target-B[a])
        P=actual(); phi=-G*np.fft.ifft2(np.fft.fft2(r-1)*inv).real
        p*=np.exp(-1j*dt*(REP*(r-1)+phi-A*torque/4))
        sweep=[(0,0),(1,0),(0,1),(1,1)]
        if t%2:sweep=sweep[::-1]
        for a,shift in sweep:
            v=np.roll(p,-shift,axis=a).swapaxes(0,a).copy(); q=np.roll(P[a],-shift,axis=a).swapaxes(0,a)[::2]; x=v[::2].copy(); y=v[1::2].copy(); mid=(x+y)/2; dif=(x-y)/2*np.exp(-1j*dt*q); v[::2]=mid+dif; v[1::2]=mid-dif; p=np.roll(v.swapaxes(0,a),shift,axis=a)
        err=max(err,abs(np.mean(abs(p)**2)-1))
    h=np.array(histories); tail=np.nanmean(h[h[:,0]>=48,1:],axis=0); pre=np.nanmean(h[(h[:,0]>=18)&(h[:,0]<30),1:],axis=0)
    return dict(seed=seed,mode=mode,dt=dt,history=h.tolist(),pre=pre.tolist(),tail=tail.tolist(),norm_error=err),snaps

if __name__=='__main__':
    import sys
    seeds=range(int(sys.argv[1]) if len(sys.argv)>1 else 6); runs=[]; pics={}
    for seed in seeds:
        for mode in MODES:
            r,s=run(seed,mode); runs.append(r)
            if seed==0:pics[mode]=s
            print(seed,mode,np.round(r['tail'],3),flush=True)
    names=['density_std','groups','mass_fraction','coherence','persistence_1','persistence_5','mean_permeability','internal_permeability','boundary_permeability','internal_abs_flux','boundary_abs_flux']
    summary={m:dict(zip(names,np.nanmean([r['tail'] for r in runs if r['mode']==m],axis=0).tolist())) for m in MODES}
    checks=[run(0,m,.025)[0] for m in ['open','adaptive','uniform']]
    data=dict(parameters=dict(N=N,G=G,repulsion=REP,A=A,floor=FLOOR,tau=TAU),metrics=names,summary=summary,runs=runs,half_dt=checks)
    def clean(o):
        if isinstance(o,float) and not np.isfinite(o): return None
        if isinstance(o,list): return [clean(x) for x in o]
        if isinstance(o,dict): return {k:clean(v) for k,v in o.items()}
        return o
    (OUT/'circumpunct_boundary_results.json').write_text(json.dumps(clean(data),indent=2,allow_nan=False))
    fig,axs=plt.subplots(2,len(MODES),figsize=(14,6),constrained_layout=True); vmax=max(np.percentile(pics[m]['1200'][0],98) for m in MODES)
    for i,m in enumerate(MODES):
        r,p=pics[m]['1200']; im=axs[0,i].imshow(r,vmin=0,vmax=vmax,cmap='viridis'); ip=axs[1,i].imshow(p,vmin=FLOOR,vmax=1,cmap='magma'); axs[0,i].set_title(m)
        for ax in axs[:,i]: ax.set_xticks([]);ax.set_yticks([])
    fig.colorbar(im,ax=axs[0,:],label='Density');fig.colorbar(ip,ax=axs[1,:],label='Mean outgoing permeability');fig.suptitle('Experiment 13: final field and permeability (seed 0)');fig.savefig(OUT/'circumpunct_boundary_test.png',dpi=150)
