"""Toy procurement: 9 agents, 3 restoration tasks; independent private costs.
Exact conditional expected utilities for unilateral deviations (fixed random tie rule,
continuous costs; exact ties have probability zero). Audits assume a noisy oracle
and trusted correction; VCG uses no private-state oracle. Coordinator experiments
use separate trusted replay of public bids. Python/numpy only.
"""
import numpy as np, csv
from pathlib import Path
N,K,R=9,3,20000
rng=np.random.default_rng(6132026)
c=rng.uniform(.5,3.5,(R,N)); order=np.argsort(c,axis=1); sc=np.sort(c,axis=1)
w=c<sc[:,K,None]; t=np.where(w,sc[:,K,None],sc[:,K-1,None]); grid=np.arange(0,4.01,.25)
base=-c*w
rows=[]
for name,q,confirm,fine,credit in [('unpaid',0,False,0,False),('audit25_single_F4',.25,False,4,False),('audit25_review_F4',.25,True,4,False),('audit25_review_F16',.25,True,16,False),('critical_payment',0,False,0,True)]:
    e=.1; maj=3*e**2*(1-e)+e**3
    fp=q*e*(maj if confirm else 1); tp=q*(1-e)*(1-maj if confirm else 1)
    true_u=(t-c)*w if credit else base-fp*fine
    best=true_u.copy()
    for b in grid:
        assigned=b<t
        if credit: u=(t-c)*assigned
        else: u=(1-tp)*(-c*assigned)+tp*base-tp*fine
        best=np.maximum(best,u)
    gain=best-true_u
    rows.append(dict(mechanism=name,agent_cases=c.size,deviations=c.size*len(grid),profitable_pct=100*np.mean(gain>1e-10),mean_best_gain=gain.mean(),max_best_gain=gain.max(),false_sanction_pct=100*fp,lie_sanction_pct=100*tp,truth_audit_cost_per_round=N*q*(.03+(e*3*.03 if confirm else 0)),truth_compensation_per_round=(K*sc[:,K]).mean() if credit else 0,truth_real_work_cost=sc[:,:K].sum(1).mean(),min_truth_expected_utility=true_u.min()))
# public rule replay: coordinator swaps one winner with one loser in 20% rounds.
fault=rng.random(R)<.2
bad=w.copy(); rr=np.arange(R); lose=order[:,K]; win=order[:,0]
bad[rr[fault],win[fault]]=False; bad[rr[fault],lose[fault]]=True
# three independent noisy reviewers say whether rule violated; independent trusted
# replay adjudicates every challenge, never changes a correct allocation.
u=rng.random((R,3)); flags=np.where(fault[:,None],u<.9,u<.1)
coord=[]
for name,num in [('no_appeal',0),('one_reviewer',1),('three_reviewers',3)]:
    challenge=flags[:,:num].sum(1)>num/2 if num else np.zeros(R,bool)
    final=np.where(challenge[:,None],w,bad)
    correct=np.all(final==w,axis=1)
    excess=(c*final).sum(1)-sc[:,:K].sum(1)
    cost=num*.02+challenge*.04
    coord.append(dict(mechanism=name,rounds=R,initial_faults=fault.sum(),remaining_faults=(~correct).sum(),correct_pct=100*correct.mean(),false_challenges_pct=100*challenge[~fault].mean(),mean_excess_work_cost=excess.mean(),mean_review_cost=cost.mean(),mean_total_excess_cost=(cost+excess).mean()))
# Coalition: one winner plus first losing bidder; loser bids above fifth-lowest cost.
# Winner shares increased critical-price surplus with loser; no unilateral gain for loser.
coal_gain=sc[:,K+1]-sc[:,K]
print('coalition gain mean/max/positive',coal_gain.mean(),coal_gain.max(),(coal_gain>0).mean())
for r in rows+coord: print(r)
for name,data in [('truth_safe_governance',rows),('truth_safe_coordinator',coord),('truth_safe_coalition',[dict(rounds=R,positive_pct=100*(coal_gain>0).mean(),mean_pair_gain=coal_gain.mean(),max_pair_gain=coal_gain.max())])]:
    with Path(__file__).with_name(name+'.csv').open('w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=data[0]);wr.writeheader();wr.writerows(data)
