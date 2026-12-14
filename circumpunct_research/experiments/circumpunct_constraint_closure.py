"""Test ADM-type constraint closure on periodic conformal spatial metrics.
Units: kinetic prefactor 1; transverse coordinate volume 1.
Momentum is a contravariant weight-one density.  This evaluates the
lapse-derivative part of the full functional Poisson bracket (all local
terms cancel under antisymmetrization). Not a spacetime evolution solver.
"""
import numpy as np
import sympy as sp
b, A, B = sp.symbols('beta A B', real=True)
# contraction with (h^ij Lap N - Hess^ij N), in dimension three
# trace term coefficient (1-3b)+b = 1-2b
print('trace coefficient:',sp.expand(1-3*b+b))
print('root:',sp.solve(1-2*b,b))

def test(seed, beta, alpha=1., n=4096, flat=False):
    rng=np.random.default_rng(seed)
    x=np.arange(n)*2*np.pi/n
    def trig():
        a,c=rng.normal(size=(2,4))*.2
        k=np.arange(1,5)[:,None]; z=k*x
        return (1+np.sum(a[:,None]*np.cos(z)+c[:,None]*np.sin(z),axis=0),
                np.sum(k*(-a[:,None]*np.sin(z)+c[:,None]*np.cos(z)),axis=0),
                -np.sum(k*k*(a[:,None]*np.cos(z)+c[:,None]*np.sin(z)),axis=0))
    q,qp,_=trig(); q=(q-1)*.4; qp=qp*.4
    if flat: q*=0;qp*=0
    p,dp=zip(*[(v,w) for v,w,_ in [trig(),trig(),trig()]])
    p=np.array(p);dp=np.array(dp)
    N,Np,Npp=trig(); M,Mp,Mpp=trig()
    h=np.exp(2*q); hi=1/h
    tr=h*p.sum(axis=0); trp=h*(dp.sum(axis=0)+2*qp*p.sum(axis=0))
    # Covariant Hessians of lapse, diagonal components (coordinate x only)
    hn=np.array([Npp-qp*Np,qp*Np,qp*Np]); hm=np.array([Mpp-qp*Mp,qp*Mp,qp*Mp])
    lapn=hi*hn.sum(axis=0); lapm=hi*hm.sum(axis=0)
    # Direct contraction of functional derivatives; no integration by parts.
    # dH/dpi_ij = 2N/sqrt(hdet)*(h^2*pi^ij-beta*pi*h)
    # dH/dh_ij derivative part = alpha*sqrt(hdet)*(hi*lap - hi^2*hess)
    kin=h*h*p-beta*tr*h
    direct=2*alpha*np.sum(kin*(M*(hi*lapn-hi*hi*hn)-N*(hi*lapm-hi*hi*hm)),axis=0)
    # D_i pi^ix = d_x pi^xx + Gamma^x_jk pi^jk (weight 1 cancels trace Gamma)
    div=dp[0]+qp*(p[0]-p[1]-p[2])
    w=N*Mp-M*Np
    d=-2*div*w
    # density trace derivative: partial pi - Gamma^j_jx*pi
    extra=2*alpha*(1-2*beta)*hi*(trp-3*qp*tr)*w
    integ=lambda y: np.mean(y)*2*np.pi
    return integ(direct), alpha*integ(d), integ(extra)

for beta in [0.,.25,.5,.75,1.]:
    cases=np.array([test(s,beta) for s in range(20)])
    print(f'beta={beta:4.2f} max identity error={np.max(np.abs(cases[:,0]-cases[:,1]-cases[:,2])):.3e} max residual vs D={np.max(np.abs(cases[:,0]-cases[:,1])):.8f}')
# Explicit flat momentum-constraint-zero example: pi=diag(0,cos x,cos x), N=1,M=cos x.
x=sp.symbols('x',real=True)
res=sp.integrate(2*(1-2*b)*(-2*sp.sin(x))*(-sp.sin(x)),(x,0,2*sp.pi))
print('flat D=0 example residual:',res)
# On-shell counterexample to standard D closure for beta=1: pi=diag(0,cos x,0), R=Lambda=0
print('beta=1 on-shell example residual:',sp.integrate(2*(1-2)*sp.sin(x)**2,(x,0,2*sp.pi)))
# Matter sector: H_a = 1/2 int N (A*pi^2/sqrt h+B*sqrt h*h^ij du_i du_j)+potential.
# Independent functional variation in periodic flat x geometry.
u=sp.sin(x)+sp.cos(2*x)/3; p=sp.cos(x)+sp.sin(3*x)/4; N=1+sp.sin(x); M=sp.cos(2*x)
du=sp.diff(u,x)
br=A*B*p*(N*sp.diff(M*du,x)-M*sp.diff(N*du,x))
ref=A*B*p*du*(N*sp.diff(M,x)-M*sp.diff(N,x))
print('matter bracket identity:',sp.simplify(sp.expand(br-ref)))
assert sp.simplify(sp.expand(br-ref)) == 0
print('matter bracket coefficient:',sp.factor(A*B))
