import numpy as np, csv
rng=np.random.default_rng(20261211)
# Six-node octahedral graph
A=np.ones((6,6))-np.eye(6)
for i in range(0,6,2): A[i,i+1]=A[i+1,i]=0
L=np.diag(A.sum(1))-A
w,V=np.linalg.eigh(L); B=V[:,1:]; S=B.T@L@B; D=S-np.trace(S)/5*np.eye(5)
print('L spectrum',w,'centered',np.linalg.eigvalsh(D),'quartic normalized',np.trace(D@D@D@D)/np.trace(D@D)**2)
# Traceless Hermitian generators normalized to trace T^2=1
T=[]
for i in range(5):
 for j in range(i+1,5):
  X=np.zeros((5,5),complex); X[i,j]=X[j,i]=1/np.sqrt(2); T.append(X)
  X=np.zeros((5,5),complex); X[i,j]=-1j/np.sqrt(2); X[j,i]=1j/np.sqrt(2); T.append(X)
for k in range(1,5):
 X=np.zeros((5,5),complex); X[np.arange(k),np.arange(k)]=1; X[k,k]=-k; T.append(X/np.sqrt(k*(k+1)))
T=np.array(T); C=T@D-D@T; M=np.einsum('aij,bij->ab',C.conj(),C).real
print('commutator spectrum',np.linalg.eigvalsh(M))
def normal(x):
 x=x-x.mean(axis=1,keepdims=True); return x/np.linalg.norm(x,axis=1,keepdims=True)
def optimize(n,beta,starts=512,steps=2200):
 x=normal(rng.normal(size=(starts,n)))
 for _ in range(steps):
  grad=4*x**3+3*beta*x**2
  grad-=grad.mean(1,keepdims=True); grad-=np.sum(grad*x,axis=1,keepdims=True)*x
  x=normal(x-.08*grad)
 xs=np.sort(x,axis=1); gaps=np.diff(xs,axis=1); groups=[tuple(np.diff(np.r_[-1,np.where(g>1e-4)[0],n-1])) for g in gaps]
 energies=np.sum(x**4+beta*x**3,axis=1)
 rows=[]
 for group in sorted(set(groups)):
  idx=np.array([g==group for g in groups]); rows.append([n,beta,'+'.join(map(str,group)),int(idx.sum()),float(energies[idx].min()),float(energies[idx].max())])
 return rows
rows=[]
for n,b in [(n,0) for n in range(3,9)]+[(5,b) for b in [.1,.3,.5,.8,1.,1.5,2.]]:
 r=optimize(n,b); rows+=r; print(r)
with open('/mnt/data/rtm_spectral_selection_results.csv','w') as f:
 wr=csv.writer(f); wr.writerow(['dimension','cubic_coefficient','ordered_multiplicities','count','min_energy','max_energy']); wr.writerows(rows)
