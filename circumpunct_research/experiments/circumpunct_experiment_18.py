#!/usr/bin/env python3
"""Experiment 18: topology-aware adaptation in synthetic oscillator networks.
Requires the included circumpunct_experiment_17.py. No laboratory measurements.
Run with OPENBLAS_NUM_THREADS=1 python circumpunct_experiment_18.py
"""
import sys,csv,json,time,zipfile
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(OUT))
import circumpunct_experiment_17 as p
SEEDS=list(range(300,336))
ARMS=['frozen','fast','dual','topology','shuffled_topology']
RHO=0.15; ORIGINAL_IN=0.35; ORIGINAL_OUT=0.90

def write_csv(filename,rows):
    with (OUT/filename).open('w',newline='') as f:
        writer=csv.DictWriter(f,list(rows[0]));writer.writeheader();writer.writerows(rows)

def adaptive_step(s,W0,labels):
    diff=s.theta[None,:]-s.theta[:,None]
    s.theta=(s.theta+p.DT*(s.omega+(p.K/p.N)*(s.W*np.sin(diff)).sum(axis=1))+np.pi)%(2*np.pi)-np.pi
    s.H+=p.DT*(np.cos(diff)-s.H)/p.TAU_H
    s.H=(s.H+s.H.T)*0.5;np.fill_diagonal(s.H,0)
    i,j=p.TRI;cross=(labels[i]!=labels[j]); orig=np.maximum(W0[p.TRI]-p.BASE,0)
    fast=np.maximum(s.H[p.TRI],0)**2+0.001
    weights=np.zeros_like(orig)
    for mask,fraction,retention in ((~cross,1-RHO,ORIGINAL_IN),(cross,RHO,ORIGINAL_OUT)):
        old=orig[mask];new=fast[mask]
        if len(old)==0:continue
        old=old/max(old.sum(),1e-15);new=new/new.sum()
        weights[mask]=s.budget*fraction*(retention*old+(1-retention)*new)
    target=np.zeros_like(s.W)
    target[p.TRI]=p.BASE+weights
    target[(j,i)]=p.BASE+weights
    s.W+=p.DT*p.FAST_RATE*(target-s.W)
    s.W=(s.W+s.W.T)/2;np.fill_diagonal(s.W,0)

def run(seed,arm,trace=False):
    s=p.clone(p.formed(seed));W0=s.W.copy();orig_budget=s.budget
    original_labels,_=p.memberships(W0)
    labels=original_labels.copy()
    if arm=='shuffled_topology':labels=np.random.default_rng(654321+seed).permutation(labels)
    p.frequency_shock(s)
    samples=[];history=[]
    def step(st):
        if arm in ('topology','shuffled_topology'):adaptive_step(st,W0,labels)
        else:p.step(st,arm)
    for t in range(p.FOLLOW):
        step(s)
        if t>=p.FOLLOW-100 and t%5==0:samples.append(s.theta.copy())
        if trace and t%10==0:
            new_labels,_=p.memberships(s.W)
            eigen=np.linalg.eigvalsh(np.diag(s.W.sum(axis=1))-s.W)
            history.append([t*p.DT,p.adjusted_rand_score(original_labels,new_labels),eigen[1]-p.N*p.BASE])
    rec=p.network_score(s,original_labels,np.array(samples))
    i,j=p.TRI;cross=(original_labels[i]!=original_labels[j])
    active=np.maximum(s.W[p.TRI]-p.BASE,0)
    rec['cross_link_budget_share']=float(active[cross].sum()/active.sum())
    unit=np.exp(1j*np.array(samples))
    cor=np.abs((unit[:,:,None]*np.conj(unit[:,None,:])).mean(axis=0))
    rec['within_phase_coherence']=float(cor[i[~cross],j[~cross]].mean())
    clean=p.clone(s);perturbed=p.clone(s)
    rng=np.random.default_rng(100000+seed)
    perturbed.theta=(perturbed.theta+rng.normal(0,.25,p.N)+np.pi)%(2*np.pi)-np.pi
    initial=p.phase_error(perturbed.theta,clean.theta)
    curve=[]
    for t in range(p.PROBE):
        step(clean);step(perturbed)
        if (t+1)%10==0:curve.append(p.phase_error(perturbed.theta,clean.theta)/initial)
    rec.update(arm=arm,seed=seed,probe_final_ratio=float(np.mean(curve[-5:])),
               probe_average_ratio=float(np.mean(curve)),budget_error=float(rec['budget']-orig_budget))
    return rec,np.array(history),s.W.copy(),np.array(curve)

