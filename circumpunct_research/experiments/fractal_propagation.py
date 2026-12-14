"""Propagation in the previous six-constraint model and in a local wave chain.
Requires SymPy. All assertions use exact algebra; no gravitational interpretation assumed.
The kinetic metric is identity in residual (constraint) coordinates, a new assumption.
"""
import sympy as s
z=s.symbols('z')

def coupling(b,c,d):
    b,c,d=map(s.sympify,(b,c,d)); S=c+4*d
    a=1+5*b*b/S
    B=s.zeros(6); B[0,0]=a
    for i in range(1,6):
        B[0,i]=B[i,0]=b
        for j in range(1,6): B[i,j]=c if i==j else d
    return B,a,S

def test_constraints():
    results=[]
    for name,b,c,d in [('A',1,2,0),('B',2,4,0),('C',1,3,1),('D',1,6,-1)]:
        B,a,S=coupling(b,c,d); Q=B+z*s.eye(6)
        T=Q[1:,1:]; row=Q[:1,1:]
        # Solve the five-dimensional child system exactly.
        K=s.factor(Q[0,0]-(row*T.inv()*row.T)[0]); expected=a+z-5*b*b/(S+z)
        assert s.cancel(K-expected)==0
        assert s.cancel(Q.det(method='domain-ge')-T.det(method='domain-ge')*K)==0
        assert K.subs(z,0)==1
        assert all(B[:i,:i].det()>0 for i in range(1,7))
        print(name,'K=',K,'Taylor=',s.series(K,z,0,3),'K(-1/4)=',K.subs(z,-s.Rational(1,4)), 'K(-1)=',K.subs(z,-1),'child relative eigenvalue',c-d)
        results.append(K)
    assert s.diff(results[0],z).subs(z,0)==s.diff(results[1],z).subs(z,0)==s.Rational(9,4)
    assert results[0]==results[3] # same collective coupling, different relative modes
    print('A/B match through first order; A/D have identical full parent response but distinct hidden relative modes')

def test_chains():
    for k in range(1,6):
        N=2**k+1; L=s.zeros(N)
        for i in range(N-1):
            L[i,i]+=1; L[i+1,i+1]+=1; L[i,i+1]=L[i+1,i]=-1
        for zz in [s.Rational(0),s.Rational(1,3),s.Rational(2)]:
            Q=L+zz*s.eye(N); R=Q; fac=s.Integer(1)
            for j in range(k):
                keep=list(range(0,R.rows,2)); drop=list(range(1,R.rows,2))
                C=R.extract(keep,drop); T=R.extract(drop,drop)
                fac*=T.det(); R=R.extract(keep,keep)-C*T.inv()*C.T
            E=[0,N-1]; I=list(range(1,N-1)); T=Q.extract(I,I); C=Q.extract(E,I)
            assert R==Q.extract(E,E)-C*T.inv()*C.T
            assert fac*R.det()==Q.det(method='domain-ge')
            if zz==0: assert R==s.Matrix([[1,-1],[-1,1]])/(N-1)
        print('chain',N,'states: 3 exact dynamic Schur/determinant checks')

def test_locality():
    N=13; L=s.zeros(N)
    for i in range(N-1):
        L[i,i]+=1; L[i+1,i+1]+=1; L[i,i+1]=L[i+1,i]=-1
    v=s.eye(N)[:,0]
    for n in range(7):
        assert v[n]==(-1)**n
        assert all(v[j]==0 for j in range(n+1,N))
        v=L*v
    print('locality: first nonzero displacement term at distance r is t^(2r)/(2r)! for r=0..6, unit coupling')
if __name__=='__main__':
    test_constraints();test_chains();test_locality()
