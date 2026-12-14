"""RTM toy society: ternary reserves, reports, scarce common resource, verification.
Run: python rtm_society.py --output rtm_society_results.csv
No external data. Audits are free in the resource model; penalty is a separate utility cost.
"""
import argparse, csv
import numpy as np

N=9; BUDGET=3; SHOCK=.38; TRIALS=512; STEPS=400; BURN=100; SEED=20261211
AUDITS=[0,.25,.5,.75,1.]
# Same random streams for each scenario, independent across trials.
# Reports 0/1/2 correspond to balanced ternary -1/0/+1.
def simulate(audit, peer_liars, focal_lies, budget=BUDGET):
    rng=np.random.default_rng(SEED)
    q=np.ones((TRIALS,N),dtype=np.int8)
    # Focal agent is index 0. Randomly choose peer identities in every trial.
    ordering=np.argsort(rng.random((TRIALS,N-1)),axis=1)
    liars=np.zeros_like(q,dtype=bool); liars[:,0]=focal_lies
    np.put_along_axis(liars,ordering[:,:peer_liars]+1,True,axis=1)
    totals=np.zeros((TRIALS,7))
    for t in range(STEPS):
        q=np.maximum(0,q-(rng.random(q.shape)<SHOCK))
        false=liars & (q==1)
        detected=false & (rng.random(q.shape)<audit)
        reported=np.where(false & ~detected,0,q)
        # Low reported reserve first; independent random tie-breaks.
        order=np.argsort(reported+rng.random(q.shape),axis=1)
        selected=np.zeros_like(q,dtype=bool)
        np.put_along_axis(selected,order[:,:budget],True,axis=1)
        selected &= reported<2
        q=np.minimum(2,q+selected)
        if t>=BURN:
            totals+=np.column_stack((q[:,0]/2,q.mean(axis=1)/2,(q[:,0]>0),(q>0).mean(axis=1),(q>0).all(axis=1),detected[:,0],false[:,0]))
    return totals/(STEPS-BURN)

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--output',default='rtm_society_results.csv'); args=parser.parse_args()
    rows=[]
    for peers in (0,4,8):
        for a in AUDITS:
            h=simulate(a,peers,False); l=simulate(a,peers,True)
            delta=l[:,0]-h[:,0]; cost=l[:,5]-h[:,5]
            for penalty in (0.,.25,.5):
                d=delta-penalty*cost
                rows.append(dict(peer_liars=peers,audit=a,penalty=penalty,honest_reserve=h[:,0].mean(),liar_reserve=l[:,0].mean(),honest_focal_viability=h[:,2].mean(),liar_focal_viability=l[:,2].mean(),honest_society_viability=h[:,3].mean(),liar_society_viability=l[:,3].mean(),honest_joint=h[:,4].mean(),liar_joint=l[:,4].mean(),liar_detected=l[:,5].mean(),liar_attempted=l[:,6].mean(),net_advantage=d.mean(),paired_se=d.std(ddof=1)/np.sqrt(TRIALS)))
    with open(args.output,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for r in rows:
        if r['penalty']==0.25:
            print('peers',r['peer_liars'],'audit',r['audit'],'reserve advantage',round(r['liar_reserve']-r['honest_reserve'],4),'net',round(r['net_advantage'],4),'SE',round(r['paired_se'],4),'joint H/L',round(r['honest_joint'],4),round(r['liar_joint'],4),'mean H/L',round(r['honest_society_viability'],4),round(r['liar_society_viability'],4),'detect',round(r['liar_detected'],4))
if __name__=='__main__': main()
