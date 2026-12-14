"""Experiment 13: reciprocal correction vs obedience, reproducible synthetic model.
Requires NumPy. No empirical claims about human groups are implied.
"""
import numpy as np

N=100_000
M=8
SEED=1301
THRESHOLD=.7


def run(scenario, audit_noise=.5, threshold=THRESHOLD):
    rng=np.random.default_rng(SEED)
    truth=rng.normal(size=N)
    authority=truth+rng.normal(0,.55,N)
    private=truth[:,None]+rng.normal(0,.9,(N,M))
    audit=truth+rng.normal(0,audit_noise/np.sqrt(3),N) # mean of 3 independent measurements
    fault=rng.random(N)<.2
    bias=2*rng.choice([-1.,1.],size=N)*fault
    if scenario in ('authority fault','shared fault'):
        authority+=bias
    if scenario in ('peer fault','shared fault'):
        private+=bias[:,None]
    if scenario=='shared fault':
        audit+=bias
    peer=np.mean(private,axis=1)
    # No authority or peer has a veto. Same discrepancy threshold in both directions.
    challenge=np.abs(authority-peer)>threshold
    peer_wins=np.abs(peer-audit)<np.abs(authority-audit)
    candidate=np.where(peer_wins,peer,authority)
    pooled=(authority+peer)/2
    public=np.where(challenge,(candidate+audit)/2,pooled)
    random_challenge=rng.random(N)<challenge.mean()
    random_public=np.where(random_challenge,(candidate+audit)/2,pooled)
    # Individuals may also revise private estimates using the public estimate.
    revised=(private+public[:,None])/2
    rmse=lambda v: np.sqrt(np.mean((v-truth.reshape((-1,)+(1,)*(v.ndim-1)))**2))
    aw=(np.abs(peer-truth)<np.abs(authority-truth))
    audit_decision_correct=np.mean(peer_wins[challenge]==aw[challenge]) if challenge.any() else float('nan')
    authority_yields=challenge&peer_wins
    peer_yields=challenge&~peer_wins
    return dict(obedience=rmse(authority), individual=rmse(private), peer_mean=rmse(peer),
                pool=rmse(pooled), random_audit=rmse(random_public), audit_only=rmse(audit), reciprocal=rmse(public), revised=rmse(revised),
                challenge=challenge.mean(), adjudication=audit_decision_correct,
                authority_yields=authority_yields.mean(), peer_yields=peer_yields.mean(),
                authority_yield_correct=np.mean(aw[authority_yields]) if authority_yields.any() else float('nan'),
                peer_yield_correct=np.mean(~aw[peer_yields]) if peer_yields.any() else float('nan'),
                authority_improved=np.mean(np.abs(public-truth)<np.abs(authority-truth)),
                private_improved=np.mean(np.abs(revised-truth[:,None])<np.abs(private-truth[:,None])),
                shared_fault_missed=np.mean(~challenge[fault]) if scenario=='shared fault' else float('nan'))

if __name__=='__main__':
    for s in ['independent','authority fault','peer fault','shared fault']:
        d=run(s)
        print(s, '\n', ' '.join(f'{k}={v:.5f}' for k,v in d.items()))
    print('Sensitivity to audit quality, authority fault:')
    for noise in [.25,.5,1.,2.,4.]:
        d=run('authority fault',audit_noise=noise)
        print(noise, ' '.join(f'{k}={d[k]:.5f}' for k in ['reciprocal','adjudication','pool','obedience']))
    print('Sensitivity to challenge threshold, authority fault:')
    for threshold in [0,.35,.7,1.4,2.8]:
        d=run('authority fault',threshold=threshold)
        print(threshold, ' '.join(f'{k}={d[k]:.5f}' for k in ['reciprocal','challenge','adjudication']))
