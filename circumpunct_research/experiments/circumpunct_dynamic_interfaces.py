"""Dynamic interfaces on fixed cycles, hbar=c=1. OPENBLAS_NUM_THREADS=1 python circumpunct_dynamic_interfaces.py"""
import numpy as np, networkx as nx,json
from scipy.linalg import eigh
from pathlib import Path
from circumpunct_temporal_harmonics import matrices

def spectral(B,w,m,hess=True):
    l,V=eigh((B*w)@B.T); om=np.sqrt(l[1:]+m*m); F=V[:,1:].T@B
    E=.5*(m+om.sum()); g=.25*(F**2/om[:,None]).sum(0)
    if not hess:return E,g
    den=om[:,None]*om[None,:]*(om[:,None]+om[None,:]); Z=(F[:,None,:]*F[None,:,:]/np.sqrt(den)[:,:,None]).reshape(-1,B.shape[1]); return E,g,-.25*Z.T@Z,float(l[-1])

def interfaces(U,mode):
    n=U.shape[1]; rows=[]; caps=[]
    for v in range(U.shape[0]):
        ids=np.flatnonzero(U[v]);rows.append(np.eye(n)[ids]);caps.append(np.ones(len(ids)))
    if mode!='local':
        adj=U.T@U;np.fill_diagonal(adj,0)
        def split(ids):
            if len(ids)==1:return
            a=adj[np.ix_(ids,ids)];_,v=eigh(np.diag(a.sum(1))-a,subset_by_index=[1,1]);ids=ids[np.argsort(v[:,0],kind='stable')];A,B=np.split(ids,[len(ids)//2]);ca,cb=len(A),len(B)
            P=np.zeros((2,n));P[0,A]=1/ca;P[1,B]=1/cb;cross=adj[np.ix_(A,B)].sum()
            cap=np.array([ca,cb],float) if mode=='additive' else np.full(2,cross)
            if cross>0 or mode=='additive':rows.append(P);caps.append(cap)
            split(A);split(B)
        split(np.arange(n))
    A=sum(P.T@(c[:,None]*P) for P,c in zip(rows,caps));B=np.stack([P.T@c for P,c in zip(rows,caps)],axis=1);C=np.array([c.sum() for c in caps]);M=np.array([sum(1/np.sum(p*p) for p in P) for P in rows]);return A,B,C,M

def test(n):
    B,U,K,T=matrices(nx.cycle_graph(n));w=np.ones(n);out=[]
    for m in [0.,1.]:
        E,g,H,lmax=spectral(B,w,m);bound=np.sqrt(m*m+lmax)/8;actual=eigh(-T.T@H@T,eigvals_only=True)[-1];rng=np.random.default_rng(n+int(m));v=T@rng.normal(size=n-1);v/=np.linalg.norm(v);eps=1e-5;fd=(spectral(B,w+eps*v,m,False)[1]-spectral(B,w-eps*v,m,False)[1])/(2*eps)
        for mode in ['local','interface','additive']:
            A,F,C,M=interfaces(U,mode);R=A-(F/C)@F.T;kc=eigh(-T.T@H@T,T.T@R@T,eigvals_only=True)[-1];es=eigh(T.T@(H+.2*R)@T,eigvals_only=True);G=T.T@F;V=np.block([[T.T@(H+.2*A)@T,-.2*G],[-.2*G.T,np.diag(.2*C)]])
            data=dict(n=n,m=m,mode=mode,kcrit=float(kc),harmonic_curvature=float(actual),bound=float(bound),fd_error=float(np.linalg.norm(fd-H@v)),gradient_tangent=float(np.linalg.norm(T.T@g)),interface_frequency_min=float(np.sqrt(.2*C/M).min()),inertias=[])
            for scale in [.25,1.,4.]:
                mass=np.r_[np.ones(n-1),scale*M];ev=eigh(V/np.sqrt(mass[:,None]*mass[None,:]),eigvals_only=True);data['inertias'].append(dict(scale=scale,negative_static=int(np.sum(es<-1e-9)),negative_dynamic=int(np.sum(ev<-1e-9)),min_static=float(es[0]),min_omega2=float(ev[0]),growth=float(np.sqrt(max(0,-ev[0]))),lowest_positive_frequency=float(np.sqrt(ev[ev>1e-9][0]))))
            out.append(data)
    return out

def evolve(mode,dt,m):
    n=32;k=.2;B,U,K,T=matrices(nx.cycle_graph(n));w0=np.ones(n);_,_,H,_=spectral(B,w0,m);_,v=eigh(T.T@(H+k*K)@T);d=T@v[:,0];d/=np.linalg.norm(d);A,F,C,M=interfaces(U,mode);w=w0+.02*d;u=F.T@w/C;p=np.zeros(n);r=np.zeros(len(C));hist=[];maxdev=0;drift=0;stop=False
    def calc(w,u):
        e,g=spectral(B,w,m,False);e+=.5*k*(w@A@w-2*w@F@u+np.dot(C,u*u));a=g+k*(A@w-F@u);return e,-a+a.mean(),k*(F.T@w-C*u)
    E0,fw,fu=calc(w,u)
    for i in range(round(40/dt)+1):
        dev=float(np.linalg.norm(w-w0));maxdev=max(maxdev,dev);E,fw,fu=calc(w,u);drift=max(drift,abs(E+.5*p@p+.5*np.dot(r*r,1/M)-E0))
        if i%round(5/dt)==0:hist.append(dict(t=i*dt,deviation=dev))
        if i==round(40/dt):break
        p+=.5*dt*fw;r+=.5*dt*fu;wn=w+dt*p;un=u+dt*r/M
        if wn.min()<.1:stop=True;break
        w,u=wn,un;_,fw,fu=calc(w,u);p+=.5*dt*fw;r+=.5*dt*fu
    return dict(mode=mode,m=m,dt=dt,t=i*dt,stopped=stop,deviation=dev,max_deviation=maxdev,energy_drift=float(drift),budget_error=float(abs(w.sum()-n)),history=hist)

def main():
    tests=[x for n in [8,16,32,64,128] for x in test(n)];dyn=[evolve(mode,dt,m) for mode in ['local','interface','additive'] for m in [0.,1.] for dt in [.025,.0125]];out=dict(spectra=tests,dynamics=dyn);Path(__file__).with_name('circumpunct_dynamic_interfaces_results.json').write_text(json.dumps(out,indent=2))
    for x in tests:
        if x['mode']=='additive' or x['n']==32:print(x['n'],x['m'],x['mode'],round(x['kcrit'],6),round(x['harmonic_curvature'],6),[(a['negative_dynamic'],round(a['growth'],6),round(a['lowest_positive_frequency'],6)) for a in x['inertias']])
    for x in dyn:print(x['mode'],x['m'],x['dt'],x['t'],x['max_deviation'],x['deviation'],x['energy_drift'])
if __name__=='__main__':main()
