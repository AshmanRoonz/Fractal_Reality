import numpy as np
from scipy.special import expit
N=16;i,j=np.triu_indices(N,1)
def run(beta,K,J=.3,T=6000,R=16,seed=43,eta=.005,random_control=False):
 r=np.random.default_rng(seed); s=r.choice([-1.,1.],(R,N)); c=np.zeros((R,N,N)); W=np.ones((R,N,N)); W[:,np.arange(N),np.arange(N)]=0; W/=W.sum(2,keepdims=True); hist=[]; ws=[]
 for t in range(T):
  f=J*s+K*(W@s[:,:,None])[:,:,0]; s=np.where(r.random((R,N))<expit(2*f),1.,-1.)
  a=s if not random_control else r.choice([-1.,1.],(R,N)); c=(1-eta)*c+eta*a[:,:,None]*a[:,None,:]
  e=beta*c; e[:,np.arange(N),np.arange(N)]=-np.inf; e=np.exp(e-e.max(2,keepdims=True)); W=e/e.sum(2,keepdims=True)
  if t>=T//2:hist.append(s.copy());ws.append((W[:,i,j]+W[:,j,i])/2)
 return np.array(hist).transpose(1,0,2),np.array(ws).transpose(1,0,2)
def groups(w,th=2):
 p=list(range(N))
 def root(a):
  while p[a]!=a:a=p[a]
  return a
 for a,b in zip(i[w>th/(N-1)],j[w>th/(N-1)]):p[root(a)]=root(b)
 g=np.array([root(a) for a in range(N)]);return g[i]==g[j],sorted(np.unique(g,return_counts=True)[1],reverse=True)
def metric(h,ws,th=2):
 mask,sizes=groups(ws[:len(ws)//2].mean(0),th); m2,_=groups(ws[len(ws)//2:].mean(0),th); valid=mask.any() and (~mask).any();cor=(h[len(h)//2:,i]*h[len(h)//2:,j]).mean(0); jac=(mask&m2).sum()/(mask|m2).sum() if (mask|m2).any() else 0
 return valid,cor[mask].mean()-cor[~mask].mean() if valid else 0,jac,sizes
if __name__=='__main__':
 for K,beta in [(0.6,8),(.6,16),(1.,8),(1.,16),(1.5,8),(1.5,16),(2.,16),(1.,24),(1.5,24)]:
  h,w=run(beta,K); a=[metric(x,y) for x,y in zip(h,w)]; v=[x for x in a if x[0]]; print(K,beta,len(v),np.round(np.mean([x[1:3] for x in v],axis=0),3) if v else '-',[list(map(int,x[3])) for x in a[:3]],flush=True)
 for th in [1.5,2,3]:
  for ctrl in [False,True]:
   h,w=run(24,1.5,random_control=ctrl);a=[metric(x,y,th) for x,y in zip(h,w)];v=[x for x in a if x[0]];print('control',th,ctrl,len(v),np.round(np.mean([x[1:3] for x in v],axis=0),3) if v else '-',flush=True)
