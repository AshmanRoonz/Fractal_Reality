"""Logical comparison experiment, extending experiment 79; no physical EM.
Comparator faults leave sensing, local candidates, communication and actuation intact.
"""
from pathlib import Path
import json
import numpy as np
from circumpunct_persistent_center_79 import world,T,CHANGE
P=Path(__file__).resolve().parent
SEEDS=list(range(16))+list(range(100,108))
MODES=['fixed_root','rotating_root','rotating_chain','health_aware_chain']
CONDITIONS=['none','targeted','balanced']
WINDOWS=[(200,240),(320,360),(480,520)]
def failure(t,c):
    if c=='none':return -1
    for j,(a,b) in enumerate(WINDOWS):
        if a<=t<b:return 0 if c=='targeted' else j
    return -1

def select(bids,t,mode,failed):
    root=0 if mode=='fixed_root' else t%3
    if mode in ('fixed_root','rotating_root'):
        if root==failed:return None
        other=[i for i in range(3) if i!=root]
        return max(max(bids[root],bids[other[0]]),bids[other[1]])
    order=[(root+i)%3 for i in range(3)]
    if mode=='health_aware_chain' and failed>=0:order=[failed]+[i for i in order if i!=failed]
    if failed in order[1:]:return None
    return max(max(bids[order[0]],bids[order[1]]),bids[order[2]])

def run(w,mode,c):
    need=np.full(3,.25);belief=np.full((12,3),1/3);pending=None;trace=[];decisions=[]
    for t in range(T):
        need+=w['load'][t];acted=False;success=False
        if pending is not None:
            n,a,s=pending;acted=True;success=a==w['truth'][t,w['ids'][t,n]]
            need[n]=max(0,need[n]-(.52 if success else -.06))
            observed=bool(success)^bool(w['noise'][t]<.05)
            like=np.full(3,.05 if observed else .95);like[a]=.95 if observed else .05
            post=belief[s]*like;belief[s]=post/post.sum()
        belief=.995*belief+.005/3
        slots=w['routes'][0][t];quant=np.clip(np.round(100*need),0,65535).astype(int)
        bids=[(int(quant[n]),-n,int(belief[slots[n]].argmax())) for n in range(3)]
        failed=failure(t,c);winner=select(bids,t,mode,failed)
        pending=None if winner is None else (-winner[1],winner[2],int(slots[-winner[1]]))
        decisions.append(-1 if pending is None else pending[0]*3+pending[1])
        trace.append([np.mean(need**2),need.mean(),acted,success,winner is not None,failed>=0])
    z=np.array(trace);out={}
    for label,mask in [('all',np.ones(T,bool)),('fault_windows',np.isin(np.arange(T),np.concatenate([np.arange(a,b) for a,b in WINDOWS]))),('late',np.arange(T)>=550)]:
        q=z[mask];out[label]={'rms_need':float(np.sqrt(q[:,0].mean())),'commit_rate':float(q[:,4].mean()),'correct_actions_per_tick':float(q[:,3].mean()),'action_accuracy':float(q[:,3].sum()/max(1,q[:,2].sum()))}
    return out,z,np.array(decisions)

def main():
    rows=[];traces=[];eq=[]
    for seed in SEEDS:
        w=world(seed);r={};tr={};ds={}
        for c in CONDITIONS:
            r[c]={};tr[c]={};ds[c]={}
            for m in MODES:r[c][m],tr[c][m],ds[c][m]=run(w,m,c)
        eq.append(all(np.array_equal(ds['none'][MODES[0]],ds['none'][m]) and np.array_equal(tr['none'][MODES[0]],tr['none'][m]) for m in MODES))
        rows.append(r);traces.append(tr)
    def summary(rs):
        return {c:{m:{p:{k:float(np.mean([r[c][m][p][k] for r in rs])) for k in rs[0][c][m][p]} for p in ['all','fault_windows','late']} for m in MODES} for c in CONDITIONS}
    result={'settings':{'seeds':SEEDS,'steps':T,'fault_windows':WINDOWS,'environment_change':CHANGE,'comparison_slots':2,'logical_candidate_messages_per_tick':2,'candidate_bits_per_message':20,'max_actions_per_tick':1,'health_aware_extra_information':'perfect comparator health each tick; not in message budget','fault_scope':'comparison logic only; sensors, messages, local proposals and actuators remain available','no_fault_exact_trace_match':eq,'environment':'experiment 79 world, no dormancy or remapping; original load still reduced at 200–240; one tick actuation latency; same Bayesian update across modes; logical budget only, not actual transport'},'primary':summary(rows[:16]),'replication':summary(rows[16:]),'per_seed':rows}
    (P/'circumpunct_causal_aperture_80_results.json').write_text(json.dumps(result,indent=2))
    print('Exact no-fault matches',sum(eq),'/',len(eq))
    for split in ['primary','replication']:
        print(split)
        for c in CONDITIONS:
            for m in MODES:
                v=result[split][c][m];print(c,m,'commit',round(v['fault_windows']['commit_rate'],4),'fault rms',round(v['fault_windows']['rms_need'],4),'all rms',round(v['all']['rms_need'],4),'late acc',round(v['late']['action_accuracy'],4))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(1,2,figsize=(12,4.5));labels=['Fixed root','Rotating root','Rotating chain','Health-aware chain']
    for m,l in zip(MODES,labels):
        y=np.mean([tr['targeted'][m][:,1] for tr in traces[:16]],axis=0);ax[0].plot(np.arange(T),y,label=l)
    for a,b in WINDOWS:ax[0].axvspan(a,b,color='gray',alpha=.13)
    ax[0].axvline(CHANGE,color='black',ls=':');ax[0].set(xlabel='Step',ylabel='Mean unmet need',title='Targeted comparator outages');ax[0].legend(fontsize=8)
    x=np.arange(4);s=result['primary'];ax[1].bar(x-.18,[s['targeted'][m]['fault_windows']['commit_rate'] for m in MODES],.36,label='Fixed node fails');ax[1].bar(x+.18,[s['balanced'][m]['fault_windows']['commit_rate'] for m in MODES],.36,label='Different node each outage');ax[1].set_xticks(x,labels,rotation=25,ha='right');ax[1].set(ylim=(0,1.08),ylabel='Decision completion fraction',title='Availability during faults');ax[1].legend(fontsize=8);fig.tight_layout();fig.savefig(P/'circumpunct_causal_aperture_80.png',dpi=150)
if __name__=='__main__':main()
