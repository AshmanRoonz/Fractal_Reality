import numpy as np, json, itertools, functools
from pathlib import Path

SEEDS=list(range(12901,12917)); CONDITIONS=['independent','duplicate','failed','shared']; TRAIN=16000; TEST=4000
NAMES=['A','B','C','D0','D1','D2']; SIZES=[4,4,4,2,2,2]; STATES=(np.arange(8)[:,None]>>np.arange(3))&1
POLICIES=['fixed_ABC','random','best_fixed','greedy_naive','greedy_joint','lookahead_joint','stale_lookahead','full_sensing']

def gen(r,n,condition,perm):
    x=r.integers(8,size=n); bits=STATES[x]; latent=bits.copy()
    if condition=='shared': latent=latent^(r.random((n,3))<.28)
    ordinary=[]
    for pair in [(0,1),(1,2),(0,2)]:
        v=latent[:,pair]^(r.random((n,2))<.15)
        ordinary.append(v@np.array([1,2]))
    if condition=='duplicate': ordinary[2]=ordinary[0].copy()
    if condition=='failed': ordinary[2]=r.integers(4,size=n)
    y=np.column_stack([perm[j][ordinary[j]] for j in range(3)]+[bits[:,j]^(r.random(n)<.05) for j in range(3,6) if False])
    y=np.column_stack([y,bits^(r.random((n,3))<.05)]).astype(int)
    ref=(bits^(r.random((n,3))<.005))@np.array([1,2,4])
    return x,y,ref

class Model:
    def __init__(self,y,ref,naive=False):
        counts=np.zeros((8,4,4,4)); np.add.at(counts,(ref,y[:,0],y[:,1],y[:,2]),1)
        marg=[]
        for i in range(3):
            axes=tuple(j+1 for j in range(3) if j!=i)
            z=counts.sum(axis=axes)+.5; marg.append(z/z.sum(1,keepdims=True))
        product=marg[0][:,:,None,None]*marg[1][:,None,:,None]*marg[2][:,None,None,:]
        self.joint=product if naive else (counts+24*product)/(counts.sum((1,2,3),keepdims=True)+24)
        self.d=[]
        for j in range(3,6):
            c=np.ones((8,2))*.5; np.add.at(c,(ref,y[:,j]),1);self.d.append(c/c.sum(1,keepdims=True))
        self.marg={}
        for mask in itertools.product([False,True],repeat=3):
            self.marg[mask]=self.joint.sum(axis=tuple(j+1 for j in range(3) if not mask[j]))
    @functools.lru_cache(None)
    def mass(self,h):
        obs=dict(h); mask=tuple(j in obs for j in range(3)); p=self.marg[mask][(slice(None),)+tuple(obs[j] for j in range(3) if mask[j])].copy()/8
        for j in range(3,6):
            if j in obs:p*=self.d[j-3][:,obs[j]]
        return p
    @functools.lru_cache(None)
    def posterior(self,h):
        p=self.mass(h);return p/p.sum()
    def entropy(self,h):
        p=self.posterior(h);return -np.sum(p*np.log2(p+1e-300))
    def children(self,h,a):
        for v in range(SIZES[a]):
            child=tuple(sorted(h+((a,v),)));yield child,self.mass(child).sum()/self.mass(h).sum()
    @functools.lru_cache(None)
    def value(self,h,left):
        if left==0:return self.entropy(h),-1
        used={a for a,v in h}; candidates=[]
        for a in range(1,6):
            if a not in used:
                v=sum(w*self.value(ch,left-1)[0] for ch,w in self.children(h,a));candidates.append((v,a))
        return min(candidates)
    def fixed_score(self,pair):
        hsets=itertools.product(*[range(SIZES[a]) for a in (0,)+pair]);out=0.
        for vs in hsets:
            h=tuple(sorted(zip((0,)+pair,vs)));out+=self.mass(h).sum()*self.entropy(h)
        return out
    def clear(self):
        self.mass.cache_clear();self.posterior.cache_clear();self.value.cache_clear()

