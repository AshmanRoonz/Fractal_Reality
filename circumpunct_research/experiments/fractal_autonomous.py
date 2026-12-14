import numpy as np
from itertools import combinations

def run(seed, duplicate=False, dedup=False):
    rng=np.random.default_rng(seed)
    n=12000; truth=rng.choice([-1,1],n)
    r=np.array([.94,.84,.72,.61,.55])
    rr=np.tile(r,(n,1)); rr[n//2:]=r[::-1]
    x=truth[:,None]*np.where(rng.random((n,5))<rr,1,-1)
    if duplicate: x=np.column_stack([x,x[:,0],x[:,0],x[:,0]])
    if dedup: x=x[:,:5]
    # learner sees observations only; positive mean skill is an explicit prior
    C=np.eye(x.shape[1]); pairs=list(combinations(range(x.shape[1]),2)); out=[]; frozen=None
    for t,z in enumerate(x):
        if t%25==0:
            A=C.copy(); np.fill_diagonal(A,0)
            # fit log absolute pair correlations by least squares
            design=np.zeros((len(pairs),len(z))); vals=[]
            for k,(i,j) in enumerate(pairs):
                design[k,[i,j]]=1; vals.append(np.log(max(C[i,j],.005)))
            s=np.clip(np.exp(np.linalg.lstsq(design,vals,rcond=None)[0]),.001,.98)
            w=np.arctanh(s)
        if t==n//2: frozen=w.copy()
        if t>=n//2:
            out.append([np.sign(z@w),np.sign(z@frozen),np.sign(z.sum())])
        C=.995*C+.005*np.outer(z,z)
    pred=np.array(out); target=truth[n//2:,None]
    return (pred[-3000:]==target[-3000:]).mean(axis=0),s
if __name__=='__main__':
    for name,dup,dd in [('independent',False,False),('duplicated',True,False),('known duplicates removed',True,True)]:
        results=[run(i,dup,dd) for i in range(32)]
        a=np.array([v[0] for v in results]); print(name,a.mean(0),a.std(0,ddof=1)/np.sqrt(len(a)), 'skills',np.mean([v[1] for v in results],axis=0))
