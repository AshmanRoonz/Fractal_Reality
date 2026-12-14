import numpy as np, networkx as nx, csv
from scipy.linalg import eigh
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import lsqr
from pathlib import Path
OUT=Path(__file__).resolve().parent

def sync(n, edges, delta):
    i,j=edges.T
    H=np.zeros((n,n),complex)
    H[i,j]=np.exp(1j*delta); H[j,i]=np.exp(-1j*delta)
    D=np.sum(np.abs(H),axis=1)
    H=H/np.sqrt(D[:,None]*D[None,:])
    val, vec=eigh(H,subset_by_index=[n-1,n-1])
    return np.angle(vec[:,0]),float(val[0])

def err_phase(est,true):
    z=np.exp(1j*(est-true)); return abs(z.mean())

def edges_of(g):
    return np.array(list(nx.convert_node_labels_to_integers(g).edges()),int)

def spectral(g,t):
    A=nx.to_numpy_array(g); deg=A.sum(axis=1); L=np.eye(len(A))-A/np.sqrt(deg[:,None]*deg[None,:]); v=np.linalg.eigvalsh(L).clip(0)
    return 2*t*np.sum(v*np.exp(-t*v))/np.sum(np.exp(-t*v))

def reconstruction(rng,noise,shuffle=False):
    # Hidden geometry used only to generate relative measurements and score predictions.
    n=144; xy=np.array(list(np.ndindex(12,12))); xy=xy[rng.permutation(n)]; z=xy[:,0]+1j*xy[:,1]
    i,j=np.where(np.triu(np.abs(z[:,None]-z[None,:])==1,1)); edges=np.column_stack((i,j)); m=len(i)
    phi=rng.uniform(-np.pi,np.pi,n)
    delta=phi[i]-phi[j]+rng.normal(0,noise,m)
    bearing=np.angle(z[j]-z[i])-phi[i]+rng.normal(0,noise,m)
    if shuffle: bearing=bearing[rng.permutation(m)]
    hat,_=sync(n,edges,delta)
    disp=np.exp(1j*(bearing+hat[i]))
    B=coo_matrix((np.r_[-np.ones(m),np.ones(m)],(np.tile(np.arange(m),2),np.r_[i,j])),shape=(m,n)).tocsr()
    rec=lsqr(B,disp.real,atol=1e-12,btol=1e-12)[0]+1j*lsqr(B,disp.imag,atol=1e-12,btol=1e-12)[0]
    z=z-z.mean(); rec=rec-rec.mean(); rot=np.vdot(rec,z); rot=rot/abs(rot) if abs(rot)>0 else 1
    rmse=np.sqrt(np.mean(abs(rec*rot-z)**2)/np.mean(abs(z)**2))
    residual=np.sqrt(np.mean(abs(B@rec-disp)**2))
    return rmse,residual,err_phase(hat,phi)

def main():
    rng=np.random.default_rng(20261211); rows=[]
    graphs={'ring':nx.cycle_graph(216),'2D torus':nx.grid_graph(dim=[12,18],periodic=True),'3D torus':nx.grid_graph(dim=[6,6,6],periodic=True),'random 6-regular':nx.random_regular_graph(6,216,seed=42)}
    for name,g in graphs.items():
        e=edges_of(g); i,j=e.T; d4=spectral(g,4); d8=spectral(g,8)
        for noise in [0,.2]:
            for rep in range(8):
                phi=rng.uniform(-np.pi,np.pi,len(g)); delta=phi[i]-phi[j]+rng.normal(0,noise,len(e)); est,lam=sync(len(g),e,delta)
                rows.append(dict(experiment='phase',graph=name,noise=noise,rep=rep,phase_agreement=err_phase(est,phi),top_eigenvalue=lam,dimension_t4=d4,dimension_t8=d8))
    for noise in [0,.1,.3]:
        for rep in range(12):
            seed=int(rng.integers(2**32));
            for sh in [False,True]:
                rmse,res,pa=reconstruction(np.random.default_rng(seed),noise,sh)
                rows.append(dict(experiment='reconstruction',graph='shuffled bearings' if sh else 'coherent bearings',noise=noise,rep=rep,phase_agreement=pa,relative_position_rmse=rmse,edge_residual=res))
    keys=list(dict.fromkeys(k for row in rows for k in row))
    with open(OUT/'rtm_oriented_geometry_results.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys); w.writeheader(); w.writerows(rows)
    for exp in ['phase','reconstruction']:
        for name in sorted(set(r['graph'] for r in rows if r['experiment']==exp)):
            for noise in sorted(set(r['noise'] for r in rows if r['experiment']==exp)):
                rr=[r for r in rows if r['experiment']==exp and r['graph']==name and r['noise']==noise]; print(exp,name,noise, {k:round(float(np.mean([r[k] for r in rr])),6) for k in keys if k not in ['experiment','graph','noise','rep'] and k in rr[0]})
    print('total evaluations',len(rows))
if __name__=='__main__': main()
