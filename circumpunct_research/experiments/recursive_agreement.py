"""Synthetic transferable-benefit agreement experiment. All amounts in toy units.
Three pairs, each with two possible projects or no agreement. Signed impacts on
three common resource accounts can offset only within the same account.
Run: python recursive_agreement.py
"""
import numpy as np, csv, itertools
from pathlib import Path
N=10000
rng=np.random.default_rng(20261213)
# Each pair chooses no project, extractive project, or restorative project.
# Private gains are individually variable; costs represent real repair work.
g=np.zeros((N,3,3,2)); h=np.zeros_like(g); e=np.zeros((N,3,3,3))
g[:,:,1,:]=rng.uniform(.1,3.0,(N,3,2)); g[:,:,2,:]=rng.uniform(-.5,2.0,(N,3,2))
h[:,:,1,:]=rng.uniform(0,1.6,(N,3,2)); h[:,:,2,:]=rng.uniform(0,.8,(N,3,2))
# Each project affects all three accounts, with two resource-consuming modes
# distinguished from complementary resource-generating projects.
e[:,:,1,:]=rng.uniform(-2.2,.4,(N,3,3)); e[:,:,2,:]=rng.uniform(-.7,1.8,(N,3,3))
# Accounts are resource units, convertible to repair at cost 1 per unit.
choices=np.array(list(itertools.product(range(3),repeat=3)))
idx=np.arange(N)[:,None]; pairs=np.arange(3)[None,:]
def gather(a,c): return a[idx,pairs,c]
def best(a): return a.argmax(axis=2)
def outcome(c,mode):
    G=gather(g,c); H=gather(h,c); E=gather(e,c)
    part=H if mode!='private' else np.zeros_like(H)
    # Standalone contracts cannot offset impacts with other contracts.
    if mode in ('standalone',): repair=np.maximum(-E,0).sum(axis=1)
    elif mode in ('bundle','blind','reviewed'):
        repair=np.maximum(-E.sum(axis=1),0)
        if mode=='blind': repair[:,2]=0
    else: repair=np.zeros((N,3))
    remaining=np.maximum(-E.sum(axis=1)-repair,0).sum(axis=1)
    payoff=G.sum((1,2))-part.sum((1,2))-repair.sum(axis=1)
    unrem=(H-part).sum((1,2))
    return payoff,unrem,remaining,repair.sum(axis=1),c.astype(bool).sum(axis=1)
# Each standalone pair splits its transferable net surplus equally; zero is opt-out.
private=best(g.sum(axis=3)); internal=best((g-h).sum(axis=3))
stand_val=(g-h).sum(axis=3)-np.maximum(-e,0).sum(axis=3)
stand=best(stand_val); outside=gather(stand_val,stand).sum(axis=1)
# Enumerate bundle proposals from the three local pairs. A feasible bundle
# can distribute the total surplus so each of the six people receives at
# least their individual standalone payoff, even if their assignment changes.
GG=np.stack([g[:,np.arange(3),c].sum((1,2)) for c in choices],1)
HH=np.stack([h[:,np.arange(3),c].sum((1,2)) for c in choices],1)
EE=np.stack([e[:,np.arange(3),c].sum(axis=1) for c in choices],1)
RR=np.maximum(-EE,0)
score=GG-HH-RR.sum(axis=2)
blind_score=GG-HH-RR[:,:,:2].sum(axis=2)
bundle=choices[score.argmax(axis=1)]
blind=choices[blind_score.argmax(axis=1)]
# At review the omitted account is observed. A revision is proposed using
# full reports and the original truthful standalone outside options.
reviewed=bundle.copy()
assert np.all(score.max(axis=1)>=outside-1e-10)
# Verify the allocation of transferable surplus is individually rational.
base_per_person=np.repeat(gather(stand_val,stand)/2,2,axis=1)
extra=score.max(axis=1)-outside
allocated=base_per_person+extra[:,None]/6
assert np.all(allocated>=base_per_person-1e-10)
assert np.allclose(allocated.sum(axis=1),score.max(axis=1))
results={}
for mode,c in [('private',private),('internal',internal),('standalone',stand),('bundle',bundle),('blind',blind),('reviewed',reviewed)]:
    results[mode]=outcome(c,mode)
# New cooperation: pair has no positive standalone contract but executes one in bundle.
new=((stand==0)&(bundle!=0)).any(axis=1)
print('strictly improved',np.mean(extra>1e-9),'new pair',new.mean(),'mean extra',extra.mean())
print('blind realized surplus less than outside',np.mean(score[np.arange(N),blind_score.argmax(axis=1)]<outside-1e-9))
for k,(p,harm,ext,repair,num) in results.items():
    print(k, 'payoff',p.mean(),'unrepaired parts',harm.mean(),'unrepaired external',ext.mean(),'external harm freq',np.mean(ext>1e-9),'repair',repair.mean(),'projects',num.mean(),'net after all harm', (p-harm-ext).mean())
path=Path(__file__).with_name('recursive_agreement.csv')
with path.open('w') as f:
    w=csv.writer(f);w.writerow(['trial','strategy','participant_surplus','unrepaired_parts_cost','unrepaired_external_cost','external_repair_cost','projects','standalone_outside_surplus','new_pair_enabled'])
    for k,vals in results.items():
        for i,row in enumerate(zip(*vals)):
            w.writerow([i,k,*row,outside[i],int(new[i])])
# Mechanism controls: remove positive external effects, or incorrectly allow
# compensation between distinct accounts. Both reuse the same 10,000 worlds.
neg_e=np.minimum(e,0)
neg_stand= (g-h).sum(axis=3)-np.maximum(-neg_e,0).sum(axis=3)
neg_out=neg_stand.max(axis=2).sum(axis=1)
neg_EE=np.stack([neg_e[:,np.arange(3),c].sum(axis=1) for c in choices],1)
neg_score=GG-HH-np.maximum(-neg_EE,0).sum(axis=2)
assert np.allclose(neg_score.max(axis=1),neg_out)
# False pooling pays into one abstract fund, without guaranteeing restoration
# of each specific resource. Even optimal targeted spending of that budget
# cannot cover deficits in excess of the total budget.
pooled_repair=np.maximum(-EE.sum(axis=2),0)
pooled_score=GG-HH-pooled_repair
j=pooled_score.argmax(axis=1); ii=np.arange(N)
shortfall=RR.sum(axis=2)[ii,j]-pooled_repair[ii,j]
print('no complementarity mean bundle gain', (neg_score.max(axis=1)-neg_out).mean())
print('false pooling uncovered harm',shortfall.mean(),'fraction', (shortfall>1e-9).mean())
with Path(__file__).with_name('recursive_agreement_controls.csv').open('w') as f:
    w=csv.writer(f);w.writerow(['trial','no_positive_effects_bundle_gain','false_pooling_uncovered_repair','blind_surplus_after_full_repair','standalone_outside_surplus'])
    neg_gain=neg_score.max(axis=1)-neg_out; blind_j=blind_score.argmax(axis=1)
    for i in range(N):w.writerow([i,neg_gain[i],shortfall[i],score[i,blind_j[i]],outside[i]])
