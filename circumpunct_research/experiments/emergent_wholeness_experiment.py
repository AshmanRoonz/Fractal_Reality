"""Experiment 19: predictive local links and conditional recursive grouping.
No group labels used by the learning rule. Second scale invoked externally.
"""
import numpy as np
from sklearn.metrics import adjusted_rand_score
from scipy.sparse.csgraph import connected_components
from scipy.sparse import csr_matrix
N=36; STEPS=2400; TRIALS=40; COST=.28; ALPHA=.006; EXPLORE=.25

def learn(obs, check, rng, cost=COST):
    n=obs.shape[1]; score=np.zeros((n,n)); history=[]; prev=None
    for t,(y,z) in enumerate(zip(obs,check)):
        link=(score>cost)&(score.T>cost); np.fill_diagonal(link,False)
        sample=np.triu(rng.random((n,n))<EXPLORE,1); sample=sample|sample.T|link
        gain=(y-z)[:,None]**2-((y[:,None]+y[None,:])/2-z[:,None])**2
        score+=ALPHA*sample*(gain-score)
        if (t+1)%200==0:
            adj=(score>cost)&(score.T>cost); np.fill_diagonal(adj,False)
            if prev is not None: history.append((np.logical_and(prev,adj).sum(),np.logical_or(prev,adj).sum()))
            prev=adj.copy()
    adj=(score>cost)&(score.T>cost); np.fill_diagonal(adj,False)
    return adj,history

def groups(adj): return connected_components(csr_matrix(adj),directed=False)[1]
def assess(adj, true, observed):
    weights=adj.astype(float)+np.eye(len(adj)); pred=observed@weights.T/weights.sum(1)
    return np.mean((pred-true)**2)
def random_graph(adj,rng):
    n=len(adj); ii,jj=np.triu_indices(n,1); k=int(adj.sum()/2); sel=rng.choice(len(ii),k,replace=False)
    out=np.zeros_like(adj); out[ii[sel],jj[sel]]=True; return out|out.T

def trial(seed,mode='hierarchy',cost=COST):
    rng=np.random.default_rng(seed); perm=rng.permutation(N); small=perm//4; big=small//3
    flat=mode=='flat'
    def draw(t):
        if flat: x=rng.normal(size=(t,N))*np.sqrt(1.1**2+.8**2+.25**2)
        else: x=1.1*rng.normal(size=(t,3))[:,big]+.8*rng.normal(size=(t,9))[:,small]+.25*rng.normal(size=(t,N))
        return x,x+rng.normal(size=x.shape),x+rng.normal(size=x.shape)
    x,y,z=draw(STEPS); adj,h=learn(y,z,rng,cost)
    labels=groups(adj); count=len(set(labels)); mask=~np.eye(N,dtype=bool)
    same=(small[:,None]==small[None,:])&mask; other=(small[:,None]!=small[None,:])&mask
    x2,y2,z2=draw(1000)
    result=dict(count=count,ari=adjusted_rand_score(small,labels),within=adj[same].mean(),outside=adj[other].mean(),degree=adj.sum(1).mean(),mse_self=np.mean((x2-y2)**2),mse_link=assess(adj,x2,y2),mse_rand=assess(random_graph(adj,rng),x2,y2),persist=h[-1][0]/max(1,h[-1][1]))
    # Second stage: externally treat components as agents and give them slow context
    # readings (averages over 8 fast samples); the same pairwise rule is reapplied.
    membership=np.array([labels==i for i in range(count)],float); membership/=membership.sum(1,keepdims=True)
    def context(t):
        slow=1.1*rng.normal(size=(t,3))[:,big] if not flat else 1.1*rng.normal(size=(t,N))
        def reading():
            if flat: noise=rng.normal(size=(t,N))*np.sqrt(.8**2+.25**2+1)/np.sqrt(8)
            else: noise=.8*rng.normal(size=(t,9))[:,small]/np.sqrt(8)+np.sqrt(1+.25**2)*rng.normal(size=(t,N))/np.sqrt(8)
            return (slow+noise)@membership.T
        return slow@membership.T,reading(),reading()
    if count>1:
        x3,y3,z3=context(STEPS); scale=np.sqrt(np.mean((y3-z3)**2)/2); adj2,_=learn(y3/scale,z3/scale,rng,cost)
        gl=groups(adj2); higher=gl[labels]; x4,y4,z4=context(1000)
        result.update(count2=len(set(gl)),ari2=adjusted_rand_score(big,higher),mse_context_self=np.mean((x4-y4)**2),mse_context_link=assess(adj2,x4,y4),mse_context_rand=assess(random_graph(adj2,rng),x4,y4))
    else: result.update(count2=1,ari2=0,mse_context_self=np.nan,mse_context_link=np.nan,mse_context_rand=np.nan)
    return result
if __name__=='__main__':
    for mode,cost,trials in [('hierarchy',.28,TRIALS),('flat',.28,TRIALS),('hierarchy',.15,20),('hierarchy',.4,20)]:
        rows=[trial(1000+i,mode,cost) for i in range(trials)]
        print(mode,cost,trials,flush=True)
        for k in rows[0]: print(k,round(float(np.nanmean([r[k] for r in rows])),5),flush=True)
        print('exact first',sum(r['ari']==1 for r in rows),'exact second',sum(r['ari2']==1 for r in rows),flush=True)
