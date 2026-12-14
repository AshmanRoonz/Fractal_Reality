"""Nested binary-sensor agent. Run with NumPy. Paired environments and ablations."""
import numpy as np
BEFORE=np.array([.94,.80,.65,.57,.86,.73,.62,.55]); AFTER=BEFORE[::-1].copy()
N=600; SHIFT=300; RUNS=64; BUDGET=3; EPS=.15; ETA=.12
MODELS={'Full':(1,1,1,1),'Random orientation':(0,1,1,1),'Random choice':(1,0,1,1),'Unweighted interpretation':(1,1,0,1),'Frozen reflection':(1,1,1,0),'All ablated':(0,0,0,0)}
def sigmoid(x): return 1/(1+np.exp(-x))
def run(truth,readings,seed,flags):
    orient,choice,interpret,reflect=flags
    rng=np.random.default_rng(seed); reli=BEFORE.tolist()
    records=np.empty((N,3)); history=np.empty((N,8))
    for t in range(N):
        used=[]; ll=[0.]*8
        for _ in range(BUDGET):
            lo,hi=0,8
            while hi-lo>2:
                mid=(lo+hi)//2
                groups=[(l,h) for l,h in [(lo,mid),(mid,hi)] if any(j not in used for j in range(l,h))]
                if len(groups)==1: lo,hi=groups[0]
                elif not orient or rng.random()<EPS: lo,hi=groups[rng.integers(len(groups))]
                else: lo,hi=max(groups,key=lambda g:max(reli[j] for j in range(*g) if j not in used))
            opts=[j for j in range(lo,hi) if j not in used]
            j=opts[0] if len(opts)==1 else opts[rng.integers(len(opts))] if not choice or rng.random()<EPS else max(opts,key=lambda j:reli[j])
            used.append(j); r=reli[j] if interpret else .75
            ll[j]=(2*int(readings[t,j])-1)*np.log(r/(1-r))
        # Recursive fusion of disjoint conditionally independent likelihoods.
        pairs=[ll[i]+ll[i+1] for i in range(0,8,2)]
        grouped=(pairs[0]+pairs[1])+(pairs[2]+pairs[3])
        posterior=sigmoid(grouped); predicted=int(posterior>=.5)
        actual=BEFORE if t<SHIFT else AFTER
        records[t]=[predicted==truth[t],(posterior-truth[t])**2,sum(actual[j] for j in used)/BUDGET]
        # External truth feedback is supplied AFTER prediction.
        if reflect:
            for j in used: reli[j]=max(.51,min(.98,(1-ETA)*reli[j]+ETA*int(readings[t,j]==truth[t])))
        history[t]=reli
    return records,history

def main():
    all_records={k:[] for k in MODELS}; histories=[]
    for seed in range(RUNS):
        rng=np.random.default_rng(seed+1729); truth=rng.integers(0,2,N)
        probs=np.vstack((np.tile(BEFORE,(SHIFT,1)),np.tile(AFTER,(N-SHIFT,1))))
        correct=rng.random((N,8))<probs; readings=np.where(correct,truth[:,None],1-truth[:,None])
        for name,flags in MODELS.items():
            r,h=run(truth,readings,seed+9000,flags); all_records[name].append(r)
            if name=='Full': histories.append(h)
    all_records={k:np.stack(v) for k,v in all_records.items()}
    print('Runs',RUNS,'episodes',N,'budget',BUDGET,'shift',SHIFT)
    for name,r in all_records.items():
        print(name, 'accuracy pre, early post, late post, all:', *[round(r[:,s,0].mean(),6) for s in [slice(100,300),slice(300,350),slice(400,600),slice(None)]], 'late Brier',round(r[:,400:,1].mean(),6),'late sensed reliability',round(r[:,400:,2].mean(),6))
        if name!='Full':
            diff=(all_records['Full'][:,400:,0]-r[:,400:,0]).mean(axis=1); se=diff.std(ddof=1)/np.sqrt(RUNS)
            print(' paired late accuracy diff, approximate 95% CI',diff.mean(),diff.mean()-1.998*se,diff.mean()+1.998*se)
    print('50-episode windows:')
    for start in range(250,600,50): print(start, *[round(all_records[n][:,start:start+50,0].mean(),6) for n in ['Full','Frozen reflection','All ablated']])
    print('Full estimated reliability last 100:',np.stack(histories)[:,-100:,:].mean(axis=(0,1)))
    print('One 0.9-reliable positive reading:',sigmoid(np.log(9)))
    print('Same reading double-counted as independent:',sigmoid(2*np.log(9)))

if __name__=='__main__': main()
