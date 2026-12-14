"""Label-free collective-state feedback, evaluated on the preceding autonomous model.
Run with OPENBLAS_NUM_THREADS=1 python fractal_collective_state.py.
Diffusion uses no labels. Additional group-conditioned diagnostic interventions use labels. Evaluation labels are frozen.
"""
import numpy as np, json
from pathlib import Path
from fractal_autonomous import run, qualified, mem, norm, labels

def metrics(p, f, b, pi, randoms, original):
    def errors(m):
        q=(m.T@(pi[:,None]*p)@m)/(m.T@pi)[:,None]
        return float(np.max(np.abs(p@m-m@q).sum(1)/2))
    def retain(m): return float(np.trace(m.T@(pi[:,None]*p)@m))
    F,B=mem(f),mem(b)
    # Between-row diversity of fine-scale destination distributions, within a broad whole.
    g=p@F
    diversity=0.
    for j in range(B.shape[1]):
        ix=B[:,j]>0; w=pi[ix]; mean=np.average(g[ix],axis=0,weights=w)
        diversity+=np.sum(w*np.abs(g[ix]-mean).sum(1)/2)
    return dict(closure=errors(B), random_closure=float(np.mean([errors(m) for m in randoms])),fine_retention=retain(F),broad_retention=retain(B),fine_diversity=float(diversity), drift=float(np.sum(pi*np.abs(p-original).sum(1)/2)))

def main():
    rows=[]
    for seed in range(100,116):
        a,(f,b,w)=run(seed,context=50,r=.15,feedback=.05)
        if not qualified(a): continue
        p=norm(w); pi=w.sum(1)/w.sum(); n=len(w)
        # a local, reversible diffusion kernel; no group labels or group counts enter.
        D=(np.eye(n)+p)/2
        rng=np.random.default_rng(seed+9000)
        randoms=[mem(rng.permutation(b)) for _ in range(20)]
        entry={'seed':seed,'k':a['k'],'k2':a['k2'],'conditions':{}}
        entry['conditions']['baseline']=metrics(p,f,b,pi,randoms,p)
        for t in (1,2,4,8,16,32):
            K=np.linalg.matrix_power(D,t)
            # center-like collective response = weighted consensus of relationship profiles
            R=K@p
            for r in (.25,.5,1.):
                v=(1-r)*p+r*R
                entry['conditions'][f'diffusion_{t}_{r}']=metrics(v,f,b,pi,randoms,p)
        # Degenerate global consensus control: every node gets the same external profile.
        for r in (.5,1.):
            v=(1-r)*p+r*np.broadcast_to(pi,p.shape)
            entry['conditions'][f'global_{r}']=metrics(v,f,b,pi,randoms,p)
        # Diagnostic: group-conditioned allocation, preserving conditional destination profiles.
        # The oracle uses the evaluation partition; independent partition is found from C directly.
        def coordinated(l, r):
            M=mem(l); h=p@M; q=(M.T@(pi[:,None]*p)@M)/(M.T@pi)[:,None]
            target=(1-r)*h+r*M@q
            return p*((target/np.maximum(h,1e-30))@M.T)
        independently_found,_=labels(w,.5)
        for r in (.5,1.):
            for name,l in [('oracle',b),('independent',independently_found),('random_partition',rng.permutation(b))]:
                v=coordinated(l,r)
                entry['conditions'][f'{name}_{r}']=metrics(v,f,b,pi,randoms,p)
        entry['independent_k']=len(set(independently_found))
        rows.append(entry)
    out={'description':'Retrospective frozen-network intervention on qualified seeds from preceding experiment; exploratory, no independent holdout. Diffusion operates on whole network without labels. Group-conditioned interventions use oracle, independently detected or shuffled partitions. Weighted metrics use original stationary distribution, which need not remain stationary after group-conditioned intervention; global consensus control.', 'trials':rows,'means':{}}
    for key in rows[0]['conditions']:
        out['means'][key]={m:float(np.mean([x['conditions'][key][m] for x in rows])) for m in rows[0]['conditions'][key]}
    Path(__file__).with_name('fractal_collective_state_results.json').write_text(json.dumps(out,indent=2))
    for key,m in out['means'].items(): print(key, {k:round(v,4) for k,v in m.items()})
if __name__=='__main__':main()
