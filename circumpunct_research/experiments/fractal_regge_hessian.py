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

def test4(k):
 p,cells,edges,ix,D=setup(4,k)
 hinges=sorted(set(t for c in cells for t in combinations(c,3) ))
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
 return p,cells,edges,D,K,hinges

def build(k):
 p,cells,edges,D,K,hinges=test4(k)
 ix={e:i for i,e in enumerate(edges)}
 B=S.zeros(len(hinges),len(edges))
 for r,(i,j,l) in enumerate(hinges):
  a=(p[j]-p[i]).dot(p[j]-p[i]); b=(p[l]-p[i]).dot(p[l]-p[i]); c=(p[l]-p[j]).dot(p[l]-p[j])
  for e,x,y,z in [((i,j),a,b,c),((i,l),b,a,c),((j,l),c,a,b)]:B[r,ix[e]]=(y+z-x)/8
 # K is deficit/exterior angle derivative divided by 2A. B=d(A^2)/dq.
 # H=B.T*K is the angle-derivative part of Hessian of +sum A*angle.
 # Omitted boundary-only area Hessian is identical on coarse and fine mesh.
 H=B.T*K
 bd=[i for i,e in enumerate(edges) if max(e)<5]; it=[i for i,e in enumerate(edges) if max(e)>=5]
 D=D[:,20:]
 # Retain one edge to an earlier vertex per inserted vertex; fix the other four.
 free=[max(i for i,e in enumerate(edges) if max(e)==a) for a in range(5,len(p))]
 fixed=[i for i in it if i not in free]
 return H,bd,it,D,free,fixed

if __name__=='__main__':
 H0,*_=build(0)
 for k in (1,2):
  H,bd,it,D,free,fixed=build(k)
  I=H.extract(it,it); G=H.extract(free,free); C=H.extract(bd,free); B=H.extract(bd,bd)
  assert H==H.T
  assert H*D==S.zeros(H.rows,D.cols)
  assert D.extract(fixed,range(D.cols)).rank()==D.cols
  assert I.rank()==len(free)
  assert G.det()!=0
  effective=B-C*G.inv()*C.T
  assert effective==H0
  print('depth',k,'interior_edges',len(it),'gauge',D.cols,'rank',I.rank(),'slice_det',G.det(),'Schur exact',effective==H0,flush=True)
  print('leading minor signs',[S.sign(G[:i,:i].det()) for i in range(1,G.rows+1)],flush=True)
  if k==1:print('interior characteristic polynomial',I.charpoly().as_expr().factor(),flush=True)
