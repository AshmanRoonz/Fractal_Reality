"""Z3 curvature with annealed binary link softness. Fixed active count,
neutral total flux. Adjacent swaps are realizable via a shared-link change.
Softness is marginalized (fast equilibrium). Periodic square lattice."""
import numpy as np, csv, time
from numba import njit
from pathlib import Path
from scipy.ndimage import label
@njit
def evolve(q,K,sweeps,seed):
    np.random.seed(seed); L=q.shape[0]
    for _ in range(sweeps*L*L):
        x=np.random.randint(L); y=np.random.randint(L); d=np.random.randint(4)
        u=(x+(d==0)-(d==1))%L; v=(y+(d==2)-(d==3))%L
        a=q[x,y]; b=q[u,v]
        if a==b: continue
        na=int(a!=0); nb=int(b!=0)
        if na!=nb:
            sa=int(q[(x+1)%L,y]!=0)+int(q[(x-1)%L,y]!=0)+int(q[x,(y+1)%L]!=0)+int(q[x,(y-1)%L]!=0)-nb
            sb=int(q[(u+1)%L,v]!=0)+int(q[(u-1)%L,v]!=0)+int(q[u,(v+1)%L]!=0)+int(q[u,(v-1)%L]!=0)-na
            delta=(nb-na)*(sa-sb)
            if delta<0 and np.random.random()>=np.exp(K*delta): continue
        q[x,y]=b; q[u,v]=a
    return q
@njit
def largest(q):
    L=q.shape[0]; seen=np.zeros((L,L),np.uint8); best=0; stack=np.empty((L*L,2),np.int64)
    for x in range(L):
      for y in range(L):
        if q[x,y]==0 or seen[x,y]: continue
        seen[x,y]=1; stack[0,0]=x; stack[0,1]=y; top=1; count=0
        while top:
          top-=1; a,b=stack[top]; count+=1
          for d in range(4):
            u=(a+(d==0)-(d==1))%L; v=(b+(d==2)-(d==3))%L
            if q[u,v]!=0 and not seen[u,v]:
              seen[u,v]=1; stack[top,0]=u; stack[top,1]=v; top+=1
        best=max(best,count)
    return best

def measure(q):
    n=(q!=0).astype(float); rho=n.mean()
    nn=sum(np.mean(n*np.roll(n,1,axis=i)) for i in (0,1))/2
    block=q.reshape(q.shape[0]//3,3,q.shape[1]//3,3).sum(axis=(1,3))%3
    return np.array([nn/rho,largest(q)/n.sum(),np.mean(block!=0)])

def reconstruct(q):
    L=q.shape[0]; X=np.zeros_like(q); Y=np.zeros_like(q)
    for i in range(L-1): Y[i+1]=(Y[i]+q[i])%3
    r=q[-1].astype(int)+Y[-1].astype(int)
    for j in range(L-1): X[-1,j+1]=(int(X[-1,j])-r[j])%3
    curl=(X+np.roll(Y,-1,axis=0)-np.roll(X,-1,axis=1)-Y)%3
    assert np.array_equal(curl,q%3)
    return X,Y

def run():
    rows=[]; base=Path(__file__).parent; start=time.time()
    for L in (24,36):
      for rep in range(10):
        rng=np.random.default_rng(10000+100*L+rep)
        N=2*round(L*L*.25/2); initial=np.zeros(L*L,np.int8); initial[:N//2]=1; initial[N//2:N]=-1; rng.shuffle(initial); initial=initial.reshape(L,L)
        for g in (0.,2.,3.,4.):
          K=2*np.log(np.cosh(g/2)); q=initial.copy()
          evolve(q,K,1600,100000+1000*L+rep)
          samples=[]; corr=[]
          for k in range(8):
            n=q!=0; evolve(q,K,100,200000+10000*k+100*L+rep)
            rho=n.mean(); corr.append(((n*(q!=0)).mean()-rho*rho)/(rho*(1-rho)))
            samples.append(measure(q))
          assert (q!=0).sum()==N and q.sum()==0
          reconstruct(q)
          vals=np.mean(samples,axis=0)
          rows.append(dict(L=L,rep=rep,g=g,K=K,density=N/(L*L),neighbor_active=vals[0],largest_fraction=vals[1],nonzero_block_holonomy=vals[2],soft_00=1/(1+np.exp(g)),soft_11=1/(1+np.exp(-g)),autocorr100=np.mean(corr)))
          if L==36 and rep==0: np.save(base/f'rtm_curvature_feedback_g{int(g)}.npy',q)
      print('Completed L=',L,flush=True)
    with open(base/'rtm_curvature_feedback_results.csv','w') as f:
      w=csv.DictWriter(f,fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    for L in (24,36):
      for g in (0.,2.,3.,4.):
        r=[x for x in rows if x['L']==L and x['g']==g]
        print(L,g,' '.join(f'{k}={np.mean([x[k] for x in r]):.4f} +/-{np.std([x[k] for x in r],ddof=1)/np.sqrt(len(r)):.4f}' for k in ('K','neighbor_active','largest_fraction','nonzero_block_holonomy','soft_00','soft_11','autocorr100')))
    print(f'Completed {len(rows)} simulations in {time.time()-start:.2f} seconds; all flux/link reconstruction checks passed.')
if __name__=='__main__': run()
