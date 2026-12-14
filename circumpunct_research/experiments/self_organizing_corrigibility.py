"""Synthetic ternary hierarchy discovery and lossless discrepancy reporting.
Run: python self_organizing_corrigibility.py
Dependencies: numpy, standard library. Results per seed and regime in CSV.
"""
import numpy as np
import csv
from pathlib import Path
N=81; DEPTH=4; TRAIN=1200; TEST=300; SEEDS=24
RATES=[.005,.025,.045,.08,.015]

def events(rng,order,t):
    x=np.zeros((t,N),dtype=np.uint8)
    for d,p in enumerate(RATES):
        x ^= np.repeat((rng.random((t,3**d))<p).astype(np.uint8),N//3**d,axis=1)
    out=np.empty_like(x); out[:,order]=x
    return out

def learn(x):
    # Greedy equal-size ternary average-linkage grouping. No hidden labels.
    sim=np.corrcoef(x.T); np.fill_diagonal(sim,-np.inf)
    groups=[[i] for i in range(N)]
    while len(groups)>1:
        active=list(range(len(groups))); triples=[]
        while active:
            sub=sim[np.ix_(active,active)]
            i,j=np.unravel_index(np.argmax(sub),sub.shape)
            a,b=active[i],active[j]
            c=max((v for v in active if v not in (a,b)),key=lambda v:sim[a,v]+sim[b,v])
            triples.append([a,b,c]); active=[v for v in active if v not in (a,b,c)]
        groups=[sum((groups[i] for i in tr),[]) for tr in triples]
        sim=sim.copy(); np.fill_diagonal(sim,0.)
        ix=np.array(triples)
        sim=sim[ix[:,None,:,None],ix[None,:,None,:]].mean(axis=(2,3))
        np.fill_diagonal(sim,-np.inf)
    return np.array(groups[0])

def group_match(a,b,size):
    A={frozenset(a[i:i+size]) for i in range(0,N,size)}
    B={frozenset(b[i:i+size]) for i in range(0,N,size)}
    return len(A&B)/len(B)

def report(data,order,base):
    # Build status summaries bottom-up: 0 none, 1 all, 2 mixed.
    d=data[:,order]; t=len(d)
    level=[d]
    for j in range(DEPTH):
        s=level[-1].reshape(t,-1,3)
        level.append(np.where(np.all(s==0,axis=2),0,np.where(np.all(s==1,axis=2),1,2)))
    # Traversal only through mixed groups (tri-state); OR control traverses any nonzero group.
    visited=np.ones((t,1),bool); orvis=visited.copy()
    cost=np.zeros(t,int); orcost=cost.copy(); bits=cost.copy(); decoded=np.zeros_like(d)
    for j in range(DEPTH,-1,-1):
        s=level[j]; cost+=visited.sum(1); orcost+=orvis.sum(1)
        bits+=(visited*(1 if j==0 else (1+(s!=0)))).sum(1)
        allmask=visited & (s==1)
        decoded|=np.repeat(allmask,3**j,axis=1).astype(np.uint8)
        if j:
            visited=np.repeat(visited & (s==2),3,axis=1)
            orvis=np.repeat(orvis & (s!=0),3,axis=1)
    assert np.array_equal(decoded,d)
    # Apply corrections from flags to the original states, verifying exact recovery.
    assert np.array_equal(base[:,order]^decoded,(base^data)[:,order])
    return cost.mean(),orcost.mean(),bits.mean(),int(np.sum(bits<N))

def predict(train,test,order):
    # Hold out each leaf in turn; observe only its two first-level siblings.
    err=0.; baseline=0.
    for group in order.reshape(-1,3):
        for leaf in group:
            a,b=[v for v in group if v!=leaf]
            tr=2*train[:,a]+train[:,b]; te=2*test[:,a]+test[:,b]
            p=(np.bincount(tr,weights=train[:,leaf],minlength=4)+1)/(np.bincount(tr,minlength=4)+2)
            err+=np.square(test[:,leaf]-p[te]).sum()
            baseline+=np.square(test[:,leaf]-(train[:,leaf].sum()+1)/(len(train)+2)).sum()
    return err/test.size, baseline/test.size

def main():
    rows=[]
    for seed in range(SEEDS):
        rng=np.random.default_rng(7100+seed)
        true=rng.permutation(N); new=rng.permutation(N); random=rng.permutation(N)
        train=events(rng,true,TRAIN); test=events(rng,true,TEST); shifted=events(rng,new,TEST)
        iidtrain=(rng.random((TRAIN,N))<train.mean()).astype(np.uint8)
        iidtest=(rng.random((TEST,N))<train.mean()).astype(np.uint8)
        adapt=events(rng,new,TRAIN)
        learned=learn(train); iidlearn=learn(iidtrain); relearn=learn(adapt)
        base=rng.integers(0,2,size=(TEST,N),dtype=np.uint8)
        for regime,tr,te,orders,truth in [
            ('structured',train,test,{'learned':learned,'random':random,'oracle':true},true),
            ('iid',iidtrain,iidtest,{'learned':iidlearn,'random':random},None),
            ('changed',train,shifted,{'old':learned,'random':random,'relearned':relearn,'oracle':new},new)]:
            for name,order in orders.items():
                cost,orc,bits,smaller=report(te,order,base)
                p,bl=predict(adapt if name=='relearned' or (regime=='changed' and name=='oracle') else tr,te,order)
                rows.append(dict(seed=seed,regime=regime,architecture=name,group3=group_match(order,truth,3) if truth is not None else '',group9=group_match(order,truth,9) if truth is not None else '',group27=group_match(order,truth,27) if truth is not None else '',mean_changed=te.sum(1).mean(),tri_queries=cost,or_queries=orc,prefix_bits=bits,events_shorter_than_raw=smaller,brier=p,independent_brier=bl,verified_events=TEST))
    path=Path(__file__).with_suffix('.csv')
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    for key in sorted({(r['regime'],r['architecture']) for r in rows}):
        rs=[r for r in rows if (r['regime'],r['architecture'])==key]
        print(key,{k:round(np.mean([r[k] for r in rs]),5) for k in ['group3','group9','group27','mean_changed','tri_queries','or_queries','prefix_bits','events_shorter_than_raw','brier','independent_brier'] if rs[0][k]!=''})
    print(len(rows),sum(r['verified_events'] for r in rows),path)
if __name__=='__main__':main()
