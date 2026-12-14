"""Exact test of coupling non-uniqueness under recursive Schur reduction.
Requires sympy and fractal_relational_coherence.py in same directory.
Euclidean squared-edge coordinates. No physical action is assumed.
"""
import sympy as s
from itertools import combinations
from fractal_relational_coherence import rigidity,circuit

def build(d=4,k=2):
    p=[s.zeros(d,1)]+[s.eye(d)[:,i] for i in range(d)]
    cells=[tuple(range(d+1))]; circuits=[]
    for _ in range(k):
        new=[]
        for cell in cells:
            j=len(p);p.append(sum((p[i] for i in cell),s.zeros(d,1))/(d+1))
            circuits.append(cell+(j,))
            new.extend(tuple(sorted(f+(j,))) for f in combinations(cell,d))
        cells=new
    edges=sorted({e for c in cells for e in combinations(c,2)})
    W=s.Matrix.hstack(*(circuit(p,c,edges) for c in circuits))
    return p,edges,W,rigidity(p,edges)

def test():
    p,edges,W,D=build(); G=W.T*W
    keep=[i for i,e in enumerate(edges) if max(e)<=5]
    new=[i for i,e in enumerate(edges) if max(e)>5]
    free=[max(i for i,e in enumerate(edges) if max(e)==v) for v in range(6,11)]
    fixed=[i for i in new if i not in free]
    assert D.extract(fixed,range(24,44)).rank()==20
    w=W.extract(keep,[0]); target=w*w.T
    assert W.extract(new,[0])==s.zeros(25,1)
    print('Gram:',G.tolist());print('free residual map',W.extract(free,range(1,6)).T)
    for name,b,c,d in [('independent',0,1,0),('parent-child',1,2,0),('collective overlap',1,3,1),('strong relative',0,4,-s.Rational(1,2))]:
        b,c,d=map(s.sympify,(b,c,d)); a=1+5*b*b/(c+4*d)
        B=s.ones(6)*d
        B[0,0]=a
        for i in range(1,6): B[0,i]=B[i,0]=b;B[i,i]=c
        H=W*B*W.T
        assert H*D==s.zeros(H.rows,D.cols)
        assert all(B[:i,:i].det()>0 for i in range(1,7))
        J=H.extract(free,free); C=H.extract(keep,free)
        eff=H.extract(keep,keep)-C*J.inv()*C.T
        assert eff==target
        # All inserted vertices gauge-fixed: one edge per inserted vertex
        allfree=[max(i for i,e in enumerate(edges) if max(e)==v) for v in range(5,11)]
        outer=[i for i,e in enumerate(edges) if max(e)<5]
        A=H.extract(allfree,allfree);X=H.extract(outer,allfree)
        assert H.extract(outer,outer)-X*A.inv()*X.T==s.zeros(10)
        assert H.rank()==6
        print(name,'B entries',a,b,c,d,'det B',B.det(),'det internal slice',J.det(),'nonzero edge spectrum', [round(float(x),6) for x in sorted([v for v,m in (B*G).eigenvals().items() for _ in range(m)],key=lambda x:float(x))], 'Schur equal',eff==target)
    print('symbolic Schur coefficient: a - 5*b**2/(c+4*d)')
if __name__=='__main__':test()
