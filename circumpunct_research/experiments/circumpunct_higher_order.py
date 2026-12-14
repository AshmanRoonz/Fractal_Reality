"""Coordinate-free simplicial ensembles. All vertices fixed, all nonempty subsets
allowed subject to face closure. Symmetric Metropolis proposals. No spatial
embedding or dimension-three cutoff; not a physical action."""
import numpy as np, json, itertools
from numba import njit
from pathlib import Path
RULES=[('uniform',0.,0.,0),('cost_only',1.,0.,0),('reuse_weak',1.,.5,0),('reuse_strong',1.,2.,0),('paired_only',1.,2.,1)]
def setup(n):
    N=1<<n
    ranks=np.array([i.bit_count() for i in range(N)],dtype=np.int64)
    masks=np.array([i for i in range(1,N) if ranks[i]>=2],dtype=np.int64)
    order=np.array(sorted(masks,key=lambda i:(ranks[i],i)))
    faces=np.full((N,n),-1,dtype=np.int64)
    for m in masks:
        fs=[m^(1<<i) for i in range(n) if m&(1<<i)]
        faces[m,:len(fs)]=fs
    return ranks,masks,order,faces
@njit
def reward(c,mode):
    if mode==1: return int(c==2)
    return max(c-1,0)
@njit
def connected(a,n):
    seen=1
    for _ in range(n):
        old=seen
        for i in range(n):
            if seen&(1<<i):
                for j in range(n):
                    if i!=j and a[(1<<i)|(1<<j)]: seen|=1<<j
        if old==seen: break
    return seen==(1<<n)-1
@njit
def run(n,ranks,masks,faces,lam,J,mode,seed,full,steps,burn,stride):
    np.random.seed(seed)
    a=np.zeros(1<<n,np.int8); c=np.zeros(1<<n,np.int64); counts=np.zeros(n,np.int64)
    for i in range(n): a[1<<i]=1
    if full:
        for m in masks:
            a[m]=1; counts[ranks[m]-1]+=1
            for f in faces[m]:
                if f>=0: c[f]+=1
    hist=np.zeros(n,np.int64); chist=np.zeros(n,np.int64); dim_half=np.zeros((2,n),np.int64)
    sums=np.zeros(n); accepted=0; valid=0; samples=0
    for t in range(steps):
        m=masks[np.random.randint(len(masks))]; sign=1-2*a[m]
        ok=True
        if sign==1:
            for f in faces[m]:
                if f>=0 and not a[f]: ok=False; break
        elif c[m]>0: ok=False
        if ok:
            valid+=1; delta=0
            for f in faces[m]:
                if f>=0: delta+=reward(c[f]+sign,mode)-reward(c[f],mode)
            logp=-lam*sign+J*delta
            if logp>=0 or np.random.random()<np.exp(logp):
                accepted+=1; a[m]+=sign; counts[ranks[m]-1]+=sign
                for f in faces[m]:
                    if f>=0: c[f]+=sign
        if t>=burn and (t-burn)%stride==0:
            d=0
            for k in range(1,n):
                if counts[k]>0:d=k
            hist[d]+=1; dim_half[int(t>=(steps+burn)//2),d]+=1
            if connected(a,n):chist[d]+=1
            sums+=counts; samples+=1
    return hist,chist,dim_half,sums/samples,accepted/steps,valid/steps

def exact(n):
    ranks,masks,order,faces=setup(n); a=np.zeros(1<<n,dtype=bool)
    a[[1<<i for i in range(n)]]=True
    c=np.zeros(1<<n,dtype=int); counts=np.zeros(n,dtype=int); features=[]
    def rec(i):
        if i==len(order):
            d=max([0]+list(np.flatnonzero(counts)))
            features.append((d,counts.sum(),np.maximum(c-1,0).sum(),(c==2).sum(),bool(connected(a,n))))
            return
        m=order[i]; rec(i+1)
        fs=faces[m][faces[m]>=0]
        if a[fs].all():
            a[m]=True;c[fs]+=1;counts[ranks[m]-1]+=1
            rec(i+1)
            a[m]=False;c[fs]-=1;counts[ranks[m]-1]-=1
    rec(0); f=np.array(features)
    out={}
    for name,lam,J,mode in RULES:
        lw=-lam*f[:,1]+J*f[:,2+mode]; w=np.exp(lw-lw.max()); w/=w.sum()
        h=np.bincount(f[:,0],weights=w,minlength=n); ch=np.bincount(f[:,0],weights=w*f[:,4],minlength=n)
        out[name]={'dimension_probability':h.tolist(),'connected_probability':float(ch.sum()),'conditional_connected_dimension':(ch/ch.sum()).tolist()}
    return {'count':len(f),'rules':out}

def shell_test():
    out=[]
    for n in range(3,8):
        for fill in [False,True]:
            cells=[[tuple(x) for x in itertools.combinations(range(n),k+1)] if (k<n-1 or fill) else [] for k in range(n)]
            B=[np.zeros((0,n))]
            for k in range(1,n):
                M=np.zeros((len(cells[k-1]),len(cells[k])),dtype=int); idx={x:i for i,x in enumerate(cells[k-1])}
                for j,x in enumerate(cells[k]):
                    for i in range(len(x)):M[idx[x[:i]+x[i+1:]],j]=(-1)**i
                B.append(M)
            B.append(np.zeros((len(cells[-1]),0)))
            assert all(not np.any(B[k-1]@B[k]) for k in range(2,n))
            betti=[]
            for k in range(n):
                H=B[k].T@B[k]+B[k+1]@B[k+1].T
                eig=np.linalg.eigvalsh(H);betti.append(int(np.sum(abs(eig)<1e-9)))
            out.append({'vertices':n,'filled':fill,'betti':betti})
    return out

def main():
    result={'rules':RULES,'exact_n5':exact(5),'hodge':shell_test(),'runs':[],'steps':400000,'burn':100000,'stride':100}
    print('exact',result['exact_n5'],flush=True)
    for n in [5,6,7,8]:
        r,m,o,f=setup(n)
        for name,lam,J,mode in RULES:
            for seed in [19,43,71,97]:
                full=seed in [71,97]
                h,ch,hh,s,a,v=run(n,r,m,f,lam,J,mode,seed,full,result['steps'],result['burn'],result['stride'])
                result['runs'].append(dict(n=n,rule=name,seed=seed,full=full,hist=h.tolist(),connected_hist=ch.tolist(),halves=hh.tolist(),mean_counts=s.tolist(),acceptance=a,valid=v))
            rs=result['runs'][-4:]; p=np.sum([x['hist'] for x in rs],axis=0); p=p/p.sum()
            print(n,name,np.round(p,3), 'accept',np.mean([x['acceptance'] for x in rs]),flush=True)
    Path(__file__).with_name('circumpunct_higher_order_results.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':main()
