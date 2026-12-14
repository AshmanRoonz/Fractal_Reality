"""Coordinate-free adaptive graph, canonical Hamiltonian. Requires numpy/scipy."""
import numpy as np, json
from scipy.special import softmax
from scipy.linalg import eigh
from scipy.sparse.csgraph import shortest_path
from pathlib import Path

def diagnostics(n,i,j,w):
    A=np.zeros((n,n)); A[i,j]=w; A[j,i]=w
    deg=A.sum(1); L=np.diag(deg)-A
    inv=1/np.sqrt(deg); Ln=inv[:,None]*L*inv[None,:]
    ev,U=eigh(Ln); order=np.argsort(U[:,1]*inv)
    cut=[]
    for s in range(1,n):
        group=order[:s]; other=order[s:]
        cut.append(A[np.ix_(group,other)].sum()/min(deg[group].sum(),deg[other].sum()))
    eff=np.mean(deg**2/(A*A).sum(1))
    ts=np.geomspace(.1,10,61); ex=np.exp(-ts[:,None]*ev); ds=2*ts*(ex@ev)/ex.sum(1)
    rank=[]
    for k in (2,4,6):
        top=np.argsort(A,axis=1)[:,-k:]; B=np.zeros_like(A,dtype=bool); B[np.arange(n)[:,None],top]=True; B|=B.T
        dist=shortest_path(B.astype(float),directed=False,unweighted=True)
        v2=np.mean((dist<=2).sum(1)); v4=np.mean((dist<=4).sum(1))
        rank.append(dict(k=k,growth_2_4=float(np.log2(v4/v2)),mean_degree=float(B.sum(1).mean()),reachable_fraction=float(np.isfinite(dist).mean())))
    return dict(gap=float(ev[1]),sweep_conductance=float(min(cut)),effective_neighbors=float(eff),max_weight_over_mean=float(w.max()/w.mean()),spectral_dimension=[float(ds[k]) for k in [0,15,30,45,60]],threshold_diagnostics=rank)

def run(n,seed,tau,feedback=True,dt=.025,T=30,channels=3):
    rng=np.random.default_rng(seed); i,j=np.triu_indices(n,1); E=len(i); W=2*n; w0=W/E; M=w0
    x=rng.normal(size=(n,channels)); x-=x.mean(0); x/=np.sqrt(channels); p=np.zeros_like(x)
    q=rng.normal(0,.1,size=E); q-=q.mean(); P=np.zeros_like(q)
    def evaluate(x,q):
        w=W*softmax(q); diff=x[i]-x[j]; s=.5*np.sum(diff*diff,axis=1)
        fx=np.zeros_like(x); force=w[:,None]*diff
        for d in range(channels):
            fx[:,d]=np.bincount(j,weights=force[:,d],minlength=n)-np.bincount(i,weights=force[:,d],minlength=n)
        logratio=q-np.log(np.exp(q-q.max()).mean())-q.max()
        a=s+tau*(logratio+1)
        fq=-w*(a-np.dot(w,a)/W) if feedback else np.zeros_like(q)
        pot=np.dot(w,s+tau*logratio)
        return fx,fq,pot,w
    fx,fq,pot,w=evaluate(x,q); initial=diagnostics(n,i,j,w); H0=pot; drift=0; times=[]
    for step in range(round(T/dt)):
        p+=.5*dt*fx; P+=.5*dt*fq
        x+=dt*p; q+=dt*P/M
        fx,fq,pot,w=evaluate(x,q)
        p+=.5*dt*fx; P+=.5*dt*fq
        H=pot+.5*np.sum(p*p)+.5*np.sum(P*P)/M
        drift=max(drift,abs(H-H0)/H0)
        if (step+1)%round(5/dt)==0:
            times.append(dict(time=(step+1)*dt,field_energy=float(.5*np.sum(p*p)+.5*np.dot(w,np.sum((x[i]-x[j])**2,axis=1))),relationship_kinetic=float(.5*np.sum(P*P)/M),effective_neighbors=float(np.mean(np.bincount(np.r_[i,j],weights=np.r_[w,w])**2/np.bincount(np.r_[i,j],weights=np.r_[w*w,w*w])))))
    return dict(n=n,seed=seed,tau=tau,feedback=feedback,channels=channels,dt=dt,initial=initial,final=diagnostics(n,i,j,w),max_relative_energy_drift=float(drift),weight_budget_error=float(abs(w.sum()-W)),times=times)

if __name__=='__main__':
    rows=[]
    for n in (24,48,96):
        for seed in (1,2,3):
            for tau,fb in ((.05,True),(.3,True),(1.,True),(.3,False)):
                rows.append(run(n,seed,tau,fb))
    fine=run(48,1,.3,True,dt=.0125)
    # Check dependence on assumed number of field channels.
    controls=[run(48,s,.3,True,channels=c) for c in (1,2,4) for s in (1,2,3)]
    out=dict(runs=rows,step_refinement=fine,channel_controls=controls,diffusion_times=[.1,.316227766,1,3.16227766,10])
    Path(__file__).with_name('circumpunct_field_network_results.json').write_text(json.dumps(out,indent=2))
    for n in (24,48,96):
        for tau,fb in ((.05,True),(.3,True),(1.,True),(.3,False)):
            rs=[r for r in rows if r['n']==n and r['tau']==tau and r['feedback']==fb]
            print(n,tau,fb,'eff/gap/cut',*[round(np.mean([r['final'][k] for r in rs]),5) for k in ('effective_neighbors','gap','sweep_conductance')],'d',np.round(np.mean([r['final']['spectral_dimension'] for r in rs],axis=0),3),'maxdrift',max(r['max_relative_energy_drift'] for r in rs),flush=True)
    print('refinement',fine['max_relative_energy_drift'],fine['final']['effective_neighbors'])
