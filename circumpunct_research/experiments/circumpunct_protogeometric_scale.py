import json, math
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve
from scipy.sparse.csgraph import shortest_path
from pathlib import Path

def build(b,l,n):
    edges=[(0,1)]; N=2
    for _ in range(n):
        new=[]
        for u,v in edges:
            for k in range(b):
                path=[u]+list(range(N,N+l-1))+[v]; N+=l-1
                new.extend(zip(path[:-1],path[1:]))
        edges=new
    e=np.array(edges); u,v=e.T
    A=coo_matrix((np.ones(2*len(e)),(np.r_[u,v],np.r_[v,u])),shape=(N,N)).tocsr()
    return A,len(e)

def test(b,l,n):
    A,M=build(b,l,n); N=A.shape[0]; deg=np.asarray(A.sum(axis=1)).ravel(); L=diags(deg)-A
    # Inject one unit at 0, ground node 1.
    keep=np.arange(N)!=1; rhs=np.zeros(N-1); rhs[0]=1
    V=spsolve(L[keep][:,keep].tocsc(),rhs); R=float(V[0])
    D=float(shortest_path(A,directed=False,indices=0,unweighted=True)[1])
    # Independent backward equations for discrete-time walk, not via resistance formula.
    times=[]
    for src,dest in [(0,1),(1,0)]:
        keep=np.arange(N)!=dest
        h=spsolve(L[keep][:,keep].tocsc(),deg[keep]); times.append(float(h[np.flatnonzero(keep==True).tolist().index(src)]))
    T=sum(times)
    return dict(b=b,l=l,depth=n,vertices=N,edges=M,distance=D,resistance=R,commute_time=T,expected_distance=l**n,expected_resistance=(l/b)**n,expected_commute=2*l**(2*n),relative_resistance_error=abs(R/(l/b)**n-1),relative_commute_error=abs(T/(2*l**(2*n))-1),commute_identity_error=abs(T/(2*M*R)-1))
rows=[test(b,l,n) for b,l in [(1,12),(2,6),(3,4),(4,3),(6,2),(2,2),(3,3)] for n in range(1,4)]
# At fixed graph, hierarchy can be represented with different grouping of iterations.
# Two rounds vs one composite substitution: same distance, resistance, count; level labels not intrinsic.
summary=dict(rows=rows,max_relative_resistance_error=max(r['relative_resistance_error'] for r in rows),max_relative_commute_error=max(r['relative_commute_error'] for r in rows),max_commute_identity_error=max(r['commute_identity_error'] for r in rows))
Path(__file__).with_name('circumpunct_protogeometric_scale_results.json').write_text(json.dumps(summary,indent=2))
for r in rows:
    if r['depth']==3: print(r)
print({k:v for k,v in summary.items() if k!='rows'})
