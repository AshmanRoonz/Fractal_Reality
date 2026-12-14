"""Experiment 48: softened Newtonian centers; no wave field. Reproducible pilot.
Units G=M_total=R_initial=1. Bound hierarchy diagnostic uses osculating
unsoftened Kepler elements outside the softening scale; not a stability proof.
"""
import numpy as np, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from itertools import combinations
OUT=Path(__file__).resolve().parent
EPS=.015; DT=.0025; T=30.; SAMPLE=.05; SEEDS=24; N=12

def acc(x,m):
    d=x[:,None,:,:]-x[:,:,None,:]
    r2=np.sum(d*d,axis=-1)+EPS**2
    return np.sum(d*(m[None,None,:]*r2**-1.5)[...,None],axis=2)
def energy(x,v,m):
    d=x[:,None,:,:]-x[:,:,None,:]; r=np.sqrt(np.sum(d*d,axis=-1)+EPS**2)
    i,j=np.triu_indices(len(m),1)
    return .5*np.sum(m[None,:,None]*v*v,axis=(1,2))-np.sum(m[i]*m[j]/r[:,i,j],axis=1)
def initial(Qs):
    m=np.full(N,1/N); xs=[];vs=[]
    for Q in Qs:
        for seed in range(SEEDS):
            rng=np.random.default_rng(4800+seed)
            x=rng.normal(size=(N,3));x=x/np.linalg.norm(x,axis=1)[:,None]*rng.random(N)[:,None]**(1/3);x-=x.mean(0)
            v=rng.normal(size=(N,3));v-=v.mean(0)
            U=energy(x[None],np.zeros_like(v)[None],m)[0]; K=.5*np.sum(m[:,None]*v*v)
            v*=np.sqrt(Q*abs(U)/K);xs.append(x);vs.append(v)
    return np.array(xs),np.array(vs),m

def diagnostic(x,v,m):
    n=len(m); i,j=np.triu_indices(n,1); k=np.arange(n); k=np.broadcast_to(k,(len(i),n)); valid=(k!=i[:,None])&(k!=j[:,None]);
    d=x[:,j]-x[:,i]; dv=v[:,j]-v[:,i]; r=np.linalg.norm(d,axis=-1); mu=m[i]+m[j]
    e=.5*np.sum(dv*dv,axis=-1)-mu/r
    a=np.where(e<0,-mu/(2*np.minimum(e,-1e-30)),np.inf)
    ecc=np.sqrt(np.maximum(0,1+2*e*np.sum(np.cross(d,dv)**2,axis=-1)/mu**2))
    apo=a*(1+ecc); period=2*np.pi*np.sqrt(a**3/mu)
    com=(x[:,i]*m[i,None]+x[:,j]*m[j,None])/mu[:,None]; cv=(v[:,i]*m[i,None]+v[:,j]*m[j,None])/mu[:,None]
    D=x[:,None,:,:]-com[:,:,None,:]; V=v[:,None,:,:]-cv[:,:,None,:]; R=np.linalg.norm(D,axis=-1); mut=mu[:,None]+m[None,:]
    E=.5*np.sum(V*V,axis=-1)-mut/np.maximum(R,1e-30)
    A=np.where(E<0,-mut/(2*np.minimum(E,-1e-30)),0)
    ecc2=np.sqrt(np.maximum(0,1+2*E*np.sum(np.cross(D,V)**2,axis=-1)/mut**2)); peri=A*np.maximum(0,1-ecc2)
    # inner pair above softening; both osculating orbits bound; separated apsides
    pair=(e<0)&(r>3*EPS)
    hier=pair[:,:,None]&valid[None,:,:]&(E<0)&(peri>3*apo[:,:,None])
    return pair,hier,period

