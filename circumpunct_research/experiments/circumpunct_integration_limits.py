"""Soft vertex participation cost; unrestricted labeled simplicial complexes.
No coordinates or target dimension. Monte Carlo time is not physical time.
A disjoint-facet motif does not demonstrate persistent recursive holons."""
import numpy as np, json
from pathlib import Path
from numba import njit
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

LAM=1.; J=2.; GAMMAS=[0.,.025,.05,.1,.25,.5,1.]
@njit
def motif(a,c,ranks,masks,n):
    if not connected(a,n):return False
    for m in masks:
        if a[m] and c[m]==0 and ranks[m]>=3:
            for k in masks:
                if k>m and (m&k)==0 and a[k] and c[k]==0 and ranks[k]>=3:return True
    return False
@njit
def run(n,ranks,masks,faces,g,seed,full,steps,burn,stride):
    np.random.seed(seed); N=1<<n
    a=np.zeros(N,np.int8); c=np.zeros(N,np.int64); p=np.zeros(n,np.int64); counts=np.zeros(n,np.int64)
    for i in range(n):a[1<<i]=1
    if full:
        for m in masks:
            a[m]=1;counts[ranks[m]-1]+=1
            for f in faces[m]:
                if f>=0:c[f]+=1
            for i in range(n):
                if m&(1<<i):p[i]+=1
    hist=np.zeros((2,n),np.int64); con=0; motifs=0; acc=0; samples=0; meanp=0.; means=np.zeros(n); energy=0.
    prev=np.zeros((10,N),np.int8); retain=0.; retain_n=0
    for t in range(steps):
        m=masks[np.random.randint(len(masks))]; s=1-2*a[m]; ok=True
        if s==1:
            for f in faces[m]:
                if f>=0 and not a[f]:ok=False;break
        elif c[m]>0:ok=False
        if ok:
            ds=0; dp=0
            for f in faces[m]:
                if f>=0:ds+=max(c[f]+s-1,0)-max(c[f]-1,0)
            for i in range(n):
                if m&(1<<i):dp+=(p[i]+s)*(p[i]+s-1)//2-p[i]*(p[i]-1)//2
            de=LAM*s-J*ds+g*dp
            if de<=0 or np.random.random()<np.exp(-de):
                acc+=1;a[m]+=s;counts[ranks[m]-1]+=s
                for f in faces[m]:
                    if f>=0:c[f]+=s
                for i in range(n):
                    if m&(1<<i):p[i]+=s
        if t>=burn and (t-burn)%stride==0:
            d=0
            for k in range(1,n):
                if counts[k]>0:d=k
            hist[int(t>=(steps+burn)//2),d]+=1
            con+=connected(a,n);motifs+=motif(a,c,ranks,masks,n)
            meanp+=p.mean(); means+=counts
            energy+=LAM*counts.sum()-J*np.maximum(c-1,0).sum()+g*np.sum(p*(p-1)//2)
            slot=samples%10; old=0; both=0
            for k in masks:
                cur=int(a[k] and c[k]==0 and ranks[k]>=3)
                old+=prev[slot,k];both+=cur*prev[slot,k];prev[slot,k]=cur
            if samples>=10 and old>0:retain+=both/old;retain_n+=1
            samples+=1
    return hist,con/samples,motifs/samples,acc/steps,meanp/samples,means/samples,energy/samples,retain/max(retain_n,1),retain_n

def exact(n):
    r,m,o,f=setup(n);a=np.zeros(1<<n,np.int8); a[[1<<i for i in range(n)]]=1;c=np.zeros(1<<n,int);p=np.zeros(n,int); records=[]
    def rec(i,A,d):
        if i==len(o):
            records.append((d,A,np.maximum(c-1,0).sum(),np.sum(p*(p-1)//2),connected(a,n),motif(a,c,r,m,n)));return
        k=o[i];rec(i+1,A,d);fs=f[k][f[k]>=0]
        if a[fs].all():
            v=[j for j in range(n) if k&(1<<j)];a[k]=1;c[fs]+=1;p[v]+=1
            rec(i+1,A+1,max(d,r[k]-1));a[k]=0;c[fs]-=1;p[v]-=1
    rec(0,0,0);v=np.array(records);out={}
    for g in GAMMAS:
        e=LAM*v[:,1]-J*v[:,2]+g*v[:,3];w=np.exp(-(e-e.min()));w/=w.sum();h=np.bincount(v[:,0],weights=w,minlength=n);ground=v[np.isclose(e,e.min(),rtol=0,atol=1e-9)]
        out[str(g)]=dict(hist=h.tolist(),connected=float(w@v[:,4]),motif=float(w@v[:,5]),ground_dimensions=sorted(set(ground[:,0].tolist())),ground_energy=float(e.min()))
    return {'count':len(v),'rules':out}

def main():
    steps=160000;burn=40000;stride=100;out=dict(lambda_=LAM,J=J,gammas=GAMMAS,steps=steps,burn=burn,stride=stride,exact_n5=exact(5),runs=[])
    for n in [5,6,7,8,9]:
        r,m,o,f=setup(n)
        for g in GAMMAS:
            for seed in [17,39,61,83]:
                full=seed in (61,83);h,co,mo,ac,p,s,e,re,rn=run(n,r,m,f,g,seed,full,steps,burn,stride)
                out['runs'].append(dict(n=n,gamma=g,seed=seed,full=full,hist=h.tolist(),connected=co,motif=mo,acceptance=ac,mean_load=p,mean_counts=s.tolist(),energy=e,facet_retention=re,retention_samples=rn))
            rr=out['runs'][-4:];h=np.sum([x['hist'] for x in rr],axis=(0,1));h=h/h.sum();print(n,g,np.round(h,3),'connected',round(np.mean([x['connected'] for x in rr]),3),'motif',round(np.mean([x['motif'] for x in rr]),3),flush=True)
        Path(__file__).with_name('circumpunct_integration_limits_results.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
