"""Experiment 70: toy active oscillator models, no consciousness claims.
Run: python circumpunct_center_cause_70.py
"""
import numpy as np, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
N=64; T=100.; K=1.; GAMMA=.8; MASS=4.; DRAG=1.; EVENT=40.; RETURN=50.
MODES=['distributed','fixed','reciprocal']
EVENTS=['none','translate_streams','replace_streams','gap_replace','shift_center']

def simulate(mode,event,seed=70,dt=.04,symmetric=False):
    rng=np.random.default_rng(seed)
    c0=rng.uniform(-5,5,(N,2)); theta=rng.uniform(0,2*np.pi,N)
    r=np.stack([np.cos(theta),np.sin(theta)],axis=-1); tangent=r[:,::-1]*[-1,1]
    x=c0[:,None,:]+np.stack([r,-r],axis=1); v=np.stack([tangent,-tangent],axis=1)
    if not symmetric: x+=rng.normal(0,.35,x.shape); v+=rng.normal(0,.35,v.shape)
    c=c0.copy(); u=np.zeros_like(c)
    y=np.concatenate([x,v,c[:,None],u[:,None]],axis=1)
    shift=np.array([2.,-1.]); replacement=c0[:,None,:]+shift+rng.normal(0,1,(N,2,2)); newv=rng.normal(0,.7,(N,2,2))
    def f(y,active):
        x,v,c,u=y[:,:2],y[:,2:4],y[:,4],y[:,5]
        d=np.zeros_like(y)
        if active:
            if mode=='distributed': force=-K/2*(x-x[:,::-1])
            else: force=-K*(x-c[:,None])
            d[:,:2]=v
            d[:,2:4]=force+(1-np.sum(v*v,axis=-1,keepdims=True))*v-GAMMA*v.sum(axis=1,keepdims=True)
        if mode=='reciprocal':
            d[:,4]=u
            d[:,5]=-DRAG*u/MASS
            if active: d[:,5]+= -force.sum(axis=1)/MASS
        return d
    ts=[]; ys=[]; stride=round(.2/dt)
    for step in range(round(T/dt)+1):
        t=step*dt
        if step==round(EVENT/dt):
            if event=='translate_streams': y[:,:2]+=shift
            if event=='replace_streams': y[:,:2]=replacement; y[:,2:4]=newv
            if event=='shift_center' and mode!='distributed': y[:,4]+=shift
        if event=='gap_replace' and step==round(RETURN/dt): y[:,:2]=replacement; y[:,2:4]=newv
        active=not(event=='gap_replace' and EVENT<=t<RETURN)
        if step%stride==0:
            z=y.copy();
            if mode=='distributed': z[:,4]=z[:,:2].mean(axis=1); z[:,5]=z[:,2:4].mean(axis=1)
            if not active:
                z[:,:4]=np.nan
                if mode=='distributed': z[:,4:]=np.nan
            ts.append(t); ys.append(z)
        if step==round(T/dt): break
        a=f(y,active); b=f(y+dt*a/2,active); c_=f(y+dt*b/2,active); d=f(y+dt*c_,active); y+=dt*(a+2*b+2*c_+d)/6
    t=np.array(ts); z=np.array(ys); x=z[:,:,:2]; v=z[:,:,2:4]; c=z[:,:,4]; cv=z[:,:,5]; mid=x.mean(axis=2); rel=(x[:,:,0]-x[:,:,1])/2; rv=(v[:,:,0]-v[:,:,1])/2
    r=np.linalg.norm(rel,axis=-1); speed=np.linalg.norm(rv,axis=-1); circ=np.abs(rel[:,:,0]*rv[:,:,1]-rel[:,:,1]*rv[:,:,0])/(r*speed+1e-15)
    before=(t>=30)&(t<40); late=t>=90
    orig=c[before].mean(axis=0); end=c[late].mean(axis=0); disp=np.linalg.norm(end-orig,axis=-1)
    miderr=np.linalg.norm(mid[late]-c[late],axis=-1).mean(axis=0)
    late_r=r[late].mean(axis=0); late_circ=circ[late].mean(axis=0); late_speed=np.linalg.norm(cv[late],axis=-1).mean(axis=0)
    stable=(abs(late_r-1)<.1)&(late_circ>.95)&(miderr<.1)&(late_speed<.01)
    retained=disp<.1
    def med(a): return float(np.median(a))
    out=dict(mode=mode,event=event,seed=seed,dt=dt,n=N,organized=int(stable.sum()),location_retained=int(retained.sum()),both=int((stable&retained).sum()),median_displacement=med(disp),median_radius=med(late_r),median_center_speed=med(late_speed),median_alignment_error=med(miderr),median_circularity=med(late_circ),center_observable_during_gap=mode!='distributed' if event=='gap_replace' else None)
    return out,(t,x,c,mid)