def run(x,v,m,dt=DT,T=T):
    steps=round(T/dt); stride=round(SAMPLE/dt); b=len(x); pairs=len(m)*(len(m)-1)//2
    hrun=np.zeros((b,pairs,len(m))); phase=hrun.copy(); maxdur=hrun.copy(); ever=np.zeros_like(hrun,dtype=bool); persistent=np.zeros_like(ever); pair_seen=np.zeros((b,pairs),bool)
    e0=energy(x,v,m); maxerr=np.zeros(b); trace=[]; a=acc(x,m); positions=[]
    for step in range(steps+1):
        if step%stride==0:
            pair,h,p=diagnostic(x,v,m); pair_seen|=pair; ever|=h
            hrun=np.where(h,hrun+SAMPLE,0); phase=np.where(h,phase+SAMPLE/p[:,:,None],0); maxdur=np.maximum(maxdur,hrun); persistent|=(hrun>=1-1e-10)&(phase>=1)
            err=np.abs(energy(x,v,m)-e0)/np.maximum(np.abs(e0),1e-12);maxerr=np.maximum(maxerr,err)
            trace.append([step*dt,*h.any(axis=(1,2)).astype(int)]); positions.append(x.copy())
        if step==steps: break
        v+=.5*dt*a; x+=dt*v; a=acc(x,m);v+=.5*dt*a
    return dict(pair=pair_seen.any(1),ever=ever.any((1,2)),persistent=persistent.any((1,2)),duration=maxdur.max((1,2)),energy_error=maxerr,trace=np.array(trace),positions=np.array(positions),persistent_count=persistent.sum((1,2)))

def control():
    m=np.ones(3)/3; a=.12; R=1.; wi=np.sqrt((m[0]+m[1])/a**3);wo=np.sqrt(1/R**3)
    x=np.array([[-R/3-a/2,0,0],[-R/3+a/2,0,0],[2*R/3,0,0]])[None]; v=np.array([[0,-R*wo/3-a*wi/2,0],[0,-R*wo/3+a*wi/2,0],[0,2*R*wo/3,0]])[None]
    return run(x,v,m,T=10)

def summarize(z,groups):
    result={}
    for label,idx in groups.items():
        result[label]={k: (int(np.sum(z[k][idx])) if k in ('pair','ever','persistent') else [float(t) for t in z[k][idx]]) for k in ('pair','ever','persistent','duration','energy_error','persistent_count')}
    return result
if __name__=='__main__':
    Qs=[.05,.5,1.5]; labels=['cold','virial','hot']; groups={label:slice(i*SEEDS,(i+1)*SEEDS) for i,label in enumerate(labels)}
    z=run(*initial(Qs)); fine=run(*initial(Qs),dt=DT/2); ctrl=control()
    results={'assumptions':{'n':N,'seeds':SEEDS,'softening':EPS,'dt':DT,'duration':T,'sample':SAMPLE,'Q_K_over_abs_U':Qs,'hierarchy':'bound inner and outer osculating Kepler orbit; r_inner > 3 softening; outer pericenter > 3 inner apocenter; same triple at >=1 time unit and >=1 inner period'},'coarse':summarize(z,groups),'fine':summarize(fine,groups),'control':summarize(ctrl,{'seeded_triple':slice(None)}),'agreement':{l:int(np.sum(z['persistent'][idx]==fine['persistent'][idx])) for l,idx in groups.items()}}
    (OUT/'circumpunct_hierarchy_48_results.json').write_text(json.dumps(results,indent=2))
    fig,ax=plt.subplots(figsize=(8,4.7)); t=np.arange(3); w=.25
    for off,key,name in [(-w,'pair','Bound pair observed'),(0,'ever','Hierarchy observed'),(w,'persistent','Persistent hierarchy')]:
        ax.bar(t+off,[results['fine'][l][key] for l in labels],w,label=name)
    ax.set_xticks(t,['Cold (0.05)','Virial (0.5)','Hot (1.5)']);ax.set_ylabel('Trials (out of 24)');ax.set_xlabel('Initial kinetic / |potential| energy');ax.set_ylim(0,26);ax.legend();fig.tight_layout();fig.savefig(OUT/'circumpunct_hierarchy_48.png',dpi=160);plt.close(fig)
    print(json.dumps({r:{l:{k:v for k,v in d.items() if k in ('pair','ever','persistent')}|{'max_duration':max(d['duration']),'median_energy_error':float(np.median(d['energy_error'])),'max_energy_error':max(d['energy_error'])} for l,d in results[r].items()} for r in ['coarse','fine','control']},indent=2));print(results['agreement'])
