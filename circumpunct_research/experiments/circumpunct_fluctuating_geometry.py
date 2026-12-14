"""Static finite Gaussian determinant geometry; no quantum time dynamics inferred."""
import numpy as np, networkx as nx, json, itertools
from pathlib import Path
from scipy.linalg import cholesky

def stats(A):
    L=np.diag(A.sum(1))-A; e=np.linalg.eigvalsh(L); n=len(A)
    assert e[1]>1e-10
    g=nx.from_numpy_array(A)
    t=np.geomspace(.1,30,60); v=np.exp(-t[:,None]*e[None,:]); ds=2*t*(v@e)/v.sum(1)
    return dict(logtree=float(np.log(e[1:]).sum()-np.log(n)),gap=float(e[1]),clustering=nx.average_clustering(g),mean_path=nx.average_shortest_path_length(g),spectral_max=float(ds.max()),spectral_3_window=int(np.sum((ds>2.75)&(ds<3.25))))

def run(n,beta,seed,steps=10000):
    rng=np.random.default_rng(seed); g=nx.random_regular_graph(4,n,seed=seed)
    A=nx.to_numpy_array(g); edges=list(g.edges()); deg=4; base=deg*np.eye(n-1)
    def logtree():
        try: return 2*np.log(np.diag(cholesky(base-A[:-1,:-1],lower=True,check_finite=False))).sum()
        except np.linalg.LinAlgError: return -np.inf
    x=logtree(); initial=stats(A); accepted=0; disconnected=0
    for step in range(steps):
        i,j=rng.integers(len(edges),size=2); a,b=edges[i]; c,d=edges[j]
        if rng.integers(2): c,d=d,c
        if len({a,b,c,d})<4 or A[a,d] or A[c,b]: continue
        A[a,b]=A[b,a]=A[c,d]=A[d,c]=0; A[a,d]=A[d,a]=A[c,b]=A[b,c]=1
        y=logtree()
        if y < x-15 or not np.isfinite(y):
            if not nx.is_connected(nx.from_numpy_array(A)): y=-np.inf; disconnected+=1
        if np.isfinite(y) and np.log(rng.random()) < min(0,-beta*(y-x)/2):
            x=y; edges[i]=(a,d); edges[j]=(c,b); accepted+=1
        else:
            A[a,b]=A[b,a]=A[c,d]=A[d,c]=1; A[a,d]=A[d,a]=A[c,b]=A[b,c]=0
    return dict(n=n,beta=beta,seed=seed,steps=steps,accepted=accepted,disconnected_rejected=disconnected,initial=initial,final=stats(A))

def weights(n=8):
    es=list(itertools.combinations(range(n),2)); B=np.zeros((n,len(es)))
    for i,(a,b) in enumerate(es): B[a,i]=1; B[b,i]=-1
    m=len(es); J=np.ones((n,n))/n; w=np.ones(m)
    def evaluate(w):
        L=(B*w)@B.T; inv=np.linalg.inv(L+J)-J; R=B.T@inv@B
        return .5*np.linalg.slogdet(L+J)[1], .5*np.diag(R), -.5*R**2
    val,grad,H=evaluate(w); P=np.eye(m)-np.ones((m,m))/m; eig=np.linalg.eigvalsh(P@H@P)
    rng=np.random.default_rng(43); v=rng.normal(size=m); v-=v.mean(); v/=np.linalg.norm(v); h=1e-4
    fd=(evaluate(w+h*v)[1]-evaluate(w-h*v)[1])/(2*h)
    floors=[]
    for floor in [0.5,0.1,0.01,0.001]:
        w0=np.full(m,floor); w0[0]=m-(m-1)*floor; f=evaluate(w0)[0]
        floors.append(dict(floor=floor,concentrated_action=f,uniform_action=val,max_weight=float(w0[0])))
    return dict(n=n,edges=m,uniform_action=val,budget_hessian_eigenvalues=eig.tolist(),fd_max_error=float(np.max(np.abs(fd-H@v))),floor_tests=floors,critical_quadratic_stiffness=float(-eig.min()))

def atlas():
    vals=[]
    for g in nx.graph_atlas_g():
        if len(g)==7 and g.number_of_edges()==10 and nx.is_connected(g): vals.append(stats(nx.to_numpy_array(g)))
    vals.sort(key=lambda x:x['logtree']); return dict(count=len(vals),minimum=vals[0],maximum=vals[-1],all=vals)
if __name__=='__main__':
    out=dict(weighted=weights(),atlas=atlas(),runs=[])
    for n,beta,seed in itertools.product([48,96],[0,2,8,40,120],[0,1,2]):
        r=run(n,beta,seed); out['runs'].append(r)
    Path(__file__).with_name('circumpunct_fluctuating_geometry_results.json').write_text(json.dumps(out,indent=2))