def evaluate(model,y,x,policy,random_choices=None):
    n=len(x); p=np.empty((n,8)); actions=np.full((n,3),-1,int); actions[:,0]=0
    if policy=='best_fixed': pair=min(itertools.combinations(range(1,6),2),key=model.fixed_score)
    elif policy=='fixed_ABC':pair=(1,2)
    else:pair=None
    hist={}
    def choose(h,left):
        if policy in ['greedy_joint','greedy_naive']:return model.value(h,1)[1]
        return model.value(h,left)[1]
    for i,row in enumerate(y):
        h=((0,int(row[0])),)
        if policy=='full_sensing':h=tuple((a,int(v)) for a,v in enumerate(row))
        else:
            for k in range(2):
                if pair is not None:a=pair[k]
                elif policy=='random':a=int(random_choices[i,k])
                else:a=choose(h,2-k)
                if k==1 and policy not in ['random','fixed_ABC','best_fixed']:
                    key=','.join(NAMES[a0]+str(v) for a0,v in h);hist.setdefault(key,{'n':0,'next':NAMES[a]});hist[key]['n']+=1
                actions[i,k+1]=a;h=tuple(sorted(h+((a,int(row[a])),)))
        p[i]=model.posterior(h)
    pred=p.argmax(1);conf=p.max(1);ok=pred==x; one=np.eye(8)[x]
    return dict(accuracy=float(ok.mean()),confidence=float(conf.mean()),logloss=float(-np.log2(p[np.arange(n),x]+1e-300).mean()),brier=float(np.mean(np.sum((p-one)**2,axis=1))),high_wrong=float(np.mean((conf>=.9)&~ok)),reference_reads=float(3 if policy=='full_sensing' else (actions>=3).sum(1).mean()),reads=6 if policy=='full_sensing' else 3,action_fractions={NAMES[j]:float((actions==j).any(1).mean()) for j in range(1,6)} if policy!='full_sensing' else {NAMES[j]:1. for j in range(1,6)},fixed_pair=[NAMES[j] for j in pair] if pair is not None else None,second_step=hist)

def run(seed):
    r=np.random.default_rng(seed);perm=np.stack([r.permutation(4) for _ in range(3)])
    _,yc,rc=gen(r,TRAIN,'independent',perm); stale=Model(yc,rc);out=[]
    for condition in CONDITIONS:
        _,yt,rt=gen(r,TRAIN,condition,perm); x,y,_=gen(r,TEST,condition,perm); joint=Model(yt,rt);naive=Model(yt,rt,True)
        choices=np.argsort(r.random((TEST,5)),axis=1)[:,:2]+1
        result={}
        for policy in POLICIES:
            m=naive if policy=='greedy_naive' else stale if policy=='stale_lookahead' else joint
            result[policy]=evaluate(m,y,x,policy,choices)
        out.append(dict(seed=seed,condition=condition,metrics=result));joint.clear()
    return out

def summarize(rows):
    out={}
    for c in CONDITIONS:
        out[c]={}
        for p in POLICIES:
            z=[r['metrics'][p] for r in rows if r['condition']==c]; out[c][p]={k:float(np.mean([a[k] for a in z])) for k in ['accuracy','confidence','logloss','brier','high_wrong','reference_reads','reads']};out[c][p]['action_fractions']={j:float(np.mean([a['action_fractions'][j] for a in z])) for j in NAMES[1:]}
    return out

if __name__=='__main__':
    rows=[];path=Path(__file__).with_name('circumpunct_active_perception_129_results.json')
    for s in SEEDS:
        rows.extend(run(s));path.write_text(json.dumps(dict(seeds=SEEDS,train=TRAIN,test=TEST,runs=rows),indent=2));print('completed',s,flush=True)
    summary={g:summarize([r for r in rows if r['seed'] in ss]) for g,ss in [('all',SEEDS),('primary',SEEDS[:12]),('replication',SEEDS[12:])]}
    path.write_text(json.dumps(dict(seeds=SEEDS,train=TRAIN,test=TEST,summary=summary,runs=rows),indent=2))
    for c in CONDITIONS:
        print('\n',c)
        for p,m in summary['all'][c].items():print(p, 'accuracy %.4f logloss %.4f conf %.4f ref %.3f high_wrong %.4f'%(m['accuracy'],m['logloss'],m['confidence'],m['reference_reads'],m['high_wrong']),m['action_fractions'])
