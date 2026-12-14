"""RCI R6: temporary compositional agents and transfer under component drift.
Run: python rci_interdisciplinary.py --runs 240 --out results
Dependencies: Python 3.10+, NumPy. All labels are synthetic; costs are proxy counts.
"""
import argparse, csv, itertools, json
from pathlib import Path
import numpy as np

SEED=20261213
RAW=list(itertools.combinations(range(8),2))
P=8; K=6; H=100; T=6*H; CAP=2; NOISE=.04; HOLD=40
X=np.arange(256,dtype=np.uint16)
LOW=np.stack([((X>>a)^(X>>b))&1 for a,b in RAW],axis=1).astype(bool)
ROUTES=[(a,b,g) for a,b in itertools.combinations(range(P),2) for g in (0,1)]
RA,RB,RG=np.array(ROUTES).T
FLAT_ROUTES=[(a,b,g) for a,b in itertools.combinations(range(len(RAW)),2) for g in (0,1)]
FA,FB,FG=np.array(FLAT_ROUTES).T
FLAT=np.where(FG, LOW[:,FA]|LOW[:,FB], LOW[:,FA]&LOW[:,FB])
# Full direct class covers every generated upper function. Deduplicate equivalent functions.
FLAT=np.unique(FLAT.T,axis=0).T.copy()
POLICIES=['flat_archive','flat_reset','modular_reset','modular_archive','modular_frozen_parts','modular_oracle_parts']

def top_prediction(low):
    return np.where(RG,low[RA]|low[RB],low[RA]&low[RB])

def gate_table(lower,route):
    a,b,g=route
    return LOW[:,lower[a]]|LOW[:,lower[b]] if g else LOW[:,lower[a]]&LOW[:,lower[b]]

