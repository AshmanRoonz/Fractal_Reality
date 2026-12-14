"""Experiment 130: active causal inference in a known binary path graph.
Only root orientation is unknown; each passive distribution is identical across roots.
Actions clamp one node to +1, cutting incoming edge. No real-world actions.
"""
import itertools,json
from pathlib import Path
import numpy as np
N=5; BUDGET=5; TRAIN=4096; TEST=400; SEEDS=list(range(13001,13025))
X=np.array(list(itertools.product([-1,1],repeat=N))); K=len(X)
POL=['passive','random','fixed_best_repeat','fixed_balanced','adaptive_entropy','adaptive_accuracy','adaptive_noise_aware']
CONDS=['clean','shared_distortion','weak_links']

def likelihood(edges,noise,shared=0.):
    # axis: action (N=passive), causal root, observed state
    dist=np.empty((N+1,N,K))
    trans=np.prod(np.where(X[:,None,:]==X[None,:,:],1-noise,noise),axis=2)
    trans=(1-shared)*trans+shared*trans[:,::-1]
    for a in range(N+1):
        for root in range(N):
            p=np.ones(K)
            for j in range(N):
                if j==a: p*=X[:,j]==1
                elif j==root: p*=.5
                else:
                    parent=j+1 if j<root else j-1
                    e=edges[min(j,parent)]
                    p*=np.where(X[:,j]==X[:,parent],1-e,e)
            dist[a,root]=p@trans
    assert np.allclose(dist.sum(-1),1)
    return dist

def evaluate(seed,cond):
    r=np.random.default_rng(seed); noise=.08
    edges=r.uniform(.07,.25,N-1) if cond!='weak_links' else r.uniform(.18,.44,N-1)
    shared=.28 if cond=='shared_distortion' else 0.
    true=likelihood(edges,noise,shared)
    assert np.max(np.ptp(true[N],axis=0))<1e-12
    cal=X[r.choice(K,TRAIN,p=true[N,0])]
    corr=(cal[:,:-1]*cal[:,1:]).mean(0)/(1-2*noise)**2
    est=np.clip((1-corr)/2,.015,.49)
    naive=likelihood(est,noise); aware=likelihood(est,noise,shared)
    roots=r.integers(N,size=TEST)
    # common random numbers for all policies, indexed by trial, step, action
    u=r.random((TEST,BUDGET,N+1)); obs=np.empty_like(u,dtype=int)
    for a in range(N+1): obs[:,:,a]=(u[:,:,a,None]>np.cumsum(true[a,roots],axis=-1)[:,None,:]).sum(-1).clip(0,K-1)
    random=r.integers(N,size=(TEST,BUDGET)); out={}
    def scores(p,L,objective):
        joint=p[:,None,:,None]*L[None,:N,:,:]
        mass=joint.sum(2)
        if objective=='accuracy': return joint.max(2).sum(-1)
        # expected posterior entropy, negative
        post=joint/np.maximum(mass[:,:,None,:],1e-300)
        return (joint*np.log2(np.maximum(post,1e-300))).sum((2,3))
    init=np.full((1,N),1/N)
    best=int(scores(init,naive,'entropy').argmax())
    # deterministic diverse static schedule: best first then greedily maximize separation of root pairs cumulatively
    sep=np.empty((N,N,N))
    for a in range(N): sep[a]=1-np.sqrt(naive[a,:,None,:]*naive[a,None,:,:]).sum(-1)
    chosen=[]; total=np.zeros((N,N)); mask=np.triu(np.ones((N,N),bool),1)
    for t in range(BUDGET):
        a=int(np.argmax([np.sum(1-np.exp(-3*(total+s)[mask])) for s in sep])); chosen.append(a);total+=sep[a]
    for policy in POL:
        L=aware if policy=='adaptive_noise_aware' else naive
        p=np.full((TEST,N),1/N); history=[]; acts=[]
        for t in range(BUDGET):
            if policy=='passive': a=np.full(TEST,N)
            elif policy=='random': a=random[:,t]
            elif policy=='fixed_best_repeat': a=np.full(TEST,best)
            elif policy=='fixed_balanced': a=np.full(TEST,chosen[t])
            else: a=scores(p,L,'accuracy' if policy=='adaptive_accuracy' else 'entropy').argmax(1)
            y=obs[np.arange(TEST),t,a]; p*=L[a,:,y];p/=p.sum(1,keepdims=True)
            ok=p.argmax(1)==roots
            # predict outcomes of each possible intervention in actual environment
            pred=np.einsum('ir,ark->iak',p,L[:N]); actual=true[:N,roots,:].transpose(1,0,2)
            history.append(dict(accuracy=float(ok.mean()),confidence=float(p.max(1).mean()),logloss=float(-np.log2(p[np.arange(TEST),roots]).mean()),tv=float(.5*np.abs(pred-actual).sum(-1).mean()),confident_wrong=float(((~ok)&(p.max(1)>=.9)).mean())))
            acts.append(np.bincount(a,minlength=N+1).tolist())
        out[policy]={'steps':history,'action_counts':acts}
    return dict(seed=seed,condition=cond,edges=edges.tolist(),estimated=est.tolist(),fixed_schedule=chosen,best_repeat=best,metrics=out)

def main():
    runs=[]
    for c in CONDS:
        for s in SEEDS: runs.append(evaluate(s,c))
        print(c,flush=True)
    summary={}
    for group,ss in [('all',SEEDS),('primary',SEEDS[:16]),('replication',SEEDS[16:])]:
        summary[group]={}
        for c in CONDS:
            rr=[v for v in runs if v['condition']==c and v['seed'] in ss]
            summary[group][c]={p:[{k:float(np.mean([v['metrics'][p]['steps'][t][k] for v in rr])) for k in rr[0]['metrics'][p]['steps'][t]} for t in range(BUDGET)] for p in POL}
    result=dict(seeds=SEEDS,budget=BUDGET,train=TRAIN,test=TEST,conditions=CONDS,runs=runs,summary=summary)
    Path(__file__).with_name('circumpunct_embodied_inquiry_130_results.json').write_text(json.dumps(result,indent=2))
    for c in CONDS:
        print('\n',c)
        for p in POL:
            h=summary['all'][c][p]; print(p, 'acc curve', [round(x['accuracy'],4) for x in h], 'final', {k:round(v,5) for k,v in h[-1].items()})
    print('all runs',len(runs),'policy episodes',len(runs)*TEST*len(POL),'observations',len(runs)*TEST*len(POL)*BUDGET)
if __name__=='__main__':main()