def ci(vals,seed):
    vals=np.array(vals);rng=np.random.default_rng(seed)
    boot=vals[rng.integers(0,len(vals),(2000,len(vals)))].mean(axis=1)
    return float(vals.mean()),float(np.percentile(boot,2.5)),float(np.percentile(boot,97.5))

def main():
    t0=time.time();rows=[];pictures={};histories={};recoveries={}
    for sidx,seed in enumerate(SEEDS):
        for arm in ARMS:
            result,history,W,curve=run(seed,arm,trace=(sidx==0))
            rows.append(result)
            if sidx==0:pictures[arm]=W;histories[arm]=history;recoveries[arm]=curve
        if (sidx+1)%9==0:print('seeds',sidx+1,'of',len(SEEDS),'elapsed',round(time.time()-t0,1),flush=True)
    write_csv('circumpunct_experiment_18_trials.csv',rows)
    props=['modularity','ARI_formation','active_lambda2','probe_final_ratio','within_phase_coherence','cross_link_budget_share','budget_error']
    summary=[]
    for arm in ARMS:
        data=[r for r in rows if r['arm']==arm]
        summary.append(dict(arm=arm,n=len(data),**{'median_'+k:float(np.median([r[k] for r in data])) for k in props}))
    write_csv('circumpunct_experiment_18_summary.csv',summary)
    lookup={(r['seed'],r['arm']):r for r in rows};paired=[]
    for comparator in ['fast','dual','frozen','shuffled_topology']:
        all3=0
        for seed in SEEDS:
            a=lookup[seed,'topology'];b=lookup[seed,comparator]
            all3+=int(a['ARI_formation']>b['ARI_formation'] and a['active_lambda2']>b['active_lambda2'] and a['probe_final_ratio']<b['probe_final_ratio'])
        for m in ['modularity','ARI_formation','active_lambda2','probe_final_ratio','within_phase_coherence']:
            ds=[lookup[seed,'topology'][m]-lookup[seed,comparator][m] for seed in SEEDS]
            mean,lo,hi=ci(ds,len(paired)+432)
            paired.append(dict(comparator=comparator,metric=m,mean_difference=mean,bootstrap_low=lo,bootstrap_high=hi,all_three_better=all3,n=len(SEEDS)))
    write_csv('circumpunct_experiment_18_paired.csv',paired)
    name=dict(frozen='Frozen',fast='Fast',dual='Fast+slow',topology='Topology aware',shuffled_topology='Shuffled labels')
    fig,axs=plt.subplots(1,4,figsize=(14,4.2),constrained_layout=True)
    for ax,(metric,title) in zip(axs,[('ARI_formation','Original group retention ↑'),('active_lambda2','Active connectivity ↑'),('probe_final_ratio','Phase recovery error ↓'),('modularity','Modularity ↑')]):
        ax.boxplot([[r[metric] for r in rows if r['arm']==a] for a in ARMS],showfliers=False)
        ax.set_xticks(range(1,len(ARMS)+1));ax.set_xticklabels([name[a] for a in ARMS],rotation=55,ha='right',fontsize=8)
        ax.set_title(title,fontsize=10);ax.grid(alpha=.2,axis='y')
    fig.suptitle('Experiment 18: equal-budget topology-aware adaptation on held-out networks')
    fig.savefig(OUT/'circumpunct_experiment_18_comparison.png',dpi=155);plt.close(fig)
    fig,axs=plt.subplots(1,5,figsize=(13,3.4),constrained_layout=True)
    for ax,arm in zip(axs,ARMS):
        im=ax.imshow(pictures[arm],origin='lower',vmin=p.BASE,vmax=max(x.max() for x in pictures.values()))
        ax.set_title(name[arm]);ax.set_xticks([]);ax.set_yticks([])
    fig.colorbar(im,ax=list(axs),fraction=.03,pad=.02)
    fig.savefig(OUT/'circumpunct_experiment_18_networks.png',dpi=155);plt.close(fig)
    fig,axs=plt.subplots(1,2,figsize=(10,4),constrained_layout=True)
    for arm,h in histories.items():
        axs[0].plot(h[:,0],h[:,1],label=name[arm]);axs[1].plot(h[:,0],h[:,2],label=name[arm])
    axs[0].set_title('Original group retention');axs[1].set_title('Active connectivity')
    for ax in axs:ax.set_xlabel('Time after shock');ax.grid(alpha=.2)
    axs[1].legend(fontsize=8)
    fig.savefig(OUT/'circumpunct_experiment_18_timecourse.png',dpi=155);plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,4),constrained_layout=True)
    for arm,v in recoveries.items():ax.plot(np.arange(1,len(v)+1)*10*p.DT,v,label=name[arm])
    ax.set_title('Recovery from second independent phase perturbation');ax.set_xlabel('Time');ax.set_ylabel('Normalized phase difference');ax.legend(fontsize=8);ax.grid(alpha=.2)
    fig.savefig(OUT/'circumpunct_experiment_18_recovery.png',dpi=155);plt.close(fig)
    report=['# Experiment 18: Topology-aware adaptation','','**Status:** completed numerical simulations (not measured physics).',
     '', '## Design','36 independent held-out seeds, 300–335. Same 24-node oscillator formation, paired eight-oscillator intrinsic-frequency swaps, and independent phase-shock recovery probe as Experiment 17.',
     'Five controllers: frozen, uniform fast adaptation, fast+slow structural memory, topology-aware regulation, and topology regulation using shuffled original community labels.',
     'Louvain community labels are inferred before perturbation; they are *information supplied to the topology controller* and are not pre-existing ground truth. Other controllers do not receive those labels.',
     'Topology rule: reserve 15% of active budget for between-community links, 85% for within-community links. Blend original link pattern 90% across and 35% within, with current phase-agreement weights filling the remainder. Fixed hyperparameters, not tuned on held-out seeds.',
     'Same total active coupling-strength budget per network, all arms. Active algebraic connectivity removes artificial uniform baseline and is not confused with normalized graph connectivity.',
     '', '## Held-out results (median)', '|Controller|Modularity|Original ARI|Active lambda2|Phase recovery error|Within-group phase coherence|', '|---|---:|---:|---:|---:|---:|']
    for z in summary:report.append(f"|{name[z['arm']]}|{z['median_modularity']:.3f}|{z['median_ARI_formation']:.3f}|{z['median_active_lambda2']:.3f}|{z['median_probe_final_ratio']:.3f}|{z['median_within_phase_coherence']:.3f}|")
    report+=['','## Paired comparisons: topology-aware minus reference','|Reference|Metric|Mean difference|Bootstrap 95% interval|Number of all-three wins|','|---|---|---:|---|---:|']
    for x in paired:
        if x['metric'] in ['ARI_formation','active_lambda2','probe_final_ratio']:
            report.append(f"|{x['comparator']}|{x['metric']}|{x['mean_difference']:.3f}|[{x['bootstrap_low']:.3f}, {x['bootstrap_high']:.3f}]|{x['all_three_better']}/{x['n']}|")
    report+=['','## Interpretation and limitations','This is a synthetic Kuramoto network with hand-coded learning rules. It does not verify a distinct law of physics. A structural controller was allowed to access a pre-shock community partition and globally allocate its coupling budget, which requires measurement and coordination not priced into the model. No method can infer physical personal autonomy from these network metrics. Group retention can be an undesirable goal if conditions change. The second phase shock tests trajectory recovery but not biological self-maintenance.',
             'Increased network connectivity need not imply preserved original groups; increased modularity need not imply better recovery. All three metrics should be reported independently.',
             '', '## Reproduce','Run `OPENBLAS_NUM_THREADS=1 python circumpunct_experiment_18.py` alongside the bundled `circumpunct_experiment_17.py` (Python dependencies numpy, scipy, matplotlib, networkx, scikit-learn).']
    (OUT/'circumpunct_experiment_18_REPORT.md').write_text('\n'.join(report))
    filelist=[OUT/'circumpunct_experiment_18.py',OUT/'circumpunct_experiment_17.py',OUT/'circumpunct_experiment_18_REPORT.md']+list(OUT.glob('circumpunct_experiment_18_*.csv'))+list(OUT.glob('circumpunct_experiment_18_*.png'))
    with zipfile.ZipFile(OUT/'circumpunct_experiment_18_complete.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for f in filelist:archive.write(f,f.name)
    print('RESULTS',json.dumps(summary,indent=2),flush=True)
    print('PARETO',[(z['comparator'],z['all_three_better']) for z in paired if z['metric']=='ARI_formation'])
    print('max_budget_error',max(abs(r['budget_error']) for r in rows),'seconds',round(time.time()-t0,1))

if __name__=='__main__':main()
