"""Coordinate-free two-component adaptive Hamiltonian; numpy/scipy required."""
import numpy as np, json
from scipy.special import softmax
from scipy.linalg import eigvalsh
from pathlib import Path

def rot(x): return np.column_stack((-x[:,1],x[:,0]))
def diag(n,i,j,w):
    A=np.zeros((n,n)); A[i,j]=w; A[j,i]=w; deg=A.sum(1)
    ev=eigvalsh(np.eye(n)-A/np.sqrt(deg[:,None]*deg[None,:]))
    t=np.geomspace(.1,10,61); e=np.exp(-t[:,None]*ev); ds=2*t*(e@ev)/e.sum(1)
    return dict(neighbors=float(np.mean(deg**2/(A*A).sum(1))),gap=float(ev[1]),ds=ds.tolist())
def run(n,seed,tau,mode,dt=.025,T=30):
    rng=np.random.default_rng(seed); i,j=np.triu_indices(n,1); E=len(i); W=2*n; M=W/E
    x=rng.normal(size=(n,2)); x-=x.mean(0); x/=np.sqrt(np.mean(np.sum(x*x,axis=1)))
    p=rot(x) if mode=='rotating' else x.copy()
    q=rng.normal(0,.1,size=E); q-=q.mean(); P=np.zeros(E)
    def evaluate():
        w=W*softmax(q); diff=x[i]-x[j]; s=.5*np.sum(diff*diff,axis=1); f=w[:,None]*diff
        fx=np.column_stack([np.bincount(j,weights=f[:,a],minlength=n)-np.bincount(i,weights=f[:,a],minlength=n) for a in range(2)])
        logr=q-q.max()-np.log(np.exp(q-q.max()).mean()); a=s+tau*(logr+1)
        return fx,-w*(a-np.dot(w,a)/W),np.dot(w,s+tau*logr),w
    def measure():
        xc=x-x.mean(0); pc=p-p.mean(0)
        return float(pot+.5*np.sum(p*p)+.5*np.sum(P*P)/M),float(np.sum(rot(xc)*pc)),float(np.sum(xc*xc))
    fx,fq,pot,w=evaluate(); H0,L0,V0=measure(); initial=diag(n,i,j,w); rows=[]; drift=ldrift=budget=0.; minv=V0
    for step in range(round(T/dt)):
        p+=.5*dt*fx; P+=.5*dt*fq; x+=dt*p; q+=dt*P/M
        fx,fq,pot,w=evaluate(); p+=.5*dt*fx; P+=.5*dt*fq
        H,L,V=measure(); drift=max(drift,abs(H-H0)/H0); ldrift=max(ldrift,abs(L-L0)/n); budget=max(budget,abs(w.sum()-W)); minv=min(minv,V)
        if (step+1)%round(2/dt)==0: rows.append([(step+1)*dt,V/n,L/n])
    return dict(n=n,seed=seed,tau=tau,mode=mode,dt=dt,H0=H0,L0=L0,minV=minv/n,bound=L0**2/(2*H0*n),energy_error=drift,L_error=ldrift,budget_error=budget,initial=initial,final=diag(n,i,j,w),times=rows)
def ring(n,tau):
    th=np.arange(n)*2*np.pi/n; x=np.column_stack((np.cos(th),np.sin(th))); i,j=np.triu_indices(n,1); W=2*n
    s=.5*np.sum((x[i]-x[j])**2,axis=1); w=W*softmax(-s/tau); A=np.zeros((n,n)); A[i,j]=w; A[j,i]=w; L=np.diag(A.sum(1))-A
    lam=np.sum(x*(L@x))/np.sum(x*x); a=s+tau*(np.log(w/w.mean())+1)
    return dict(n=n,tau=tau,omega=float(np.sqrt(lam)),eigen_error=float(np.max(np.abs(L@x-lam*x))),force_error=float(np.max(np.abs(w*(a-np.dot(w,a)/W)))),**diag(n,i,j,w))
if __name__=='__main__':
    runs=[run(n,s,t,m) for n in (24,48,96) for s in (1,2,3) for t in (.1,.5) for m in ('rotating','radial')]
    fine=run(48,1,.1,'rotating',dt=.0125); rings=[ring(n,t) for n in (24,48,96,192) for t in (.1,.5)]
    Path(__file__).with_name('circumpunct_rotational_network_results.json').write_text(json.dumps(dict(runs=runs,refinement=fine,rings=rings,diffusion_times=np.geomspace(.1,10,61).tolist()),indent=2))
    for n in (24,48,96):
        for t in (.1,.5):
            for m in ('rotating','radial'):
                rs=[r for r in runs if (r['n'],r['tau'],r['mode'])==(n,t,m)]
                print(n,t,m,'minV/bound',*[round(np.mean([r[k] for r in rs]),6) for k in ('minV','bound')],'neighbors/gap',*[round(np.mean([r['final'][k] for r in rs]),6) for k in ('neighbors','gap')],'ds',np.round(np.mean([r['final']['ds'] for r in rs],0)[::15],3))
    print('max errors',*[max(r[k] for r in runs) for k in ('energy_error','L_error','budget_error')]); print('refinement',runs[12]['energy_error'],fine['energy_error']); print('ring',[(r['n'],r['tau'],r['omega'],r['eigen_error'],r['force_error']) for r in rings])
