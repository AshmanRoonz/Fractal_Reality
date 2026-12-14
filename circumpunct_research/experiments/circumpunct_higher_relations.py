"""Dimension-unbiased simplex birth/death; fixed vertices, no embedding.
Requires numpy, numba. Outputs finite-time sampled statistics, not equilibrium claims.
"""
import numpy as np, json
from numba import njit
from pathlib import Path

@njit
def evolve(n, sizes, facets, candidates, mu, lam, seed, full, sweeps=1200):
    np.random.seed(seed)
    m=1<<n; a=np.zeros(m,np.int8); c=np.zeros(m,np.int16)
    for s in range(1,m):
        if full or sizes[s]==1: a[s]=1
    for s in candidates:
        if a[s]:
            for f in facets[s]:
                if f>0: c[f]+=1
    hist=np.zeros((sweeps//10,2*n+3),np.int64); accept=0
    for t in range(sweeps):
        for _ in candidates:
            s=candidates[np.random.randint(len(candidates))]; delta=1-2*a[s]
            if delta==1:
                ok=True
                for f in facets[s]:
                    if f>0 and a[f]==0: ok=False; break
                if not ok: continue
            elif c[s]>0: continue
            db=0
            for f in facets[s]:
                if f>0: db+=int(c[f]+delta==1)-int(c[f]==1)
            ds=mu*delta-lam*db
            if ds>=0 or np.random.random()<np.exp(ds):
                a[s]+=delta; accept+=1
                for f in facets[s]:
                    if f>0: c[f]+=delta
        if (t+1)%10==0:
            j=t//10
            for s in range(1,m):
                if a[s]:
                    k=sizes[s]-1; hist[j,k]+=1
                    if c[s]==0: hist[j,n+k]+=1
                    if c[s]==1: hist[j,2*n]+=1
                    hist[j,2*n+2]=max(hist[j,2*n+2],k)
            hist[j,2*n+1]=accept
    return hist,a

def arrays(n):
    m=1<<n; sz=np.array([i.bit_count() for i in range(m)],dtype=np.int64); fs=np.zeros((m,n),np.int64)
    for i in range(1,m):
        f=[i^(1<<b) for b in range(n) if i&(1<<b) and i!=(1<<b)]; fs[i,:len(f)]=f
    return sz,fs,np.flatnonzero(sz>=2)

def exact(n):
    sz,fs,can=arrays(n); can=sorted(can,key=lambda s:(sz[s],s)); a=np.zeros(1<<n,dtype=bool); a[1<<np.arange(n)]=True; stats=[]
    def rec(i):
        if i==len(can):
            c=np.zeros(len(a),int)
            for s in np.flatnonzero(a):
                for f in fs[s]:
                    if f: c[f]+=1
            stats.append((int(a.sum()-n),int((c==1).sum()),int(sz[a].max()-1))); return
        s=can[i]; rec(i+1)
        if all(a[f] for f in fs[s] if f):
            a[s]=True; rec(i+1); a[s]=False
    rec(0); return np.array(stats)

def main():
    results={'description':__doc__,'runs':[],'exact5':[],'sweeps':1200,'sample_every':10,'late_samples':60}
    e=exact(5); results['exact_state_count']=len(e)
    for mu in [-1.,0.,1.]:
        for lam in [0.,1.]:
            w=np.exp(mu*e[:,0]-lam*e[:,1]); w/=w.sum()
            results['exact5'].append({'mu':mu,'lambda':lam,'dimension_probabilities':[float(w[e[:,2]==d].sum()) for d in range(5)],'mean_dimension':float(w@e[:,2]),'mean_free':float(w@e[:,1])})
    for n in [5,7,9]:
        sz,fs,can=arrays(n)
        for mu in [-1.,0.,1.]:
            for lam in [0.,1.]:
                for seed,full in [(17,False),(43,False),(71,True),(101,True)]:
                    h,a=evolve(n,sz,fs,can,mu,lam,seed,full); late=h[-60:]; dims=late[:,-1]; cnt=late[:,n:2*n].sum(axis=0)
                    assert all(a[f] for s in np.flatnonzero(a) for f in fs[s] if f)
                    results['runs'].append({'n':n,'mu':mu,'lambda':lam,'seed':seed,'start':'full' if full else 'vertices','mean_dimension':float(dims.mean()),'dimension_probabilities':(np.bincount(dims,minlength=n)/len(dims)).tolist(),'maximal_face_fraction_by_dimension':(cnt/cnt.sum()).tolist(),'mean_free':float(late[:,2*n].mean()),'acceptance':float(h[-1,-2]/(1200*len(can))),'mean_f_vector':late[:,:n].mean(axis=0).tolist(),'final_faces':np.flatnonzero(a).tolist(),'sampled_max_dimension':h[:,-1].tolist()})
    Path(__file__).with_name('circumpunct_higher_relations_results.json').write_text(json.dumps(results,indent=2))
    print('exact states',len(e))
    for n in [5,7,9]:
        for mu in [-1.,0.,1.]:
            for lam in [0.,1.]:
                rr=[r for r in results['runs'] if (r['n'],r['mu'],r['lambda'])==(n,mu,lam)]
                print(n,mu,lam,'mean d',round(np.mean([r['mean_dimension'] for r in rr]),3),'p3',round(np.mean([r['dimension_probabilities'][3] for r in rr]),3),'start means',[round(np.mean([r['mean_dimension'] for r in rr if r['start']==s]),3) for s in ['vertices','full']],'free',round(np.mean([r['mean_free'] for r in rr]),3),'accept',round(np.mean([r['acceptance'] for r in rr]),3))
    print('exact',results['exact5'])
if __name__=='__main__': main()