def world(rng,diagnostics="targeted"):
    initial=rng.choice(len(RAW),P,replace=False)
    # Two returning projects both use specialist 0. Select disjoint raw supports
    # for their partners to avoid accidental degeneracy of the target function.
    partner=[j for j in range(1,P) if not set(RAW[initial[j]])&set(RAW[initial[0]])]
    if not partner: return world(rng,diagnostics)
    j=int(rng.choice(partner)); k=int(rng.choice(partner))
    upper=[(0,j,0),(0,k,1)]
    for idx in range(4):
        # C returns unchanged: its tasks do not depend on the changing specialist.
        a,b=sorted(rng.choice(np.arange(1,P) if idx>=2 else P,2,replace=False)); upper.append((int(a),int(b),int(rng.integers(2))))
    old=initial.copy(); new=initial.copy()
    choices=[q for q in range(len(RAW)) if q not in initial and not set(RAW[q])&set(RAW[initial[j]]) and not set(RAW[q])&set(RAW[initial[k]])]
    if not choices: return world(rng,diagnostics)
    new[0]=rng.choice(choices)
    upper_new=upper.copy()
    # In returning B, alter the upper relationship itself, not merely a constituent.
    for i in [2,3]:
        options=[q for q in ROUTES if q!=upper[i] and not np.array_equal(gate_table(new,q),gate_table(new,upper[i]))]
        upper_new[i]=options[int(rng.integers(len(options)))]
    lower_by_phase=[old]*3+[new]*3; upper_by_phase=[upper]*4+[upper_new]*2
    # Same raw observations and labels supplied to all policies.
    prex=rng.integers(256,size=(P,40)); pren=rng.random((P,40))<NOISE
    xx=rng.integers(256,size=T); auxx=rng.integers(256,size=T); auxj=rng.integers(P,size=T)
    # During held-out transfer window, independent diagnostics focus on changed part.
    # No high-level labels are supplied to any policy then.
    if diagnostics=="targeted": auxj[3*H:3*H+HOLD]=0
    auxnoise=rng.random(T)<NOISE; topnoise=rng.random(T)<NOISE
    jobs=np.array([2*(t//H%3)+int(rng.random()>.55) for t in range(T)])
    surprise=rng.random(T)<.04; jobs[surprise]=rng.integers(K,size=surprise.sum())
    y=np.empty(T,dtype=bool); auxy=np.empty(T,dtype=bool)
    for t in range(T):
        ph=t//H; lower=lower_by_phase[ph]; a,b,g=upper_by_phase[ph][jobs[t]]
        l=LOW[xx[t],lower]; y[t]=(l[a]|l[b]) if g else (l[a]&l[b]); auxy[t]=LOW[auxx[t],lower[auxj[t]]]^auxnoise[t]
    return initial,lower_by_phase,prex,pren,xx,auxx,auxj,auxy,jobs,y,topnoise

class Module:
    def __init__(self,n): self.loss=np.zeros(n); self.err=0.; self.last=-1
    def learn(self,pred,y):
        best=int(self.loss.argmin()); self.err=.8*self.err+.2*(pred[best]!=y)
        decay=.70 if self.err>.32 else .96
        self.loss*=decay; self.loss+=(pred!=y)

def simulate(data,policy,diagnostics="targeted"):
    initial,lower_phase,prex,pren,xx,auxx,auxj,auxy,jobs,y,topnoise=data
    flat=policy.startswith('flat'); archive=not policy.endswith('reset'); frozen=policy=='modular_frozen_parts'; oracle=policy=='modular_oracle_parts'
    n=FLAT.shape[1] if flat else len(ROUTES)
    parts=[Module(len(RAW)) for _ in range(P)]
    if not flat:
        for j,m in enumerate(parts):
            for x,flip in zip(prex[j],pren[j]): m.learn(LOW[x],LOW[x,initial[j]]^flip)
    active={}; memory={}; result=[]; births=retire=restored=0; checks=0; aux_checks=0; storage_peak=0
    for t,j0 in enumerate(jobs):
        j=int(j0); ph=t//H
        if j not in active:
            if len(active)==CAP:
                old=min(active,key=lambda q:active[q].last); m=active.pop(old); retire+=1
                if archive: memory[old]=m
            if j in memory:
                m=memory.pop(j); restored+=1
                # Same age-related discount for all reactivated collective agents.
                m.loss*=np.exp(-(t-m.last)/250); m.err=0.
            else: m=Module(n)
            active[j]=m; births+=1
        m=active[j]; m.last=t
        if flat: pred=FLAT[xx[t]]
        else:
            lower=lower_phase[ph] if oracle else [p.loss.argmin() for p in parts]
            pred=top_prediction(LOW[xx[t],lower])
        best=int(m.loss.argmin()); correct=int(pred[best]==y[t]); checks+=n
        # independent top feedback unavailable for first HOLD steps of phase 3
        withheld=3*H<=t<3*H+HOLD
        if not withheld: m.learn(pred,y[t]^topnoise[t]); checks+=n
        if not flat and not frozen and not oracle and not (withheld and diagnostics=="none"):
            parts[int(auxj[t])].learn(LOW[auxx[t]],auxy[t]); aux_checks+=len(RAW)
        storage_peak=max(storage_peak,len(active)+len(memory))
        result.append((ph,t%H,correct,int(j<2),int(withheld)))
    a=np.array(result); ret={'accuracy':float(a[:,2].mean()), 'births':births,'retirements':retire,'restorations':restored,'top_candidate_evaluations':checks,'aux_candidate_evaluations':aux_checks,'pretrain_candidate_evaluations':0 if flat or oracle else P*40*len(RAW),'peak_top_score_entries':storage_peak*n,'lower_score_entries':0 if flat else P*len(RAW),'phase_accuracy':[float(a[a[:,0]==ph,2].mean()) for ph in range(6)]}
    # Only A's intended tasks, excluding surprise requests, in the feedback embargo.
    for label,mask in [('transfer_holdout',(a[:,0]==3)&(a[:,1]<HOLD)&(a[:,3]==1)),('transfer_late',(a[:,0]==3)&(a[:,1]>=HOLD)&(a[:,3]==1)),('upper_change_first40',(a[:,0]==4)&(a[:,1]<HOLD)),('unchanged_return_first40',(a[:,0]==5)&(a[:,1]<HOLD))]:
        ret[label]=float(a[mask,2].mean())
    return ret

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--runs',type=int,default=240); ap.add_argument('--out',type=Path,default=Path('results')); ap.add_argument('--diagnostics',choices=['targeted','uniform','none'],default='targeted');args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for run in range(args.runs):
        data=world(np.random.default_rng(SEED+run*7919),args.diagnostics)
        for p in POLICIES: rows.append({'run':run,'policy':p,**simulate(data,p,args.diagnostics)})
    # Paired uncertainty across environments, not correlated time steps.
    metrics=[k for k in rows[0] if k not in ['run','policy','phase_accuracy']]; summary={}
    for p in POLICIES:
        rr=[x for x in rows if x['policy']==p]; summary[p]={k:float(np.mean([x[k] for x in rr])) for k in metrics};summary[p]['phase_accuracy']=np.mean([x['phase_accuracy'] for x in rr],axis=0).tolist()
    comparisons={}
    for a,b in [('modular_archive','flat_archive'),('modular_archive','modular_reset'),('modular_archive','modular_frozen_parts')]:
        aa=[x for x in rows if x['policy']==a];bb=[x for x in rows if x['policy']==b]; cc={}
        for k in ['accuracy','transfer_holdout','transfer_late','unchanged_return_first40','upper_change_first40']:
            d=np.array([x[k]-y[k] for x,y in zip(aa,bb)]);m=d.mean();se=d.std(ddof=1)/np.sqrt(len(d));cc[k]={'mean_difference':float(m),'ci95_normal':[float(m-1.96*se),float(m+1.96*se)]}
        comparisons[a+'_minus_'+b]=cc
    obj={'seed':SEED,'diagnostics':args.diagnostics,'runs':args.runs,'steps':T,'policies':POLICIES,'raw_candidates':len(RAW),'composite_candidates':len(ROUTES),'flat_candidates':FLAT.shape[1],'noise':NOISE,'active_upper_capacity':CAP,'feedback_embargo':HOLD,'summary':summary,'paired_comparisons':comparisons}
    (args.out/'rci_r6_summary.json').write_text(json.dumps(obj,indent=2));
    with (args.out/'rci_r6_runs.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print(json.dumps(obj,indent=2))
if __name__=='__main__': main()
