"""Endogenous harmonic modes and energy-accounted, degree-preserving rewiring."""
import numpy as np, networkx as nx, csv
from numba import njit
from scipy.ndimage import gaussian_filter1d
from pathlib import Path

@njit
def force(x, edges, weights):
    f=-x.copy()
    for k in range(len(edges)):
        i,j=edges[k]; v=weights[k]*(x[j]-x[i]); f[i]+=v; f[j]-=v
    return f
@njit
def evolve(x,v,edges,weights,dt,steps,stride,m):
    n=len(x)//m; obs=np.empty((steps//stride,n)); f=force(x,edges,weights)
    for t in range(steps):
        v+=0.5*dt*f; x+=dt*v; f=force(x,edges,weights); v+=0.5*dt*f
        if (t+1)%stride==0:
            for j in range(n):
                obs[t//stride,j]=x[j*m]-np.mean(x[j*m:(j+1)*m])
    return obs

def energy(x,v,edges,w):
    return .5*(x@x+v@v+np.sum(w*(x[edges[:,0]]-x[edges[:,1]])**2))
def spectrum(y,dt):
    w=np.hanning(len(y))[:,None]; z=np.abs(np.fft.rfft(y*w,axis=0))**2
    freqs=2*np.pi*np.fft.rfftfreq(len(y),dt); z=z[(freqs>=.95)&(freqs<=2.7)]
    z=gaussian_filter1d(z,.65,axis=0); z/=np.maximum(z.sum(axis=0),1e-30)
    return np.sqrt(z.T)
def dist(a,b): return np.sum((a-b)**2,axis=-1)/2

def setup(seed,n=40,m=6):
    rng=np.random.default_rng(seed); intr=[]; v=rng.normal(size=(n,m)); v-=v.mean(axis=1,keepdims=True); v/=np.linalg.norm(v,axis=1,keepdims=True); v*=np.sqrt(2)
    x=np.zeros(n*m); v=v.ravel(); dt=.2; t=np.arange(320)*dt; signals=[]
    for i in range(n):
        # uniform labelled tree via random Prufer sequence, identical masses and springs
        g=nx.from_prufer_sequence(rng.integers(m,size=m-2).tolist()); intr.extend((i*m+a,i*m+b) for a,b in g.edges())
        lam,U=np.linalg.eigh(np.eye(m)+nx.laplacian_matrix(g,nodelist=range(m)).toarray()); om=np.sqrt(lam)
        y=(np.sin(t[:,None]*om)/om) @ (U[0,:]*(U.T@v[i*m:(i+1)*m])); signals.append(y)
    reference=spectrum(np.array(signals).T,dt)
    G=nx.random_regular_graph(4,n,seed=seed); assert nx.is_connected(G)
    return x,v,np.array(intr,dtype=np.int64),G,reference

def run(seed,rule,dt=.04,epochs=30,k=.025):
    n,m=40,6; x,v,intr,G,ref=setup(seed,n,m); rng=np.random.default_rng(seed+991); neigh=[set(G[i]) for i in range(n)]
    def edges(): return np.vstack([intr,np.array([(i*m,j*m) for i in range(n) for j in sorted(neigh[i]) if i<j],dtype=np.int64)])
    w=np.r_[np.ones(len(intr)),np.full(n*2,k)]; e=edges(); H0=energy(x,v,e,w); maxerr=0.; swaperr=0.; accepted=0; blocked=0
    def mismatch(z):return np.mean([dist(z[i],z[j]) for i in range(n) for j in neigh[i] if i<j])
    initial=mismatch(ref)
    for epoch in range(epochs):
        stride=round(.2/dt); obs=evolve(x,v,e,w,dt,320*stride,stride,m); z=spectrum(obs,.2)
        maxerr=max(maxerr,abs(energy(x,v,e,w)-H0)/H0)
        ztest=z[rng.permutation(n)] if rule=='shuffled' else z
        for trial in range(120):
            a=int(rng.integers(n)); b=int(rng.choice(sorted(neigh[a]))); c=int(rng.choice(sorted(neigh[b]-{a}))); d=int(rng.choice(sorted(neigh[c]-{b})))
            if len({a,b,c,d})!=4 or c in neigh[a] or d in neigh[b]:continue
            delta=dist(ztest[a],ztest[c])+dist(ztest[b],ztest[d])-dist(ztest[a],ztest[b])-dist(ztest[c],ztest[d]); beta=0 if rule=='neutral' else 14
            if rng.random()>np.exp(min(0.,-beta*delta)):continue
            ids=np.array([a,b,c,d])*m; X=x[ids]; V=v[ids]; avg=V.mean(); rel=V-avg; K=.5*(rel@rel)
            deltaU=.5*k*((X[0]-X[2])**2+(X[1]-X[3])**2-(X[0]-X[1])**2-(X[2]-X[3])**2)
            if K<=1e-14 or K-deltaU<0:blocked+=1;continue
            newV=avg+rel*np.sqrt((K-deltaU)/K); swaperr=max(swaperr,abs(.5*(newV@newV-V@V)+deltaU)); v[ids]=newV
            for i,j in [(a,b),(c,d)]:neigh[i].remove(j);neigh[j].remove(i)
            for i,j in [(a,c),(b,d)]:neigh[i].add(j);neigh[j].add(i)
            accepted+=1
        e=edges(); maxerr=max(maxerr,abs(energy(x,v,e,w)-H0)/H0)
    obs=evolve(x,v,e,w,dt,320*stride,stride,m); z=spectrum(obs,.2); maxerr=max(maxerr,abs(energy(x,v,e,w)-H0)/H0)
    finalG=nx.Graph();finalG.add_nodes_from(range(n));finalG.add_edges_from((i,j) for i in range(n) for j in neigh[i] if i<j)
    return dict(seed=seed,rule=rule,dt=dt,initial_intrinsic_mismatch=initial,final_intrinsic_mismatch=mismatch(ref),final_observed_mismatch=mismatch(z),accepted=accepted,energy_blocked=blocked,max_relative_energy_error=maxerr,max_swap_energy_error=swaperr,components=nx.number_connected_components(finalG),mean_distance=nx.average_shortest_path_length(finalG) if nx.is_connected(finalG) else np.nan,triangles=sum(nx.triangles(finalG).values())/3)
if __name__=='__main__':
    rows=[]
    for dt,seeds in [(.04,range(10)),(.02,range(4))]:
        for seed in seeds:
            for rule in ['neutral','shuffled','coherence']:
                r=run(seed,rule,dt); rows.append(r)
    out=Path(__file__).with_suffix('.csv')
    with out.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    import pandas as pd
    print(pd.DataFrame(rows).groupby(['dt','rule']).mean(numeric_only=True).to_string())
