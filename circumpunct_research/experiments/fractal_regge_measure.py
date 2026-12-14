"""Exact finite-dimensional gauge-slice and Gaussian composition checks.
Requires sympy and fractal_regge_hessian.py in the same directory.
Euclidean flat 4-simplex, squared-edge variables, angle Hessian convention
of companion script. Not a continuum quantum-gravity measure.
"""
import sympy as S
import fractal_regge_hessian as R
from itertools import combinations

def check(k):
 H,bd,it,D,free,fixed=R.build(k)
 I=H.extract(it,it); J=D.extract(it,range(D.cols)); n=I.rank()
 pdet=S.factor(I.charpoly().all_coeffs()[n]*(-1)**n)
 metric_det=S.factor((J.T*J).det())
 target=S.cancel(metric_det/pdet)
 print('depth',k,'rank',n,'pdet',pdet,'gauge_gram',metric_det,'weight_squared',target,flush=True)
 # Select one free edge per inserted vertex, first vs last, keeping all others fixed.
 _,_,edges,_,_=R.setup(4,k)
 choices=[[min(i for i in it if max(edges[i])==a) for a in range(5,5+D.cols//4)], free]
 for free_ in choices:
  fixed_=[i for i in it if i not in free_]
  fp=abs(D.extract(fixed_,range(D.cols)).det()); G=H.extract(free_,free_)
  assert fp!=0 and G.det()!=0
  ratio=S.cancel(fp**2/G.det())
  assert ratio==target
  print(' slice',free_,'FP',fp,'detG',G.det(),'ratio',ratio,'positive',all(G[:i,:i].det()>0 for i in range(1,n+1)),flush=True)
 return target

def position_test():
 old=R.setup
 for w in [(S.Rational(1,5),)*5,(S.Rational(1,3),)+(S.Rational(1,6),)*4,(S.Rational(1,10),S.Rational(2,5),S.Rational(1,5),S.Rational(1,5),S.Rational(1,10))]:
  def setup(d,k):
   p,c,e,ix,D=old(d,k); assert k==1 and d==4
   p[5]=sum((w[i]*p[i] for i in range(5)),S.zeros(d,1))
   for r,(i,j) in enumerate(e):
    for a in range(d):D[r,d*i+a]=-2*(p[j]-p[i])[a];D[r,d*j+a]=2*(p[j]-p[i])[a]
   return p,c,e,ix,D
  R.setup=setup
  H,bd,it,D,free,fixed=R.build(1); I=H.extract(it,it); J=D.extract(it,range(D.cols)); G=H.extract(free,free)
  assert H*D==S.zeros(H.rows,D.cols)
  fp=abs(D.extract(fixed,range(D.cols)).det())
  ratio=S.cancel(fp**2/G.det()); assert ratio==S.cancel((J.T*J).det()/S.trace(I))
  assert H.extract(bd,bd)-H.extract(bd,free)*G.inv()*H.extract(free,bd)==coarse
  print('position',w,'detG',G.det(),'FP',fp,'weight_squared',ratio,flush=True)
 R.setup=old

if __name__=='__main__':
 coarse=R.build(0)[0]
 check(1);check(2);position_test()

def composition_test():
 old=R.setup
 p,cells,*_=old(4,1)
 product=S.Integer(1)
 for cell in cells:
  vertices=[p[i] for i in cell]
  def setup(d,k):
   q,c,e,ix,D=old(d,k); assert (d,k)==(4,1)
   q=vertices+[sum(vertices,S.zeros(4,1))/5]
   for r,(i,j) in enumerate(e):
    for a in range(d):D[r,d*i+a]=-2*(q[j]-q[i])[a];D[r,d*j+a]=2*(q[j]-q[i])[a]
   return q,c,e,ix,D
  R.setup=setup
  H,bd,it,D,free,fixed=R.build(1)
  G=H.extract(free,free); fp=abs(D.extract(fixed,range(D.cols)).det())
  weight=S.cancel(fp**2/G.det());product*=weight
  print(' child',cell,'weight_squared',weight,flush=True)
 R.setup=old
 parent=S.Rational(128,125)
 global_weight=S.Rational(36028797018963968,234289112651348114013671875)
 assert S.cancel(parent*product)==global_weight
 print('composition exact',S.cancel(parent*product)==global_weight,'child product',product,flush=True)

if __name__=='__main__':
 composition_test()
