import numpy as np, networkx as nx, json
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import shortest_path
from scipy.linalg import eigvalsh
from pathlib import Path
OUT=Path(__file__).with_name('circumpunct_relational_geometry_results.json')
times=np.array([.1,.25,.5,1,2,4,8,16,32,64.])
radii=np.arange(1,9)
def torus(L,d,steps):
    shape=(L,)*d; N=L**d
    ids=np.arange(N).reshape(shape)
    neighbors=[np.roll(ids,tuple(s),axis=tuple(range(d))).ravel() for s in steps]
    A=coo_matrix((np.ones(N*len(steps)),(np.tile(np.arange(N),len(steps)),np.concatenate(neighbors))),shape=(N,N)).tocsr()
    # Fourier diagonalization of the same translation invariant graph
    freq=np.ogrid[tuple(slice(0,L) for _ in range(d))]
    lam=np.zeros(shape)
    for s in steps:
        phase=sum(si*fi for si,fi in zip(s,freq))*2*np.pi/L
        lam+=1-np.cos(phase)
    return A,lam

def axes(d):
    return [tuple(sign*int(i==j) for i in range(d)) for j in range(d) for sign in [-1,1]]
def measure(A,ev):
    N=A.shape[0]; ev=np.maximum(ev.ravel(),0)
    dist=shortest_path(A,directed=False,unweighted=True,indices=0)
    counts=np.array([(dist<=r).sum() for r in radii])
    p=np.exp(-times[:,None]*ev[None,:]); ret=p.mean(axis=1)
    ds=2*times*(p@ev)/p.sum(axis=1)
    dv=np.polyfit(np.log(radii[2:7]),np.log(counts[2:7]),1)[0]
    return dict(N=N,degree=float(A.sum(axis=1).mean()),ball_counts=counts.tolist(),volume_fit_r3_7=float(dv),return_probability=ret.tolist(),spectral_dimension=ds.tolist())
results={}
for name,L,d,steps in [('1D degree 6',4096,1,[(s,) for s in [-3,-2,-1,1,2,3]]),('2D degree 6',64,2,axes(2)+[(1,1),(-1,-1)]),('3D degree 6',16,3,axes(3)),('4D degree 8',16,4,axes(4))]:
    A,lam=torus(L,d,steps); results[name]=measure(A,lam)
    print(name,results[name]['volume_fit_r3_7'],results[name]['spectral_dimension'][4:8],flush=True)
G=nx.random_regular_graph(6,1024,seed=47); A=nx.to_scipy_sparse_array(G,format='csr',dtype=float); A=coo_matrix(A).tocsr(); ev=eigvalsh(6*np.eye(1024)-A.toarray()); results['Random degree 6']=measure(A,ev)
print('random',results['Random degree 6'],flush=True)
resistance={}
for d in [1,2,3,4]:
    L=32 if d<4 else 16
    A,lam=torus(L,d,axes(d)); inv=np.zeros_like(lam); np.divide(1,lam,out=inv,where=lam>1e-12); green=np.fft.ifftn(inv).real
    R=[float(2*(green[(0,)*d]-green[(r,)+(0,)*(d-1)])) for r in range(1,9)]
    resistance[str(d)]={'L':L,'R_axis_r1_8':R,'ratio_R8_R1':R[-1]/R[0]}
# Verify full Euclidean rank of resistance metric on a path graph and a complete graph.
rank={}
for name,G in [('path',nx.path_graph(16)),('complete',nx.complete_graph(16))]:
    A=nx.to_numpy_array(G); L=np.diag(A.sum(axis=1))-A; K=np.linalg.pinv(L,hermitian=True); R=K.diagonal()[:,None]+K.diagonal()[None,:]-2*K; J=np.eye(16)-np.ones((16,16))/16; B=-J@R@J/2
    rank[name]={'embedding_rank':int(np.linalg.matrix_rank(B,tol=1e-10)),'gram_error':float(np.max(abs(B-K)))}
# Two routes vs one: unit path of length 2 compared with a diamond of 2 parallel length-2 paths.
for name,G in [('one_route',nx.path_graph(3)),('two_routes',nx.cycle_graph(4))]:
    A=nx.to_numpy_array(G); K=np.linalg.pinv(np.diag(A.sum(axis=1))-A,hermitian=True); rank[name]={'shortest_path':nx.shortest_path_length(G,0,2),'resistance':float(K[0,0]+K[2,2]-2*K[0,2])}
OUT.write_text(json.dumps(dict(times=times.tolist(),radii=radii.tolist(),networks=results,resistance=resistance,embedding=rank),indent=2)); print(resistance,rank)
# Exact resistance preservation and low-frequency diffusion after recursive coarse graining.
from scipy.linalg import eigh
A=nx.to_numpy_array(nx.cycle_graph(64)); L=np.diag(A.sum(1))-A; K=np.linalg.pinv(L,hermitian=True); R=K.diagonal()[:,None]+K.diagonal()[None,:]-2*K
base=eigvalsh(L)[1]; coarse=[]
for stride in (2,4,8):
    B=np.arange(0,64,stride); I=np.setdiff1d(np.arange(64),B)
    Lbb=L[np.ix_(B,B)]; Lbi=L[np.ix_(B,I)]; Lii=L[np.ix_(I,I)]; X=np.linalg.solve(Lii,Lbi.T)
    S=Lbb-Lbi@X; M=np.eye(len(B))+X.T@X
    Kc=np.linalg.pinv(S,hermitian=True); Rc=Kc.diagonal()[:,None]+Kc.diagonal()[None,:]-2*Kc
    # direct dynamic elimination compared with boundary resolvent
    z=.05; dynamic=Lbb+z*np.eye(len(B))-Lbi@np.linalg.solve(Lii+z*np.eye(len(I)),Lbi.T)
    err=np.linalg.norm(np.linalg.inv(dynamic)-np.linalg.inv(L+z*np.eye(64))[np.ix_(B,B)])/np.linalg.norm(np.linalg.inv(dynamic))
    coarse.append(dict(stride=stride,retained=len(B),resistance_max_error=float(np.max(abs(Rc-R[np.ix_(B,B)]))),original_gap=float(base),static_gap=float(eigvalsh(S)[1]),mass_corrected_gap=float(eigh(S,M,eigvals_only=True)[1]),dynamic_resolvent_relative_error=float(err)))
obj=json.loads(OUT.read_text()); obj['coarse_graining']=coarse; OUT.write_text(json.dumps(obj,indent=2)); print('coarse',coarse)
