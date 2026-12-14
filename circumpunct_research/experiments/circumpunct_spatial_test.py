import numpy as np
from scipy.ndimage import label
import json, matplotlib.pyplot as plt
from pathlib import Path
OUT=Path(__file__).parent
N=48; DT=.04; STEPS=1500; SHOCK=750; EVERY=25; G=.20; B=.8; A=.65; H=.6
ks=2*np.pi*np.fft.fftfreq(N); k2=ks[:,None]**2+ks[None,:]**2
inv=np.zeros_like(k2); inv[k2>0]=1/k2[k2>0]
kin=np.exp(-.5j*DT*k2)
def groups(r):
    lab,n=label(r>1.45,structure=np.array([[0,1,0],[1,1,1],[0,1,0]])); parent=list(range(n+1))
    def root(i):
        while parent[i]!=i: i=parent[i]
        return i
    for a,b in zip(np.r_[lab[0,:],lab[:,0]],np.r_[lab[-1,:],lab[:,-1]]):
        if a and b: parent[root(a)]=root(b)
    lut=np.array([root(i) for i in range(n+1)]); lab=lut[lab]; counts=np.bincount(lab.ravel(),minlength=n+1); valid=np.where(counts>=8)[0]; valid=valid[valid!=0]
    return [lab==i for i in valid]
def group_feedback(p,gs):
    vals=np.array([p[m].mean() for m in gs]); out=np.zeros(p.shape)
    if len(gs)<2: return out,0.,0.
    unit=vals/np.maximum(abs(vals),1e-12); coh=float(np.mean(abs(vals))); between=float(abs(unit.mean()))
    for i,m in enumerate(gs): out[m]=H*np.imag(np.mean(np.delete(unit,i))*np.conj(unit[i]))
    return out,coh,between
def rms(x): return np.sqrt(np.mean(x*x))
def run(seed,mode):
    rng=np.random.default_rng(seed); amp=1+.025*rng.standard_normal((N,N)); p=amp*np.exp(.12j*rng.standard_normal((N,N))); p=p/np.sqrt(np.mean(abs(p)**2)); memory=np.zeros((2,N,N),complex); gs=[]; last=None; hist=[]; snaps={}; maxerr=0.
    shockmask=rng.random((N,N))<.25; shockphase=rng.uniform(-np.pi,np.pi,(N,N)); prev_masks=[]
    for t in range(STEPS+1):
        if t==SHOCK: p*=np.exp(1j*shockphase*shockmask)
        r=abs(p)**2; z=p/np.maximum(abs(p),1e-12)
        if t%EVERY==0:
            gs=groups(r); mask=np.logical_or.reduce(gs) if gs else np.zeros_like(r,dtype=bool)
            # mass-weighted within-component spatial phase coherence, identity tracking by max Jaccard
            within=np.average([abs(z[m].mean()) for m in gs],weights=[m.sum() for m in gs]) if gs else 0.
            overlaps=[max((np.sum(m&old)/np.sum(m|old) for old in prev_masks),default=0.) for m in gs]
            persistent=float(np.mean(np.array(overlaps)>=.5)) if gs else 0.
            _,_,between=group_feedback(z,gs)
            hist.append([t*DT,float(r.std()),len(gs),float(r[mask].sum()/r.sum()),float(within),between,persistent,float(np.mean(abs(memory)))])
            prev_masks=gs
            if t in [0,SHOCK-EVERY,SHOCK,STEPS]: snaps[str(t)]=r.copy()
        if t==STEPS: break
        phi=-(0 if mode=='no_gravity' else G)*np.fft.ifft2(np.fft.fft2(r-1)*inv).real
        torque=np.zeros_like(r)
        for axis in (0,1):
            c=np.roll(z,-1,axis)*z.conj(); memory[axis]+=(DT/2)*(c-memory[axis]); w=abs(memory[axis])**2 if mode!='fixed' else 1.
            edge=w*c.imag; torque+=edge-np.roll(edge,1,axis)
        torque*=A/4
        if mode in ('wave','no_gravity'): torque*=0
        extra,_,_=group_feedback(z,gs)
        if mode=='recursive': torque+=extra
        if mode=='flat':
            flat=H*np.imag(z.mean()*z.conj()); mag=rms(flat)
            if mag>1e-12: torque+=flat*(rms(extra)/mag)
        # real potential, norm-preserving potential step and Fourier kinetic step
        p*=np.exp(-1j*DT*(B*(r-1)+phi-torque)); p=np.fft.ifft2(np.fft.fft2(p)*kin)
        maxerr=max(maxerr,abs(np.mean(abs(p)**2)-1))
    arr=np.array(hist); tail=arr[arr[:,0]>=48]; pre=arr[(arr[:,0]>=18)&(arr[:,0]<30)]
    return {'seed':seed,'mode':mode,'max_norm_error':maxerr,'history':hist,'pre':pre[:,1:].mean(0).tolist(),'tail':tail[:,1:].mean(0).tolist()},snaps
