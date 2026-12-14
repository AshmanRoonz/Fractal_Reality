"""Exact finite-N quantum measurement distributions for a toy Regge geometry.
Units: outer tetrahedron edge = 1. No gravity or continuum limit assumed.
Each commuting spin-Z observable contributes to a single radial edge-length
parameter. Product |+y> spins yield binomial distributions; GHZ gives two
perfectly correlated outcomes. H=(omega/2) sum X gives independent rotations.
"""
import numpy as np
from scipy.stats import binom
from scipy.special import comb
r0=np.sqrt(6)/4
delta=.02

def curvature(r):
    return 2*np.pi-3*np.arccos((r*r-.5)/(2*r*r-.5))

def stats(n,p=.5):
    j=np.arange(n+1); w=binom.pmf(j,n,p)
    r=r0+delta*(2*j/n-1); e=curvature(r)
    return np.sum(w*r),np.sqrt(np.sum(w*(r-np.sum(w*r))**2)),np.sum(w*e),np.sqrt(np.sum(w*(e-np.sum(w*e))**2))

print('N, mean r, SD r, mean deficit, SD deficit')
for n in [1,2,4,16,64,256,1024]: print(n,*['%.10g'%x for x in stats(n)])
e=curvature(np.array([r0-delta,r0+delta])); print('GHZ for all N',e, 'mean',e.mean(),'sd',e.std())
print('slope',24*np.sqrt(2),'scaled limiting sd',delta*24*np.sqrt(2))
print('rotation test at N=16,256: t, predicted classical deficit, quantum mean deficit, sd')
for n in [16,256]:
    for t in [0,np.pi/6,np.pi/3,np.pi/2]:
        p=(1+np.sin(t))/2
        _,_,mu,sd=stats(n,p)
        print(n,t,curvature(r0+delta*np.sin(t)),mu,sd)
# independent groups of fully correlated spins: m group averages exactly equal to
# an independent binomial with number of groups, not number of spins.
print('cluster test N=256: cluster size, effective independent groups, deficit SD')
for s in [1,4,16,64,256]: print(s,256//s,stats(256//s)[-1])
# exact matrix verification of spin commutators for modest N
X=np.array([[0,1],[1,0]],complex);Y=np.array([[0,-1j],[1j,0]],complex);Z=np.diag([1.,-1.]);I=np.eye(2)
def op_sum(A,n):
    S=np.zeros((2**n,2**n),complex)
    for i in range(n):
        a=np.ones((1,1))
        for j in range(n): a=np.kron(a,A if i==j else I)
        S+=a
    return S
for n in [1,2,4,8]:
    x,y,z=[op_sum(A,n)/n for A in [X,Y,Z]]
    C=z@x-x@z
    psi=np.array([1.])
    for i in range(n): psi=np.kron(psi,np.array([1,1j])/np.sqrt(2))
    assert np.max(abs(C-2j*y/n))<1e-12
    print('commutator',n,np.linalg.norm(C,2), np.vdot(psi,n*C@psi))
