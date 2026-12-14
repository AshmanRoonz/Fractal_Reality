"""Experiment 29: exact algebra of quadratic massless tensor action.
Flat metric signature (-,+,+,+); derivative symbol k (overall Fourier sign irrelevant).
No numerical field evolution or microscopic emergence is claimed.
"""
import sympy as s
import json
from pathlib import Path
from itertools import combinations_with_replacement
eta=s.diag(-1,1,1,1)
pairs=list(combinations_with_replacement(range(4),2))
H=s.symbols('h0:10'); h=s.zeros(4)
for x,(i,j) in zip(H,pairs): h[i,j]=h[j,i]=x
tr=s.trace(eta*h)

def matrices(k):
    k=s.Matrix(k); ku=eta*k; k2=(k.T*ku)[0]; v=h*ku
    terms=[k2*s.trace(eta*h*eta*h),(v.T*eta*v)[0],(ku.T*h*ku)[0]*tr,k2*tr**2]
    K=[s.hessian(t,H)/2 for t in terms]
    G=s.Matrix([[k[i]*int(j==a)+k[j]*int(i==a) for a in range(4)] for i,j in pairs])
    return K,G

def stackcols(ms): return s.Matrix.hstack(*[s.Matrix(list(m)) for m in ms])
ks=[[2,1,0,0],[1,2,3,0],[3,1,2,4],[1,1,0,0],[5,3,4,0],[0,1,2,3]]
blocks=[]
for k in ks:
    K,G=matrices(k)
    blocks.append(stackcols([M*G for M in K]))
constraints=s.Matrix.vstack(*blocks)
ns=constraints.nullspace(); coeff=[int(v/ns[0][0]) for v in ns[0]]
# symbolic polynomial identity for all k, not only sampled values
K,G=matrices(s.symbols('k0:4')); Kfp=sum((a*b for a,b in zip(coeff,K)),s.zeros(10)); identity=all(s.expand(x)==0 for x in Kfp*G)
rows=[]
for k in [[2,0,0,0],[0,1,0,0],[3,1,2,4],[1,1,0,0],[5,3,4,0],[3,1,2,2],[13,3,4,12],[1,0,0,-1]]:
    K,G=matrices(k); M=sum((a*b for a,b in zip(coeff,K)),s.zeros(10)); kr=M.rank(); gr=G.rank(); rows.append({'k':k,'k_squared':int((s.Matrix(k).T*eta*s.Matrix(k))[0]),'rank':kr,'kernel_dimension':10-kr,'gauge_dimension':gr,'quotient_dimension':10-kr-gr})
# explicit plus and cross for wave along z
K,G=matrices([1,0,0,1]); M=sum((a*b for a,b in zip(coeff,K)),s.zeros(10)); plus=s.Matrix([int((i,j)==(1,1))-int((i,j)==(2,2)) for i,j in pairs]); cross=s.Matrix([int((i,j)==(1,2)) for i,j in pairs]); tt=all(x==0 for x in M*plus) and all(x==0 for x in M*cross); span=s.Matrix.hstack(G,plus,cross).rank()
# Gauge variation of hT and trace h trace T. Conserved T for timelike k=(1,0,0,0), T11=1.
k=s.Matrix([1,0,0,0]); T=s.diag(0,1,0,0); xi=s.Matrix([1,0,0,0]); dh=k*xi.T+xi*k.T
source=[s.trace(eta*dh*eta*T),s.trace(eta*dh)*s.trace(eta*T)]
# test gauge breaking of single coefficient, exact rank of gauge response for generic k
K,G=matrices([3,1,2,4]); broken=Kfp.subs(dict(zip(s.symbols('k0:4'),[3,1,2,4])))+K[3]/100
out={'coefficient_order':['k^2 h:h','divergence squared','double contraction times trace','k^2 trace squared'],'sample_momenta':ks,'constraint_rank':constraints.rank(),'nullspace_dimension':len(ns),'coefficients':coeff,'symbolic_gauge_identity':identity,'mode_tests':rows,'plus_cross_solve':bool(tt),'gauge_plus_cross_span_rank':span,'trace_source_variation':[int(x) for x in source],'gauge_breaking_rank_for_1_percent_trace_coefficient_shift':(broken*G).rank()}
assert identity and coeff==[1,-2,2,-1] and span==6 and tt
assert all(r['quotient_dimension']==(2 if r['k_squared']==0 else 0) for r in rows)
p=Path(__file__).with_name('circumpunct_gauge_results.json'); p.write_text(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
