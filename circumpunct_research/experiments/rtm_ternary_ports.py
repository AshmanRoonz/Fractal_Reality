import itertools as it
import numpy as np
import csv
from pathlib import Path
root=Path(__file__).parent
# coordinates: incoming/outgoing at each of three distinguishable orders
edges=list(it.combinations(range(6),2))
perms=[]
for p in it.permutations(range(3)):
 for f in it.product(range(2),repeat=3):
  perms.append((tuple(2*p[i//2]+((i%2)^f[i//2]) for i in range(6)), len(set(f))==1))
# group action on edge bits
maps=[([edges.index(tuple(sorted((p[i],p[j])))) for i,j in edges],global_flip) for p,global_flip in perms]
rows=[]
for bits in range(1<<15):
 def invariant(m): return all(((bits>>i)^(bits>>j))&1==0 for i,j in enumerate(m))
 if not all(invariant(m) for m,g in maps if g):continue
 full=all(invariant(m) for m,g in maps)
 A=np.zeros((6,6))
 for k,(i,j) in enumerate(edges):
  if bits>>k&1:A[i,j]=A[j,i]=1
 L=np.diag(A.sum(1))-A
 ev=np.round(np.linalg.eigvalsh(L),9); vals,counts=np.unique(ev,return_counts=True)
 rows.append(dict(within=int(A[0,1]),cross_same=int(A[0,2]),cross_opposite=int(A[0,3]),independent_reversal=full,connected=counts[0]==1,spectrum=';'.join(map(str,ev)),multiplicities=';'.join(map(str,counts))))
with open(root/'rtm_ternary_ports_graphs.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('Global reversal+role permutations:',len(rows),'connected:',sum(r['connected'] for r in rows))
print('Independent reversals+role permutations:',sum(r['independent_reversal'] for r in rows),'connected:',sum(r['independent_reversal'] and r['connected'] for r in rows))
for r in sorted(rows,key=lambda r:(r['within'],r['cross_same'],r['cross_opposite'])):print(r)
# exact orthonormal decomposition in even/odd spaces
s=np.ones(6)/np.sqrt(6)
B=np.array([[1,1,-1,-1,0,0],[1,1,1,1,-2,-2]],float);B/=np.linalg.norm(B,axis=1)[:,None]
F=np.kron(np.eye(3),np.array([[1,-1]])/np.sqrt(2))
Q=np.vstack([s,B,F]);assert np.max(abs(Q@Q.T-np.eye(6)))<1e-14
rng=np.random.default_rng(82); X=rng.exponential(size=(10000,6));Z=X@Q.T
print('Roundtrip max error',np.max(abs(Z@Q-X)))
# remove common even mode versus enforce steady-state balance
X0=X-X.mean(axis=1,keepdims=True); sign=np.tile([1.,-1.],3); Xb=X-(X@sign)[:,None]*sign/6
for name,Y in [('all',X),('remove_common',X0),('zero_net_flow',Xb),('both',X0-(X0@sign)[:,None]*sign/6)]:
 print(name,'rank',np.linalg.matrix_rank(Y),'even rank',np.linalg.matrix_rank(Y@Q[:3].T,tol=1e-9),'odd rank',np.linalg.matrix_rank(Y@Q[3:].T,tol=1e-9))
