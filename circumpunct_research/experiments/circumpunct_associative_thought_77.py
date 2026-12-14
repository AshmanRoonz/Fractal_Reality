import numpy as np, json, importlib.util
from pathlib import Path
from collections import deque
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('bank76',P/'circumpunct_fractal_memory_76.py'); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
Bank=mod.Bank; N=64; M=12; HORIZON=12; BUDGET=8

def bfs(edges,s,g,counts):
    q=deque([(s,[])]);seen={s}
    while q:
        u,path=q.popleft()
        if u==g:return path
        for v in sorted(np.flatnonzero(edges[u]),key=lambda v:(-counts[u,v],v)):
            if v not in seen:seen.add(v);q.append((v,path+[int(v)]))
    return None

def trial(seed):
    r=np.random.default_rng(seed)
    p=mod.hadamard(N)[r.choice(N,M,False)][:,r.permutation(N)]*r.choice([-1,1],N)
    for a in p:a[r.choice(N,4,False)]*=-1
    b=Bank(M); anchors={}
    for ep in range(4):
        for i in r.permutation(M):
            k=b.learn(p[i]);anchors.setdefault(k,int(p[i,0]))
    slot=b.choose(p); assert len(set(slot))==M
    inv=np.argsort(slot)
    internal=[]
    for k in range(M):
        _,v=np.linalg.eigh(b.J[k]);a=v[:,-1];a*=np.sign(a[0])*anchors[k];internal.append(np.where(a>=0,1,-1))
    internal=np.array(internal); next_slot=b.choose(internal)
    # Directed physical world: ring guarantees reachability; random chords create alternatives.
    order=r.permutation(M); truth=np.zeros((M,M),bool)
    for i in range(M):
        truth[order[i],order[(i+1)%M]]=True
        truth[order[i],order[(i-1)%M]]=True
    for u in range(M):
        choices=np.flatnonzero(~truth[u] & (np.arange(M)!=u));truth[u,r.choice(choices,2,False)]=True
    truth=truth[np.ix_(inv,inv)]
    # Hold out one non-ring edge per some nodes; maintain observed reachability.
    observed=truth.copy()
    for i in range(0,M,2):
        u=slot[order[i]]; candidates=np.flatnonzero(truth[u]); candidates=[v for v in candidates if v not in [slot[order[(i+1)%M]],slot[order[(i-1)%M]]]]
        observed[u,r.choice(candidates)]=False
    counts=observed*r.integers(1,10,(M,M)); bad=np.zeros_like(truth)
    for u in range(M):
        v=r.choice(np.flatnonzero(~truth[u] & (np.arange(M)!=u)));bad[u,v]=True;counts[u,v]=r.integers(8,16)
    # Same initial/goal cues and query noise per controller.
    starts=np.repeat(np.arange(M),M);goals=np.tile(np.arange(M),M);keep=starts!=goals;starts=starts[keep];goals=goals[keep]
    def cues(ids):
        c=np.zeros((len(ids),N));
        for j,i in enumerate(ids):
            ix=r.choice(N,N//4,False);c[j,ix]=p[inv[i],ix];c[j,ix[r.random(len(ix))<.10]]*=-1
        return b.choose(c)
    ss,gg=cues(starts),cues(goals)
    noisy_answers=r.random((len(starts),M,M))<.10
    methods=['free','goal','verified4','verified8','noisy8','oracle'];out={}
    for mode in methods:
        records=[]
        for t,(s,g) in enumerate(zip(ss,gg)):
            u=int(s);seen={u};loop=False;false=0;queries=0;steps=0;edges=counts>0;known=np.zeros_like(truth);trace=[u]
            if mode=='oracle':edges=truth.copy()
            for _ in range(HORIZON):
                if u==g:break
                if mode=='free':v=int(np.argmax(counts[u]))
                else:
                    while True:
                        route=bfs(edges,u,g,counts)
                        if not route: v=None;break
                        v=route[0]
                        if not mode.startswith(('verified','noisy')) or known[u,v]:break
                        budget=4 if mode=='verified4' else BUDGET
                        if queries>=budget:v=None;break
                        queries+=1;answer=bool(truth[u,v]) ^ bool(mode=='noisy8' and noisy_answers[t,u,v]);known[u,v]=True
                        if answer:break
                        edges[u,v]=False
                    if v is None:break
                false+=int(not truth[u,v]);steps+=1
                # The selected resonant region generates a pattern that becomes the next context.
                u=int(next_slot[v]);trace.append(u);loop|=u in seen;seen.add(u)
            records.append([u==goals[t] and false==0 and s==starts[t], u==goals[t],false>0,loop,steps,queries, s==starts[t] and g==goals[t]])
        arr=np.array(records,float);out[mode]=dict(zip(['valid_success','arrival','false_edge','revisit','steps','queries','cue_correct'],arr.mean(0)))
    # Imagined direct associations from two-step observed paths are candidates, not evidence.
    candidate=(observed.astype(int)@observed.astype(int)>0)&(counts==0)&~np.eye(M,dtype=bool)
    out['imagination']={'candidates':int(candidate.sum()),'true_direct_fraction':float(truth[candidate].mean()),'heldout_recovered':float(candidate[truth&~observed].mean()),'promoted_without_verification':0}
    out['reactivation']={'region_consistency':float(np.mean(next_slot==np.arange(M))),'feature_accuracy':float(np.mean(internal==p[inv]))}
    return out

def avg(rows):return {k:{m:float(np.mean([a[k][m] for a in rows])) for m in rows[0][k]} for k in rows[0]}

def main():
    seeds=list(range(12))+list(range(100,106));rows=[trial(s) for s in seeds];primary=avg(rows[:12]);rep=avg(rows[12:]);result={'primary':primary,'replication':rep,'per_seed':rows,'settings':{'seeds':seeds,'regions':M,'modes_per_region':N,'pairs_per_seed':M*(M-1),'horizon':HORIZON,'cue_fraction':.25,'cue_bit_flip_probability':.10,'false_edges_per_region':1,'withheld_edges':6,'verification':'simulated direct edge oracle, noisy condition fixed 10% independent error per pair and edge; separate fresh check per trial','note':'spectral reactivation uses dominant eigenvector with one retained sign anchor per region; transition counts and BFS are explicit algorithms; not a physical EM simulation'}}
    (P/'circumpunct_associative_thought_77_results.json').write_text(json.dumps(result,indent=2))
    for name in primary: print(name,primary[name], 'rep',rep[name])
    names=['free','goal','verified4','verified8','noisy8','oracle'];labels=['Free','Goal','Verify 4','Verify 8','Noisy 8','Oracle'];x=np.arange(len(names));fig,ax=plt.subplots(1,2,figsize=(11,4.4));
    for j,key in enumerate(['arrival','valid_success','false_edge']):ax[0].bar(x+(j-1)*.24,[primary[n][key]*100 for n in names],.24,label=key.replace('_',' '))
    ax[0].set_xticks(x,labels,rotation=25);ax[0].set_ylim(0,105);ax[0].set_ylabel('Trials (%)');ax[0].legend(fontsize=8);ax[0].set_title('Goal arrival versus grounded paths')
    ax[1].bar(x,[primary[n]['queries'] for n in names]);ax[1].set_xticks(x,labels,rotation=25);ax[1].set_ylabel('Mean evidence queries');ax[1].set_title('Verification cost');fig.tight_layout();fig.savefig(P/'circumpunct_associative_thought_77.png',dpi=160)
if __name__=='__main__':main()
