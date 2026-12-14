import sympy as s
import numpy as np

# Two parallel nearest-neighbor chains, with onsite coupling g.
m1,m2,k1,k2,g,u,z=s.symbols('m1 m2 k1 k2 g u z', positive=True)
M=s.diag(m1,m2)
H=s.Matrix([[k1*u+g,-g],[-g,k2*u+g]])
P=s.expand((H-z*M).det())
A,B=s.symbols('A B')
ser=s.Poly(s.expand(P.subs(z,A*u+B*u**2)),u)
ansA=s.solve(ser.coeff_monomial(u),A)[0]
ansB=s.factor(s.solve(ser.coeff_monomial(u**2).subs(A,ansA),B)[0])
print('det:',P)
print('acoustic slope:',ansA,'quadratic:',ansB)
assert s.simplify(ansA-(k1+k2)/(m1+m2))==0
assert s.simplify(ansB+(k1*m2-k2*m1)**2/(g*(m1+m2)**3))==0
print('gap squared:',s.solve(P.subs(u,0),z))
print('numerical example: masses=(1,3), springs=(1,12), a=1')
for gg in [0.1,1,10]:
 print('g =',gg)
 for p in [0.001,0.01,0.1,0.5,1.0]:
  U=4*np.sin(p/2)**2
  h=np.array([[U+gg,-gg],[-gg,12*U+gg]])
  ms=np.diag([1,1/np.sqrt(3)])
  vals,vec=np.linalg.eigh(ms@h@ms)
  phys=ms@vec[:,0]
  print(f' p={p:.3f} phase={np.sqrt(vals[0])/p:.8f} upper={np.sqrt(vals[1]):.8f} ratio={phys[1]/phys[0]:.8f}')
print('expected common speed',np.sqrt(13/4))
# Nested integration in the locked limit: mass and stiffness add.
parts=[(1,1),(3,12),(2,18),(4,4)]
def merge(a,b): return (a[0]+b[0],a[1]+b[1])
left=merge(merge(parts[0],parts[1]),merge(parts[2],parts[3]))
right=merge(parts[0],merge(parts[1],merge(parts[2],parts[3])))
assert left==right==(10,35)
print('recursive locked aggregate:',left,'speed squared:',s.Rational(left[1],left[0]))
# N-field generalization: connected coupling graph has one uniform zero mode.
L=s.Matrix([[2,-1,-1,0],[-1,2,0,-1],[-1,0,2,-1],[0,-1,-1,2]])
assert L.rank()==3 and L*s.ones(4,1)==s.zeros(4,1)
print('connected 4-field coupling eigenvalues:', L.eigenvals())
