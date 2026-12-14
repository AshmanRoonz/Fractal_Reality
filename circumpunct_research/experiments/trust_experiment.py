"""Experiment 16: learned, revisable source reliability.
Run: python trust_experiment.py (NumPy only). Synthetic binary facts; no real-world data.
All predictions occur BEFORE the current audit is revealed. Each method sees the same reports.
"""
import numpy as np

N, T, CHANGE = 2000, 600, 300
ALPHA = .12
EPS = .05
METHODS = ['majority','frozen','adaptive audited','adaptive nonnegative','consensus feedback','oracle']

def predict(votes, reliability, nonnegative=False):
    r = np.clip(reliability, EPS, 1-EPS)
    w = np.log(r/(1-r))
    if nonnegative: w = np.maximum(w, 0)
    # Deterministic tie rule: fall back to unweighted majority, then +1.
    score = np.sum(w*votes, axis=1)
    majority = np.where(votes.sum(axis=1)>=0,1,-1)
    return np.where(abs(score)<1e-12, majority, np.where(score>0,1,-1))

def run(audit_rate=.15, audit_accuracy=.95, corrupt_after=False, alpha=ALPHA, seed=160):
    rng=np.random.default_rng(seed)
    estimates=np.full((N,9), .5)
    consensus_est=estimates.copy()
    frozen=estimates.copy()
    history=np.zeros((T,len(METHODS)))
    trial_scores=np.zeros((N,len(METHODS)))
    rel_history=np.zeros((T,2))
    audit_history=np.zeros(T)
    for t in range(T):
        r=np.array([.85]*5+[.55]*4) if t<CHANGE else np.array([.25]*5+[.9]*4)
        truth=rng.choice([-1,1],N)
        votes=truth[:,None]*np.where(rng.random((N,9))<r,1,-1)
        audit=rng.random(N)<audit_rate
        q=.15 if corrupt_after and t>=CHANGE else audit_accuracy
        label=truth*np.where(rng.random(N)<q,1,-1)
        majority=np.where(votes.sum(axis=1)>0,1,-1)
        pred=np.column_stack([majority,predict(votes,frozen),predict(votes,estimates),predict(votes,estimates,True),predict(votes,consensus_est),predict(votes,r)])
        correct=pred==truth[:,None]
        history[t]=correct.mean(axis=0)
        if t>=CHANGE: trial_scores+=correct
        rel_history[t]=[estimates[:,:5].mean(),estimates[:,5:].mean()]
        audit_history[t]=audit.mean()
        # Independent outcomes are available only for audited cases, after prediction.
        estimates[audit]=(1-alpha)*estimates[audit]+alpha*(votes[audit]==label[audit,None])
        if t<CHANGE: frozen=estimates.copy()
        # Circular control: agreement with other sources (leave-one-out majority)
        # is treated as reliability; a tied peer vote gives half credit.
        peer_score=votes.sum(axis=1)[:,None]-votes
        agreement=np.where(peer_score==0,.5,(votes*np.sign(peer_score)>0).astype(float))
        consensus_est=(1-alpha)*consensus_est+alpha*agreement
    return history,trial_scores/(T-CHANGE),rel_history,audit_history

if __name__=='__main__':
    for name,rate,acc,corrupt in [('baseline',.15,.95,False),('sparse audits',.03,.95,False),('no audits',0,.95,False),('corrupt audits',.15,.95,True),('noisy audits',.15,.65,False)]:
        h, scores, rel, audit=run(rate,acc,corrupt)
        print('\n'+name, 'audit fraction',audit.mean())
        print('method | pre-change last 100 | first 30 after change | last 100 | all post-change')
        for i,m in enumerate(METHODS):
            print(m,*(f'{100*v:.2f}' for v in [h[200:300,i].mean(),h[300:330,i].mean(),h[500:,i].mean(),h[300:,i].mean()]))
        print('reliability estimates at 299, 330, 400, 599:',rel[[299,330,400,599]])
        if name=='baseline':
            print('trajectory: time, majority, frozen, adaptive, consensus; 20-step windows')
            for t in [200,280,300,320,340,360,400,500,580]:
                print(t, np.round(h[t:t+20][:,[0,1,2,4]].mean(axis=0)*100,2))
            delta=scores[:,2]-scores[:,0]
            print('paired post-change improvement, SE:',delta.mean(),delta.std(ddof=1)/np.sqrt(N))
    print('\nSensitivity to learning rate:')
    for a in [.03,.06,.12,.25,.5]:
        h,*_=run(alpha=a)
        print(a, np.round(100*h[300:].mean(axis=0),2))
