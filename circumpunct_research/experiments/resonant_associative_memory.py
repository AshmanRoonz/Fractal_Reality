"""Continuous resonator associative recall. Training uses supplied binary patterns.
No digital feedback in recall; signed dual-rail coupling, normalized row strength."""
import numpy as np, csv
from pathlib import Path
P=Path(__file__).parent
N=24; K=10.; J=12.
def simulate(a,w,clamp,dt,T):
    pos=np.maximum(w,0); neg=np.maximum(-w,0)
    def f(z):
        I=abs(z)**2; p=I[:,:,0]; q=I[:,:,1]
        r0=(pos@q[...,None]+neg@p[...,None])[...,0]
        r1=(pos@p[...,None]+neg@q[...,None])[...,0]
        d=K*I[:,:,::-1]+J*np.stack([r0,r1],axis=-1)+clamp
        return 1-(1+1j*d)*z
    for _ in range(round(T/dt)):
        b=f(a);c=f(a+dt*b/2);d=f(a+dt*c/2);e=f(a+dt*d)
        a=a+dt*(b+2*c+2*d+e)/6
    return a

def make_cases(seed,load,reveal,kind,rep=24):
    rng=np.random.default_rng(seed); ws=[]; cues=[]; targets=[]; masks=[]; init=[]
    s=next(z.real for z in np.roots([K*K,0,1,-1]) if abs(z.imag)<1e-9 and z.real>0)
    for i in range(rep):
        pat=rng.choice([-1,1],size=(load,N)); target=pat[i%load]; w=np.zeros((N,N))
        for v in pat: w+=np.outer(v,v)/N
        np.fill_diagonal(w,0)
        tr=np.triu_indices(N,1); vals=rng.permutation(w[tr]); sh=np.zeros_like(w);sh[tr]=vals;sh+=sh.T
        denom=max(np.abs(w).sum(axis=1).max(),1e-12)
        w=(w if kind=='learned' else sh if kind=='shuffled' else np.zeros_like(w))/denom
        m=np.zeros(N,bool);m[rng.choice(N,round(reveal*N),replace=False)]=True
        c=np.zeros((N,2));c[m, (target[m]>0).astype(int)]=20
        a=np.full((N,2),1/(1+1j*K*s),complex)+.001*(rng.normal(size=(N,2))+1j*rng.normal(size=(N,2)))
        ws.append(w);cues.append(c);targets.append(target);masks.append(m);init.append(a)
    return map(np.array,(init,ws,cues,targets,masks))

def run(seed,load,reveal,kind,dt=.025,rep=24):
    a,w,c,t,m=make_cases(seed,load,reveal,kind,rep)
    a=simulate(a,w,c,dt,25)
    def metrics(a):
        z=abs(a)**2; v=np.where(z[:,:,0]>z[:,:,1],1,-1); confident=abs(z[:,:,0]-z[:,:,1])>.2
        return np.sum((v==t)&~m)/np.sum(~m),np.sum(np.all((v==t)|m,axis=1)),np.mean(confident[~m]),np.mean(np.all(v==t,axis=1))
    first=metrics(a)
    a=simulate(a,w,np.zeros_like(c),dt,30)
    second=metrics(a)
    return dict(seed=seed,patterns=load,cue_fraction=reveal,condition=kind,dt=dt,trials=rep,hidden_accuracy=first[0],exact_hidden=first[1],confident_hidden=first[2],all_correct=first[3],after_hidden_accuracy=second[0],after_exact_hidden=second[1],after_confident_hidden=second[2],after_all_correct=second[3])

if __name__=='__main__':
    rows=[]
    for load in [1,3,5]:
        for reveal in [.25,.5,.75]:
            for kind in ['learned','shuffled','zero']:
                r=run(1213,load,reveal,kind); rows.append(r);print(r,flush=True)
    for kind in ['learned','shuffled','zero']:
        r=run(1213,3,.5,kind,.0125);rows.append(r);print(r,flush=True)
    with open(P/'resonant_associative_memory.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
