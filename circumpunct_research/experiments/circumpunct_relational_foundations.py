"""Abstract incidence and shared-interface constraint tests; no spatial embedding."""
import itertools as it, json
from pathlib import Path
import numpy as np

OUT=Path(__file__).with_name('circumpunct_relational_foundations_results.json')
def homology(n,maxdim):
    S=[list(it.combinations(range(n),k+1)) for k in range(maxdim+1)]
    ranks=[0]; chain=[]; prev=None
    for k in range(1,len(S)):
        idx={s:i for i,s in enumerate(S[k-1])}; B=np.zeros((len(idx),len(S[k])),int)
        for j,s in enumerate(S[k]):
            for i in range(len(s)): B[idx[s[:i]+s[i+1:]],j]=(-1)**i
        ranks.append(int(np.linalg.matrix_rank(B)))
        if prev is not None: chain.append(int(np.max(np.abs(prev@B))))
        prev=B
    ranks.append(0)
    return dict(vertices=n,max_dimension=maxdim,face_counts=list(map(len,S)),betti=[len(s)-ranks[k]-ranks[k+1] for k,s in enumerate(S)],boundary_squared_max=max(chain,default=0))

def lap(n,edges):
    L=np.zeros((n,n))
    for i,j in edges:
        L[i,i]+=1;L[j,j]+=1;L[i,j]-=1;L[j,i]-=1
    return L

def reduce(L,b):
    return L[:b,:b]-L[:b,b:]@np.linalg.solve(L[b:,b:],L[b:,:b]) if b<len(L) else L.copy()

def interface(A,B,b):
    # reduced subgraphs on same b outer ports and q internal interface ports;
    # independent interface vs shared. Every microscopic edge has unit coupling.
    U=A[b:,b:];V=B[b:,b:]; P=-np.linalg.solve(U,A[b:,:b]); Q=-np.linalg.solve(V,B[b:,:b]);
    separate=reduce(A,b)+reduce(B,b); shared=reduce(A+B,b)
    M=np.linalg.solve(np.linalg.inv(U)+np.linalg.inv(V),np.eye(len(U)))
    predicted=(P-Q).T@M@(P-Q)
    return separate,shared,predicted

def graph(rng,n):
    edges={(min(i,j),max(i,j)) for i,j in ((i,int(rng.integers(i))) for i in range(1,n))}
    for i,j in it.combinations(range(n),2):
        if rng.random()<.25: edges.add((i,j))
    return lap(n,edges)

# two external ports, one shared interface; two disjoint chains with complementary bias
# A: port 0 -- interface -- private -- port 1; B: mirrored.
A=reduce(lap(4,[(0,2),(2,3),(3,1)]),3)
B=reduce(lap(4,[(1,2),(2,3),(3,0)]),3)
S,G,P=interface(A,B,2)
# compare identical copies for equality
S0,G0,_=interface(A,A,2)
# independent vs tied interfaces, nested groups of 2^k subnetworks with alternating bias.
levels=[]
for k in range(1,7):
    n=2**k; all_reduced=[A,B]*(n//2)
    independent=sum(reduce(x,2) for x in all_reduced); total=sum(all_reduced)
    joined=reduce(total,2)
    levels.append(dict(parts=n,independent_stiffness=float(independent[0,0]),shared_stiffness=float(joined[0,0]),ratio=float(joined[0,0]/independent[0,0])))
rng=np.random.default_rng(20261130); trials=[]
for i in range(240):
    b=int(rng.integers(2,6));q=int(rng.integers(1,5));n1=b+q+int(rng.integers(1,8));n2=b+q+int(rng.integers(1,8))
    A1=reduce(graph(rng,n1),b+q);B1=reduce(graph(rng,n2),b+q)
    S1,G1,P1=interface(A1,B1,b);D=G1-S1;ev=np.linalg.eigvalsh(D)
    trials.append(dict(b=b,q=q,min_eig=float(ev[0]),max_eig=float(ev[-1]),rank=int(np.sum(ev>1e-9)),identity_error=float(np.max(np.abs(D-P1))),rank_bound=min(q,b-1)))
assert all(t['min_eig']>-1e-10 and t['rank']<=t['rank_bound'] for t in trials)
assert max(t['identity_error'] for t in trials)<1e-10
result=dict(topology=[homology(n,k) for n in (3,4) for k in range(1,n)],example=dict(independent=float(S[0,0]),shared=float(G[0,0]),ratio=float(G[0,0]/S[0,0]),equal_preference_difference=float(np.max(np.abs(G0-S0)))),nested_levels=levels,random_summary=dict(trials=len(trials),strict_some_mode=sum(t['max_eig']>1e-9 for t in trials),worst_min_eigenvalue=min(t['min_eig'] for t in trials),max_identity_error=max(t['identity_error'] for t in trials),rank_bound_violations=sum(t['rank']>t['rank_bound'] for t in trials)),trials=trials)
OUT.write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='trials'},indent=2))
