import numpy as np
from scipy.sparse.linalg import expm_multiply
from scipy.linalg import svdvals
import csv

# Levels are abstract hierarchical ranks, not assumed spatial dimensions.
N=31; levels=[np.arange(2**k-1,2**(k+1)-1) for k in range(5)]
E=np.zeros((N,N))
for p in range(15): E[2*p+1:2*p+3,p]=1/np.sqrt(2)
C=E.T
K=E-C
root=np.eye(N)[:,0]
contrast=(np.eye(N)[:,1]-np.eye(N)[:,2])/np.sqrt(2)
t=np.linspace(0,20,2001)
def evolve(K,u): return expm_multiply(K,u,start=t[0],stop=t[-1],num=len(t),endpoint=True)
a=evolve(K,root); b=evolve(K,contrast); mix=evolve(K,(root+contrast)/np.sqrt(2))
E2=E.copy(); E2[1,0]*=1.1
c=evolve(E2-E2.T,contrast)
# Break symmetry within just one subtree, not only at root.
E3=E.copy(); E3[3,1]*=1.1
d=evolve(E3-E3.T,contrast)
p=np.stack([(a[:,ix]**2).sum(axis=1) for ix in levels],axis=1)
print('norm error', max(np.max(abs((u*u).sum(axis=1)-1)) for u in [a,b,mix,c,d]))
print('root symmetric contrast max',abs(b[:,0]).max(), 'root mismatch case', abs(c[:,0]).max(), 'within subtree',abs(d[:,0]).max())
print('mixed root error',np.max(abs(mix[:,0]-a[:,0]/np.sqrt(2))))
print('max level populations',p.max(axis=0),'times',t[p.argmax(axis=0)])
print('contrast level populations max', [(b[:,ix]**2).sum(axis=1).max() for ix in levels])
for x in [0,1,2,3,4,5,6,8,10]: print(x, p[round(x*100)].round(4))
with open('/mnt/data/circumpunct_dual_operators.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['time',*[f'center_initial_rank_{k}_norm_squared' for k in range(5)],'contrast_center_norm_squared','asymmetric_contrast_center_norm_squared','subtree_asymmetric_contrast_center_norm_squared','mixed_center_norm_squared']);w.writerows(np.column_stack([t,p,b[:,0]**2,c[:,0]**2,d[:,0]**2,mix[:,0]**2]))