if __name__=='__main__':
    import sys
    modes=['no_gravity','wave','fixed','adaptive','recursive','flat']; seeds=range(int(sys.argv[1]) if len(sys.argv)>1 else 6); results=[]; pics={}
    for s in seeds:
        for m in modes:
            r,p=run(s,m); results.append(r)
            if s==0:pics[m]=p
            print(s,m,np.round(r['tail'],3),flush=True)
    names=['density_std','groups','group_mass_fraction','internal_coherence','between_phase_order','persistent_fraction','mean_memory']
    summary={m:{'mean':np.mean([r['tail'] for r in results if r['mode']==m],0).tolist(),'sd':np.std([r['tail'] for r in results if r['mode']==m],0,ddof=1).tolist()} for m in modes}
    data={'parameters':{'N':N,'dt':DT,'steps':STEPS,'shock':SHOCK,'G':G,'B':B,'A':A,'H':H,'threshold':1.45,'min_group_cells':8,'sample_every':EVERY},'metric_names':names,'summary':summary,'runs':results}
    (OUT/'circumpunct_spatial_results.json').write_text(json.dumps(data,indent=2))
    fig,axs=plt.subplots(2,len(modes),figsize=(18,6),constrained_layout=True)
    vmax=max(np.percentile(pics[m][str(STEPS)],99) for m in modes)
    for i,m in enumerate(modes):
        for j,step in enumerate([SHOCK-EVERY,STEPS]):
            im=axs[j,i].imshow(pics[m][str(step)],vmin=0,vmax=vmax,cmap='viridis'); axs[j,i].set_title(f'{m} | t={step*DT:g}'); axs[j,i].set_xticks([]); axs[j,i].set_yticks([])
    fig.colorbar(im,ax=axs.ravel().tolist(),label='Density (shared scale)',shrink=.85); fig.suptitle('Spatial wave field: before disruption and final state (seed 0)'); fig.savefig(OUT/'circumpunct_spatial_test.png',dpi=150); plt.close(fig)
    fig,axs=plt.subplots(2,2,figsize=(11,7),constrained_layout=True)
    for ax,j in zip(axs.ravel(),[2,3,4,5]):
        for m in modes:
            a=np.array([r['history'] for r in results if r['mode']==m]); ax.plot(a[0,:,0],a[:,:,j+1].mean(0),label=m)
        ax.axvline(SHOCK*DT,linestyle='--',color='gray'); ax.set_title(names[j].replace('_',' ')); ax.set_xlabel('Time'); ax.set_ylim(0,1.02)
    axs[0,0].legend(fontsize=8); fig.savefig(OUT/'circumpunct_spatial_metrics.png',dpi=150)
    # Single-seed time-step sensitivity check at identical physical times.
    DT=.02; STEPS=3000; SHOCK=1500; EVERY=50; kin=np.exp(-.5j*DT*k2)
    check=[run(0,m)[0] for m in ['wave','adaptive','recursive','flat']]
    data['half_timestep_check']={'seed':0,'dt':DT,'runs':check}
    (OUT/'circumpunct_spatial_results.json').write_text(json.dumps(data,indent=2))
