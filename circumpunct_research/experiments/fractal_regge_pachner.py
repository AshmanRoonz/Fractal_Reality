"""Exact 4D flat-background Pachner tests. Requires SymPy and companion
fractal_regge_hessian.py. Compares angle-derivative Hessians; omitted
boundary-only area Hessian terms agree on both triangulations.
No continuum or quantum-gravity claim. Squared-length coordinates.
"""
import sympy as S
from itertools import combinations
import fractal_regge_hessian as R


def build(points, missing):
    cells=[tuple(i for i in range(6) if i!=j) for j in missing]
    edges=sorted({e for c in cells for e in combinations(c,2)})
    ix={e:i for i,e in enumerate(edges)}
    D=S.zeros(len(edges),24)
    for r,(i,j) in enumerate(edges):
        for a in range(4):
            D[r,4*i+a]=-2*(points[j]-points[i])[a]
            D[r,4*j+a]=2*(points[j]-points[i])[a]
    old=R.setup
    try:
        R.setup=lambda d,k:(points,cells,edges,ix,D)
        p,c,e,D,K,hinges=R.test4(0)
    finally:
        R.setup=old
    B=S.zeros(len(hinges),len(edges))
    for r,(i,j,l) in enumerate(hinges):
        a=(p[j]-p[i]).dot(p[j]-p[i]); b=(p[l]-p[i]).dot(p[l]-p[i]); c=(p[l]-p[j]).dot(p[l]-p[j])
        for edge,x,y,z in [((i,j),a,b,c),((i,l),b,a,c),((j,l),c,a,b)]:
            B[r,ix[edge]]=(y+z-x)/8
    H=B.T*K
    assert H==H.T
    return edges,D,H


def run(last):
    p=[S.zeros(4,1)]+[S.eye(4)[:,i] for i in range(4)]+[S.Matrix(last)]
    affine=S.Matrix.vstack(S.ones(1,6),S.Matrix.hstack(*p)).nullspace()[0]
    affine=affine*S.ilcm(*[v.q for v in affine]); affine=affine/S.igcd(*list(affine))
    assert all(affine)
    plus=[i for i in range(6) if affine[i]>0]; minus=[i for i in range(6) if affine[i]<0]
    ea,Da,A=build(p,plus); eb,Db,B=build(p,minus)
    print('circuit',list(affine),'move',len(plus),len(minus),flush=True)
    if len(ea)!=len(eb):
        if len(ea)<len(eb):ea,eb,Da,Db,A,B=eb,ea,Db,Da,B,A
        v=[ea.index(e) for e in eb]; i=[j for j,e in enumerate(ea) if e not in eb]
        G=A.extract(i,i); C=A.extract(v,i)
        assert len(i)==1
        if G.det()==0:
            print("singular internal block (co-spherical test)", [ea[j] for j in i],flush=True)
            return
        delta=A.extract(v,v)-C*G.inv()*C.T-B
        print('internal edge',[ea[j] for j in i],'G',G[0,0], 'Gaussian magnitude squared',1/abs(G.det()), 'effective difference rank',delta.rank(),flush=True)
        assert delta==S.zeros(len(eb))
    else:
        assert ea==eb and Da==Db
        delta=A-B
        w=S.Matrix([affine[i]*affine[j] for i,j in ea]); assert w.T*Da==S.zeros(1,24)
        factor=delta[0,0]/w[0]**2
        assert delta==factor*w*w.T
        assert delta*Da==S.zeros(15,24)
        print('difference rank',delta.rank(),'coefficient',factor,'nonzero eigenvalue',S.trace(delta),'edge 01 difference',delta[0,0],flush=True)
        print('displacement rank',Da.rank(),'delta on gauge zero',True,flush=True)
        return factor

if __name__=='__main__':
    run([1,1,1,1])
    run([2,1,1,1])
    run([2,2,1,1])
    run([1,1,-1,-1])
    run([2,1,-1,-2])
