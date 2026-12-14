"""Temporal oscillator energy and shared-interface stiffness; hbar=c=1.
Run with OPENBLAS_NUM_THREADS=1 python circumpunct_temporal_harmonics.py.
"""
import numpy as np, networkx as nx, json
from scipy.linalg import null_space,eigh
from scipy.optimize import minimize
from pathlib import Path

def matrices(g):
    B=nx.incidence_matrix(g,oriented=True).toarray(); U=abs(B); D=U.sum(1)
    K=2*np.eye(B.shape[1])-U.T@(U/D[:,None]); T=null_space(np.ones((1,B.shape[1])))
    return B,U,K,T

def spec(B,w,m):
    l,V=eigh((B*w)@B.T); om=np.sqrt(np.maximum(l,0)+m*m); return om,V

def energygrad(B,w,m):
    om,V=spec(B,w,m); F=V.T@B
    return .5*om.sum(),.25*((F**2)/om[:,None]).sum(0)

def hessian(B,w,m):
    om,V=spec(B,w,m); F=V.T@B
    den=om[:,None]*om[None,:]*(om[:,None]+om[None,:]); A=(F[:,None,:]*F[None,:,:]/np.sqrt(den)[:,:,None]).reshape(-1,B.shape[1]); return -.25*A.T@A

def test(g,name):
    B,U,K,T=matrices(g); w=np.ones(B.shape[1]); rng=np.random.default_rng(17); x=rng.normal(size=len(w)); y=U@x/U.sum(1)
    ee=.5*np.sum(U*(x[None,:]-y[:,None])**2); err=abs(ee-.5*x@K@x)
    rows=[]
    for m in [.25,1,4]:
        H=hessian(B,w,m); eig=eigh(-T.T@H@T,T.T@K@T,eigvals_only=True); k=eig[-1]; _,grad=energygrad(B,w,m)
        v=T@rng.normal(size=T.shape[1]); v/=np.linalg.norm(v); eps=1e-5
        fd=(energygrad(B,w+eps*v,m)[1]-energygrad(B,w-eps*v,m)[1])/(2*eps)
        rows.append(dict(m=m,kcrit=k,gradient_tangent=float(np.linalg.norm(T.T@grad)),hessian_fd_error=float(np.linalg.norm(fd-H@v)),curv_half=float(eigh(T.T@(H+.5*k*K)@T,eigvals_only=True)[0]),curv_double=float(eigh(T.T@(H+2*k*K)@T,eigvals_only=True)[0])))
    return dict(graph=name,n=len(g),edges=g.number_of_edges(),interface_error=err,rows=rows)

def dynamics(g):
    B,U,K,T=matrices(g); w0=np.ones(B.shape[1]); m=1.; H=hessian(B,w0,m); vals,vec=eigh(-T.T@H@T,T.T@K@T); kc=vals[-1]; v=T@vec[:,-1]; v/=np.linalg.norm(v)
    out=[]
    for mult in [.5,2]:
      for dt in [.025,.0125]:
        k=mult*kc; w=w0+.02*v; p=np.zeros_like(w)
        def calc(w):
            E,g=energygrad(B,w,m); return E+.5*k*w@K@w,g+k*K@w
        def force(w):
            g=calc(w)[1]; return -g+g.mean()
        e0=calc(w)[0]; hist=[]; drift=0; steps=round(30/dt); stop=False
        for i in range(steps+1):
            if i%round(5/dt)==0 or i==steps: hist.append(dict(t=i*dt,deviation=np.linalg.norm(w-w0),min_weight=w.min()))
            drift=max(drift,abs(calc(w)[0]+.5*p@p-e0))
            if i==steps: break
            p+=.5*dt*force(w); wn=w+dt*p
            if wn.min()<.05: stop=True; hist.append(dict(t=(i+1)*dt,deviation=np.linalg.norm(wn-w0),min_weight=wn.min())); break
            w=wn; p+=.5*dt*force(w)
        out.append(dict(k_multiplier=mult,dt=dt,kcrit=kc,stopped=stop,history=hist,max_abs_energy_drift=drift,budget_error=abs(w.sum()-w0.sum())))
    return out

def topology(n,shape):
    # Equal vertex count and degree six, different connection patterns.
    graphs={'ring6':nx.watts_strogatz_graph(n,6,0), 'triangular':nx.Graph(), 'cubic':nx.grid_graph(dim=shape,periodic=True)}
    a,b=(8,8) if n==64 else (12,18)
    g=graphs['triangular']; g.add_nodes_from((i,j) for i in range(a) for j in range(b));
    for i,j in list(g):
        for di,dj in [(1,0),(0,1),(1,1)]:g.add_edge((i,j),((i+di)%a,(j+dj)%b))
    for s in range(3):graphs[f'random{s}']=nx.random_regular_graph(6,n,seed=s)
    rows=[]
    for name,g in graphs.items():
        l=eigh(nx.laplacian_matrix(g).toarray().astype(float),eigvals_only=True); l=np.maximum(l,0)
        rows.append(dict(n=n,graph=name,degree=2*g.number_of_edges()/n,clustering=nx.average_clustering(g),gap=l[1],energy_per_vertex={str(m):float(.5*np.sqrt(m*m+l).mean()) for m in [0,.25,1,4]}))
    return rows

def main():
    tests=[test(nx.complete_graph(8),'complete8'),test(nx.cycle_graph(16),'cycle16'),test(nx.grid_2d_graph(4,4,periodic=True),'square16'),test(nx.random_regular_graph(4,16,seed=9),'random16')]
    cycles=[]
    for n in [8,16,32,64,128]:
        B,U,K,T=matrices(nx.cycle_graph(n)); w=np.ones(n); H=hessian(B,w,1.); kc=eigh(-T.T@H@T,T.T@K@T,eigvals_only=True)[-1]
        cycles.append(dict(n=n,kcrit=kc,ratio=kc/n**2))
    out=dict(stiffness=tests,cycles=cycles,dynamics=dynamics(nx.complete_graph(8)),topology=topology(64,(4,4,4))+topology(216,(6,6,6)))
    Path(__file__).with_name('circumpunct_temporal_harmonics_results.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
if __name__=='__main__':main()
