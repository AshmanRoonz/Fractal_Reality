"""Graph-only Green energies and heat-packet variational scaling.
Product cycle graphs are prescribed benchmarks, not generated geometry.
"""
import numpy as np, json
from scipy.linalg import eigh
from scipy.integrate import quad
from pathlib import Path

def cycle(n):
    a=np.zeros((n,n)); i=np.arange(n); a[i,(i+1)%n]=1; a[(i+1)%n,i]=1
    return np.diag(a.sum(1))-a

def spectrum(L):
    lam,U=eigh(L); lam[0]=0; return lam,U

def energy_integral(lam,w,d):
    w0=w[0]
    def f(u):
        h=np.dot(w[1:],np.exp(-u*lam[1:]))
        return h*sum((w0+h)**(d-1-j)*w0**j for j in range(d))
    return quad(lambda z: np.exp(z)*f(np.exp(z)), -32, np.log(45/lam[1]), epsabs=1e-13, epsrel=2e-9,limit=250)[0]

def packet(L,lam,U,root,d,t):
    q=U@(np.exp(-t*lam)*U[root,:]); q/=np.linalg.norm(q)
    rho=q*q; w=(U.T@rho)**2
    return d*float(q@L@q),energy_integral(lam,w,d)

def bench(n):
    L=cycle(n); lam,U=spectrum(L); delta=U[0,:]**2
    out={}
    for d in range(1,6):
        G=energy_integral(lam,delta,d); rows=[]
        for t in [2,4,8,16,32,64,128]:
            q=U@(np.exp(-t*lam)*U[0,:]); q/=np.linalg.norm(q)
            rho=q*q; w=(U.T@rho)**2
            T=d*float(q@L@q); B=energy_integral(lam,w,d)
            P=float(delta@np.exp(-t*lam)); ds=2*d*t*float((delta*lam)@np.exp(-t*lam))/P
            rows.append(dict(t=t,T=T,B=B,ds=ds))
        r=rows[-3:]; x=np.log([a['t'] for a in r]); slopes={k:float(np.polyfit(x,np.log([a[k] for a in r]),1)[0]) for k in ['T','B']}
        out[str(d)]={'green':G,'rows':rows,'slopes':slopes}
        if d>=3:
            h=.04; t=32
            v=np.array([packet(L,lam,U,0,d,t*np.exp(k*h)) for k in [-1,0,1]])
            first=(v[2]-v[0])/(2*h); second=(v[2]+v[0]-2*v[1])/h**2
            coupling=first[0]/first[1]; curv=second[0]-coupling*second[1]
            out[str(d)]['trial_stationary']={'t':t,'coupling':float(coupling),'log_time_curvature':float(curv),'curvature_over_T':float(curv/v[1,0]),'energy':float(v[1,0]-coupling*v[1,1])}

    return out

def check():
    n=7; L=cycle(n); L2=np.kron(L,np.eye(n))+np.kron(np.eye(n),L)
    p=np.random.default_rng(120).permutation(n*n); L2=L2[np.ix_(p,p)]; root=np.flatnonzero(p==0)[0]
    lam,U=spectrum(L2); G=float(np.sum(U[root,1:]**2/lam[1:]))
    lam1,U1=spectrum(L); ref=energy_integral(lam1,U1[0,:]**2,2)
    return {'direct':G,'factorized':ref,'error':abs(G-ref)}

def gasket(level):
    edges={(0,1),(0,2),(1,2)}; corners=[0,1,2]; n=3
    for _ in range(level):
        ids=np.arange(3*n).reshape(3,n)
        for i in range(3):
            for j in range(i+1,3):
                ids[j,corners[i]]=ids[i,corners[j]]
        _,ids=np.unique(ids,return_inverse=True); ids=ids.reshape(3,n)
        edges={tuple(sorted((int(ids[i,a]),int(ids[i,b])))) for i in range(3) for a,b in edges}
        root=int(ids[0,corners[1]]); corners=[int(ids[i,corners[i]]) for i in range(3)]; n=1+int(ids.max())
    L=np.zeros((n,n))
    for a,b in edges: L[a,b]=L[b,a]=-1; L[a,a]+=1; L[b,b]+=1
    return L,root

def fractal(level):
    L,root=gasket(level); lam,U=spectrum(L); delta=U[root,:]**2
    rows=[]
    for t in [4,8,16,32,64,128]:
        T,B=packet(L,lam,U,root,2,t); P=delta@np.exp(-t*lam)
        ds=4*t*((delta*lam)@np.exp(-t*lam))/P
        rows.append({'t':t,'T':T,'B':B,'ds':float(ds)})
    x=np.log([a['t'] for a in rows[-4:]])
    return {'base_vertices':len(L),'green':energy_integral(lam,delta,2),'rows':rows,'slopes':{k:float(np.polyfit(x,np.log([a[k] for a in rows[-4:]]),1)[0]) for k in ['T','B']}}

if __name__=='__main__':
    results={'sizes':{},'check':check()}
    for n in [64,128,256,512]:
        results['sizes'][str(n)]=bench(n)
        print(n,[(d,round(a['green'],6),{k:round(v,4) for k,v in a['slopes'].items()}) for d,a in results['sizes'][str(n)].items()],flush=True)
    results['fractal']={str(level):fractal(level) for level in [4,5,6]}
    print('fractal',results['fractal'],flush=True)
    Path(__file__).with_name('circumpunct_spectral_binding_results.json').write_text(json.dumps(results,indent=2))
