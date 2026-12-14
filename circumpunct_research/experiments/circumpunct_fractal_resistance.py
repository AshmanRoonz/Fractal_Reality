"""Hierarchical interface penalties on fixed graphs. hbar=c=m=1.
Run OPENBLAS_NUM_THREADS=1 python circumpunct_fractal_resistance.py.
"""
import json
from pathlib import Path
import numpy as np
import networkx as nx
from scipy.linalg import eigh
from circumpunct_temporal_harmonics import matrices,hessian,energygrad

def hierarchy(adj,mode,seed=0):
    n=len(adj); rng=np.random.default_rng(seed); rows=[]; records=[]
    def recurse(ids):
        if len(ids)==1:return
        if mode=='spectral':
            a=adj[np.ix_(ids,ids)]; l=np.diag(a.sum(1))-a
            _,v=eigh(l,subset_by_index=[1,1]); ids=ids[np.argsort(v[:,0],kind='stable')]
        elif mode=='random':ids=rng.permutation(ids)
        a,b=np.split(ids,[len(ids)//2]); na,nb=len(a),len(b)
        d=np.zeros(n);d[a]=1/na;d[b]=-1/nb
        cross=float(adj[np.ix_(a,b)].sum()); cap=na*nb/(na+nb)
        rows.append(d);records.append((na,nb,cross,cap))
        recurse(a);recurse(b)
    recurse(np.arange(n))
    D=np.stack(rows); r=np.array(records)
    # unit cost per child, cross-edge count per child, additive microscopic capacity
    return {name:D.T@(factor[:,None]*D) for name,factor in [('unit',np.full(n-1,.5)),('interface',r[:,2]/2),('additive',r[:,3])]},r

def run(g,name,modes):
    B,U,K,T=matrices(g); n=B.shape[1]; w=np.ones(n); H=hessian(B,w,1.); _,grad=energygrad(B,w,1.)
    adj=U.T@U;np.fill_diagonal(adj,0)
    A=-T.T@H@T; local=T.T@K@T; proj=np.eye(n)-np.ones((n,n))/n
    out=dict(name=name,vertices=len(g),edges=n,degree=max(dict(g.degree()).values()),gradient_tangent=float(np.linalg.norm(T.T@grad)),local=float(eigh(A,local,eigvals_only=True)[-1]),harmonic_max=float(eigh(A,eigvals_only=True)[-1]),hierarchies={})
    for mode in modes:
        mats,r=hierarchy(adj,mode)
        vals={}
        for key,mat in mats.items():
            R=T.T@mat@T
            vals[key]=dict(gap=float(eigh(R,eigvals_only=True)[0]),kcrit=float(eigh(A,local+R,eigvals_only=True)[-1]),hierarchy_only=float(eigh(A,R,eigvals_only=True)[-1]) if eigh(R,eigvals_only=True)[0]>1e-10 else None,uniform_energy=float(.5*w@mat@w))
        out['hierarchies'][mode]=dict(values=vals,projector_error=float(np.linalg.norm(mats['additive']-proj)),root_cross_edges=r[0,2],zero_cross_merges=int((r[:,2]==0).sum()))
    return out

def dynamics():
    B,U,K,T=matrices(nx.cycle_graph(32)); n=B.shape[1]; w0=np.ones(n); H=hessian(B,w0,1.)
    _,v=eigh(T.T@(H+.2*K)@T); d=T@v[:,0]; d/=np.linalg.norm(d)
    adj=U.T@U;np.fill_diagonal(adj,0); mats,_=hierarchy(adj,'spectral')
    out=[]
    for name,R in [('local',K),('unit',K+mats['unit']),('interface',K+mats['interface']),('additive',K+mats['additive'])]:
        for dt in [.025,.0125]:
            w=w0+.02*d;p=np.zeros(n);hist=[]; drift=0.; stopped=False
            def calc(w):
                E,g=energygrad(B,w,1.);return E+.1*w@R@w,g+.2*R@w
            def force(w):
                g=calc(w)[1];return -g+g.mean()
            E0=calc(w)[0]
            for i in range(round(40/dt)+1):
                if i%round(5/dt)==0:hist.append(dict(t=i*dt,deviation=float(np.linalg.norm(w-w0))))
                drift=max(drift,abs(calc(w)[0]+.5*p@p-E0))
                if i==round(40/dt):break
                p+=.5*dt*force(w);wn=w+dt*p
                if wn.min()<.1:
                    stopped=True;break
                w=wn;p+=.5*dt*force(w)
            out.append(dict(model=name,dt=dt,stopped=stopped,t=i*dt,deviation=float(np.linalg.norm(w-w0)),max_deviation=max([h['deviation'] for h in hist]+[float(np.linalg.norm(w-w0))]),energy_drift=drift,budget_error=float(abs(w.sum()-n)),history=hist))
    return out

def main():
    cycles=[run(nx.cycle_graph(n),f'cycle{n}',['ordered','spectral','random']) for n in [8,16,32,64,128]]
    # networkx cycle edge enumeration is not in cyclic order: relabel edge order using ordered graph insertion below for explicit contiguous hierarchy
    # The spectral mode is coordinate-free; ordered is simply the native edge order.
    graphs={'ring6':nx.watts_strogatz_graph(64,6,0),'triangular':nx.Graph(),'cubic':nx.grid_graph(dim=(4,4,4),periodic=True),'random':nx.random_regular_graph(6,64,seed=7)}
    g=graphs['triangular'];g.add_nodes_from((i,j) for i in range(8) for j in range(8))
    for i,j in list(g):
        for di,dj in [(1,0),(0,1),(1,1)]:g.add_edge((i,j),((i+di)%8,(j+dj)%8))
    topo=[run(g,name,['spectral','random']) for name,g in graphs.items()]
    out=dict(cycles=cycles,topologies=topo,dynamics=dynamics())
    Path(__file__).with_name('circumpunct_fractal_resistance_results.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
if __name__=='__main__':main()