def main():
    results={}; traces={}
    for mode in MODES:
        for event in EVENTS:
            if mode=='distributed' and event=='shift_center': continue
            key=f'{mode}:{event}'; results[key],traces[key]=simulate(mode,event)
    for mode in MODES:
        for event in ['translate_streams','gap_replace']:
            key=f'{mode}:{event}'; results[key+':fine'],_=simulate(mode,event,dt=.02); results[key+':replication'],_=simulate(mode,event,seed=170)
    sym={m:simulate(m,'none',symmetric=True)[1] for m in MODES}
    equivalence={m:float(np.max(abs(sym[m][1]-sym['distributed'][1]))) for m in MODES}
    output={'parameters':dict(N=N,T=T,K=K,gamma=GAMMA,center_mass=MASS,center_drag=DRAG,event_time=EVENT,return_time=RETURN,location_retention_threshold=.1,organization_criterion='late radius within .1 of 1, circularity >.95, midpoint-center error <.1, mean center speed <.01'), 'results':results,'symmetric_stream_trajectory_max_difference':equivalence}
    (OUT/'circumpunct_center_cause_70_results.json').write_text(json.dumps(output,indent=2))
    fig,ax=plt.subplots(2,2,figsize=(11,8),layout='constrained'); fig.suptitle('Experiment 70 | Center-first vs organization-first toy models')
    for j,event in enumerate(['translate_streams','gap_replace']):
        for mode in MODES:
            t,x,c,mid=traces[f'{mode}:{event}']; orig=c[(t>=30)&(t<40)].mean(axis=0); d=np.linalg.norm(c-orig,axis=-1); ax[0,j].plot(t,np.median(d,axis=1),label=mode)
        ax[0,j].axvline(EVENT,ls='--',color='gray');
        if j==1: ax[0,j].axvspan(EVENT,RETURN,alpha=.12,color='gray',label='streams absent')
        ax[0,j].set(title=event.replace('_',' '),xlabel='Time',ylabel='Median center displacement'); ax[0,j].legend()
    events=EVENTS[:-1]; xx=np.arange(len(events)); w=.24
    for i,mode in enumerate(MODES):
        ax[1,0].bar(xx+(i-1)*w,[results[f'{mode}:{e}']['organized']/N*100 for e in events],w,label=mode)
        ax[1,1].bar(xx+(i-1)*w,[results[f'{mode}:{e}']['location_retained']/N*100 for e in events],w,label=mode)
    for a,title in zip(ax[1],['Organized at late times','Original center location retained']): a.set_xticks(xx,['None','Translate','Replace','Gap + replace']); a.set(ylabel='% of trials',ylim=(0,105),title=title); a.legend(fontsize=8)
    fig.savefig(OUT/'circumpunct_center_cause_70.png',dpi=150); plt.close(fig)
    print('equivalence',equivalence)
    for key,r in results.items(): print(key,r['organized'],r['location_retained'],round(r['median_displacement'],4),round(r['median_center_speed'],4),round(r['median_alignment_error'],4))
if __name__=='__main__': main()
