import sympy as S
from itertools import combinations
from collections import defaultdict
Q=S.Rational

def setup(d,k):
 p=[S.zeros(d,1)]+[S.eye(d)[:,i] for i in range(d)]
 cells=[tuple(range(d+1))]
 for _ in range(k):
  new=[]
  for c in cells:
   a=len(p);p.append(sum((p[i] for i in c),S.zeros(d,1))/(d+1))
   new.extend(tuple(sorted(f+(a,))) for f in combinations(c,d))
  cells=new
 edges=sorted(set(e for c in cells for e in combinations(c,2)))
 ix={e:i for i,e in enumerate(edges)}
 D=S.zeros(len(edges),d*len(p))
 for r,(i,j) in enumerate(edges):
  for a in range(d):D[r,d*i+a]=-2*(p[j]-p[i])[a];D[r,d*j+a]=2*(p[j]-p[i])[a]
 return p,cells,edges,ix,D

def test2(k):
 p,cells,edges,ix,D=setup(2,k)
 K=S.zeros(len(p)-3,len(edges))
 for c in cells:
  area=abs(S.det(S.Matrix.hstack(p[c[1]]-p[c[0]],p[c[2]]-p[c[0]])))/2
  for i in c:
   if i<3:continue
   j,l=[v for v in c if v!=i]
   e=[tuple(sorted(z)) for z in [(j,l),(i,j),(i,l)]]
   a,b,c2=[(p[x]-p[y]).dot(p[x]-p[y]) for x,y in e]
   for e_,v in zip(e,[-1/(4*area),(b-c2+a)/(8*area*b),(c2-b+a)/(8*area*c2)]):K[i-3,ix[e_]]+=v
 return p,cells,edges,D,K

# derivative of dihedral angle at edge 01, divided by sqrt(s01)
syms=S.symbols('a b c d e f', positive=True)
a,b,c,d,e,f=syms # 01,02,03,12,13,23
uv=(a+b-d)/2;uw=(a+c-e)/2;vw=(b+c-f)/2
P=b-uv**2/a;Qq=c-uw**2/a;M=vw-uv*uw/a
# deficit derivative / edge length = expression divided by absolute tetrahedron determinant
numer=[S.factor(S.diff(M,x)-M/2*(S.diff(P,x)/P+S.diff(Qq,x)/Qq)) for x in syms]

def test3(k):
 p,cells,edges,ix,D=setup(3,k)
 interior=[e for e in edges if max(e)>=4]
 K=S.zeros(len(interior),len(edges));ki={e:i for i,e in enumerate(interior)}
 for cell in cells:
  for i,j in combinations(cell,2):
   if (i,j) not in ki:continue
   k,l=[v for v in cell if v not in (i,j)]
   ee=[tuple(sorted(z)) for z in [(i,j),(i,k),(i,l),(j,k),(j,l),(k,l)]]
   lengths=[(p[x]-p[y]).dot(p[x]-p[y]) for x,y in ee]
   det=abs(S.det(S.Matrix.hstack(p[j]-p[i],p[k]-p[i],p[l]-p[i])))
   for e_,v in zip(ee,numer):K[ki[(i,j)],ix[e_]]+=v.subs(dict(zip(syms,lengths)),simultaneous=True)/det
 return p,cells,edges,D,K
for d,fun,maxk in [(2,test2,3),(3,test3,2)]:
 for k in range(maxk+1):
  p,c,e,D,K=fun(k)
  rd=D.rank();rk=K.rank()
  print(d,k,len(p),len(c),len(e),K.rows,rd,rk,'KDzero',K*D==S.zeros(K.rows,D.cols),'exact',rd+rk==len(e),flush=True)
  if d==3 and k==1:
   print('3D K rank and nonzero sample', K[0,:],flush=True)

# Four-dimensional analogue: triangle hinges, 4-simplex dihedral angles.
# Form Gram matrix for 4 vectors from the first hinge vertex. Project the
# last two vectors perpendicular to the 2-dimensional hinge. The derivative
# of deficit divided by sqrt(det(hinge Gram)) is rational.

def test4(k):
 p,cells,edges,ix,D=setup(4,k)
 hinges=sorted(set(t for c in cells for t in combinations(c,3) if max(t)>=5))
 K=S.zeros(len(hinges),len(edges));ki={t:i for i,t in enumerate(hinges)}
 for c in cells:
  for t in combinations(c,3):
   if t not in ki:continue
   order=list(t)+[i for i in c if i not in t]
   v=[p[i]-p[order[0]] for i in order[1:]]
   G=S.Matrix(4,4,lambda i,j:v[i].dot(v[j]))
   U=G[:2,:2]; V=G[:2,2:]; W=G[2:,2:]; T=U.inv()*V
   Z=W-V.T*T; P,Q_,M=Z[0,0],Z[1,1],Z[0,1]
   det=abs(S.det(S.Matrix.hstack(*v)))
   for i,j in combinations(range(5),2):
    dG=S.zeros(4)
    if i==0:
     for l in range(4):dG[j-1,l]+=Q(1,2);dG[l,j-1]+=Q(1,2)
    else:dG[i-1,j-1]=dG[j-1,i-1]=-Q(1,2)
    dU=dG[:2,:2];dV=dG[:2,2:];dW=dG[2:,2:]
    dZ=dW-dV.T*T-T.T*dV+T.T*dU*T
    K[ki[t],ix[tuple(sorted((order[i],order[j])))]]+=(dZ[0,1]-M/2*(dZ[0,0]/P+dZ[1,1]/Q_))/det
 return p,cells,edges,D,K
for k in range(3):
 p,c,e,D,K=test4(k)
 rd=D.rank();rk=K.rank()
 print(4,k,len(p),len(c),len(e),K.rows,rd,rk,'KDzero',K*D==S.zeros(K.rows,D.cols),'exact',rd+rk==len(e),flush=True)
