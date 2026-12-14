"""Exact relational compatibility tests. Requires SymPy.
Edge variables are infinitesimal squared-distance changes, Euclidean metric.
No gravitational action or physical spectrum is assumed.
"""
from itertools import combinations
import sympy as s


def rigidity(p, edges):
    d=len(p[0]); D=s.zeros(len(edges),d*len(p))
    for r,(i,j) in enumerate(edges):
        for a in range(d):
            D[r,d*i+a]=-2*(p[j]-p[i])[a]; D[r,d*j+a]=2*(p[j]-p[i])[a]
    return D


def circuit(p, cell, edges):
    A=s.Matrix.vstack(s.ones(1,len(cell)),s.Matrix.hstack(*(p[i] for i in cell)))
    ns=A.nullspace(); assert len(ns)==1
    a=ns[0]; a=a*s.ilcm(*[x.q for x in a]); a=a/s.igcd(*list(a))
    coeff=dict(zip(cell,a)); return s.Matrix([coeff.get(i,0)*coeff.get(j,0) for i,j in edges])


def recursive(d,k):
    p=[s.zeros(d,1)]+[s.eye(d)[:,i] for i in range(d)]
    cells=[tuple(range(d+1))]; circuits=[]
    for _ in range(k):
        new=[]
        for cell in cells:
            j=len(p); p.append(sum((p[i] for i in cell),s.zeros(d,1))/(d+1))
            circuits.append(cell+(j,))
            new.extend(tuple(sorted(f+(j,))) for f in combinations(cell,d))
        cells=new
    edges=sorted({e for c in cells for e in combinations(c,2)})
    D=rigidity(p,edges)
    W=s.Matrix.hstack(*(circuit(p,c,edges) for c in circuits))
    assert W.T*D==s.zeros(W.cols,D.cols)
    rd=D.rank(); rw=W.rank(); assert rd+rw==len(edges)
    G=W.T*W; P=W*G.inv()*W.T
    assert P*P==P and P*D==s.zeros(P.rows,D.cols)
    print('recursive',d,k,'edges',len(edges),'rank D',rd,'rank W',rw,'projector trace',s.trace(P),flush=True)
    if d==4 and k==2:
        print('4D depth 2 Gram matrix',G.tolist(),flush=True)
        print('Gram polynomial',G.charpoly().as_expr().factor(),flush=True)
        q=s.zeros(len(edges),1); q[edges.index((0,1))]=1
        print('boundary edge trial: local penalties',list(W.T*q),'projected norm squared',(q.T*P*q)[0],flush=True)
        N=W*s.diag(*[1/x for x in G.diagonal()])*W.T
        print('normalized additive operator trace',s.trace(N),'idempotent?',N*N==N,flush=True)
    return W,P


def complete(d,n):
    p=[s.Matrix([i**j for j in range(1,d+1)]) for i in range(n)]
    edges=list(combinations(range(n),2)); D=rigidity(p,edges)
    W=s.Matrix.hstack(*(circuit(p,c,edges) for c in combinations(range(n),d+2)))
    assert W.T*D==s.zeros(W.cols,D.cols)
    rd=D.rank(); rw=W.rank(); assert rd+rw==len(edges)
    indices=W.rref()[1]; V=W[:,list(indices)]
    P=V*(V.T*V).inv()*V.T
    assert P*W==W and P*P==P
    print('complete',d,n,'edges',len(edges),'circuits',W.cols,'rank D',rd,'rank W',rw,flush=True)
    if n==7:
        V2=W[:,list(reversed(range(W.cols)))]; V2=V2[:,list(V2.rref()[1])]
        P2=V2*(V2.T*V2).inv()*V2.T
        assert P==P2
        print('alternate circuit bases: same projector',P==P2,'same additive operator',V*V.T==V2*V2.T,flush=True)


if __name__=='__main__':
    for d,k in [(2,1),(2,2),(2,3),(3,1),(3,2),(4,1),(4,2)]:recursive(d,k)
    for n in (6,7,8):complete(4,n)
