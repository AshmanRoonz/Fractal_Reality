#!/usr/bin/env python3
"""Experiment 19: Can two-hop *local* feedback protect bridging relations without community labels?
Synthetic Kuramoto oscillator networks. Experimental numerics, not a new physical law.
Requires: numpy, scipy, matplotlib, networkx, scikit-learn, and circumpunct_experiment_17.py.
Reproduce with OPENBLAS_NUM_THREADS=1 python circumpunct_experiment_19.py

All learning arms use 1-hop phase data plus, in 'local', a fixed two-hop
neighborhood-overlap proxy computed at formation. No community labels are supplied
to the local controller. A label-informed comparator arm receives Louvain community labels
as an information-rich but non-optimal control. The globally fixed total coupling strength
is enforced by a *distributed-compatible* node-proposal rule: each node
normalizes its allocations to its own pre-shock budget and reciprocal endpoint
proposals are averaged, so the resulting symmetric total budget is fixed.
"""
from pathlib import Path
from dataclasses import dataclass
from functools import lru_cache
import csv, json, zipfile, time
import numpy as np
import networkx as nx
from sklearn.metrics import adjusted_rand_score
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import circumpunct_experiment_17 as p

OUT=Path(__file__).resolve().parent
N=p.N; DT=p.DT; BASE=p.BASE; K=p.K; TAU_H=p.TAU_H; TRI=p.TRI
FOLLOW=440; PROBE=210; RATE=1.1; TAU_S=35.
TEST_SEEDS=list(range(400,432))  # separate from earlier experiments' 200 and 300 ranges
ARMS=['frozen','fast','dual','local','scrambled','oracle','strength_only','shuffled_overlap']
SCENARIOS=['frequency_swap','frequency_drift']
SHARE=0.25; FAST_MIX=0.40; SLOW_MIX=0.35
EPS=1e-9

@dataclass
class S:
    theta:np.ndarray
    omega:np.ndarray
    W:np.ndarray
    H:np.ndarray
    mem:np.ndarray
    row_budgets:np.ndarray
    W0:np.ndarray
    f_bridge:np.ndarray
    f_scrambled:np.ndarray
    f_oracle:np.ndarray
    f_strength:np.ndarray
    f_shuffled_overlap:np.ndarray

def rowalloc(raw,B):
    raw=np.maximum(raw,0).copy();np.fill_diagonal(raw,0)
    sm=raw.sum(axis=1,keepdims=True)
    return B[:,None]*(raw/np.maximum(sm,EPS))

def effective_weights(directed):
    w=BASE+(directed+directed.T)*.5
    np.fill_diagonal(w,0)
    return w

def local_overlap(a):
    # For edge i--j, exclude i and j from neighbor vectors; only 2-hop data is used.
    overlap=np.zeros_like(a)
    for i in range(N):
        for j in range(i+1,N):
            excluded=np.ones(N,bool);excluded[[i,j]]=False
            u=a[i,excluded];v=a[j,excluded]
            similarity=float(u@v/(np.linalg.norm(u)*np.linalg.norm(v)+EPS))
            overlap[i,j]=overlap[j,i]=similarity
    return overlap

@lru_cache(maxsize=64)
def initial(seed):
    start=p.clone(p.formed(seed))
    W0=start.W.copy()
    a=np.maximum(W0-BASE,0);np.fill_diagonal(a,0)
    B=a.sum(axis=1)
    # Topological nonredundancy: support an existing strong link more when
    # its endpoint neighborhoods overlap less. This has no community labels.
    sim=local_overlap(a)
    nonred=np.maximum(0,1-sim)
    bridge_raw=a*(.05+nonred**2)
    # Scrambled structural memory destroys correspondence between local shape
    # and edge identities, while retaining old link strengths in the other arm.
    rng=np.random.default_rng(70000+seed)
    randomized=rng.permutation(bridge_raw[TRI])
    br_random=np.zeros_like(a);br_random[TRI]=randomized;br_random[(TRI[1],TRI[0])]=randomized
    # Diagnostic added after first 384 simulations: preserve original edge strengths,
    # but destroy ONLY their assignment of two-hop nonredundancy features.
    nonred_random=rng.permutation(nonred[TRI]**2)
    shuffled_overlap_raw=np.zeros_like(a)
    shuffled_overlap_raw[TRI]=a[TRI]*(.05+nonred_random)
    shuffled_overlap_raw[(TRI[1],TRI[0])]=shuffled_overlap_raw[TRI]
    orig_labels,_=memberships_active(W0)
    cross=(orig_labels[:,None]!=orig_labels[None,:]).astype(float)
    oraw=a*(.05+10*cross)
    return (start,B,W0,rowalloc(bridge_raw,B),rowalloc(br_random,B),rowalloc(oraw,B),
            rowalloc(a,B),rowalloc(shuffled_overlap_raw,B),orig_labels,sim)

def memberships_active(W):
    # Evaluation-only Louvain, not exposed to the local controller.
    active=np.maximum(W-BASE,0);np.fill_diagonal(active,0)
    G=nx.from_numpy_array(active)
    groups=nx.community.louvain_communities(G,weight='weight',seed=0)
    labs=np.zeros(N,int)
    for j,g in enumerate(groups):labs[list(g)]=j
    return labs,groups

def create(seed,scenario):
    start,B,W0,bl,br,bo,bs,bos,labels,sim=initial(seed)
    s=S(start.theta.copy(),start.omega.copy(),W0.copy(),start.H.copy(),
        np.maximum(W0-BASE,0),B.copy(),W0.copy(),bl.copy(),br.copy(),bo.copy(),bs.copy(),bos.copy())
    if scenario=='frequency_swap':p.frequency_shock(s)
    elif scenario=='frequency_drift':
        rng=np.random.default_rng(55500+seed)
        idx=rng.choice(N,8,replace=False)
        s.omega[idx]+=rng.choice([-1,1],8)*.65
    else:raise ValueError(scenario)
    return s,labels

def clone(s):
    return S(*(np.copy(getattr(s,k)) for k in ('theta','omega','W','H','mem','row_budgets','W0','f_bridge','f_scrambled','f_oracle','f_strength','f_shuffled_overlap')))

def step(s,arm):
    d=s.theta[None,:]-s.theta[:,None]
    cos=np.cos(d)
    s.theta=(s.theta+DT*(s.omega+(K/N)*(s.W*np.sin(d)).sum(axis=1))+np.pi)%(2*np.pi)-np.pi
    s.H+=DT*(cos-s.H)/TAU_H
    s.H=(s.H+s.H.T)*.5;np.fill_diagonal(s.H,0)
    if arm=='frozen':return
    fast=rowalloc(np.maximum(s.H,0)**2+.001,s.row_budgets)
    s.mem+=DT*(fast-s.mem)/TAU_S
    if arm=='fast':T=fast
    elif arm=='dual':T=FAST_MIX*fast+(1-FAST_MIX)*s.mem
    elif arm=='local':T=FAST_MIX*fast+SLOW_MIX*s.mem+SHARE*s.f_bridge
    elif arm=='scrambled':T=FAST_MIX*fast+SLOW_MIX*s.mem+SHARE*s.f_scrambled
    elif arm=='oracle':T=FAST_MIX*fast+SLOW_MIX*s.mem+SHARE*s.f_oracle
    elif arm=='strength_only':T=FAST_MIX*fast+SLOW_MIX*s.mem+SHARE*s.f_strength
    elif arm=='shuffled_overlap':T=FAST_MIX*fast+SLOW_MIX*s.mem+SHARE*s.f_shuffled_overlap
    else:raise ValueError(arm)
    target=effective_weights(T)
    s.W+=DT*RATE*(target-s.W)
    np.fill_diagonal(s.W,0)

def score(s,orig,samples,seed,scenario,arm):
    W=s.W;A=np.maximum(W-BASE,0);np.fill_diagonal(A,0)
    labs,groups=memberships_active(W)
    Q=float(nx.community.modularity(nx.from_numpy_array(A),groups,weight='weight'))
    lap=np.diag(A.sum(axis=1))-A
    lam=float(max(0,np.linalg.eigvalsh(lap)[1]))
    uc=np.exp(1j*np.asarray(samples))
    cor=np.abs((uc[:,:,None]*np.conj(uc[:,None,:])).mean(axis=0))
    mask=(orig[:,None]==orig[None,:]) & ~np.eye(N,dtype=bool)
    within=float(cor[mask].mean())
    cross=float(cor[(~mask)&~np.eye(N,dtype=bool)].mean())
    cross_weights=float(A[(orig[:,None]!=orig[None,:])].sum()/max(A.sum(),EPS))
    return dict(seed=seed,scenario=scenario,arm=arm,modularity=Q,group_retention=float(adjusted_rand_score(orig,labs)),
                groups=len(groups),active_lambda2=lam,within_phase_coherence=within,
                cross_phase_coherence=cross,cross_budget_share=cross_weights,
                active_budget=float(A[TRI].sum()),budget_delta=float(A[TRI].sum()-np.maximum(s.W0[TRI]-BASE,0).sum()))

def run(seed,scenario,arm,trace=False):
    s,old_labels=create(seed,scenario)
    # Validate target weights' total coupling sum is fixed by local proposal normalization.
    samples=[];hist=[]
    for t in range(FOLLOW):
        step(s,arm)
        if t>=FOLLOW-120 and t%5==0:samples.append(s.theta.copy())
        if trace and t%12==0:
            a=np.maximum(s.W-BASE,0);np.fill_diagonal(a,0)
            lab,com=memberships_active(s.W)
            hist.append((t*DT,float(adjusted_rand_score(old_labels,lab)),float(np.linalg.eigvalsh(np.diag(a.sum(axis=1))-a)[1])))
    rec=score(s,old_labels,samples,seed,scenario,arm)
    clean=clone(s);kicked=clone(s)
    rng=np.random.default_rng(120000+seed)
    kicked.theta=(kicked.theta+rng.normal(0,.25,N)+np.pi)%(2*np.pi)-np.pi
    start=p.phase_error(kicked.theta,clean.theta)
    curve=[]
    for t in range(PROBE):
        step(clean,arm);step(kicked,arm)
        if (t+1)%10==0:curve.append(p.phase_error(kicked.theta,clean.theta)/start)
    rec['recovery_final_ratio']=float(np.mean(curve[-5:]))
    rec['recovery_auc_ratio']=float(np.mean(curve))
    return rec,np.array(hist),s.W,np.array(curve)

def csv_write(filename,rows):
    with (OUT/filename).open('w',newline='') as f:
        writer=csv.DictWriter(f,list(rows[0]));writer.writeheader();writer.writerows(rows)

def paired_ci(values,seed):
    vals=np.array(values,dtype=float);rng=np.random.default_rng(seed)
    boots=vals[rng.integers(0,len(vals),(2000,len(vals)))].mean(axis=1)
    return (float(vals.mean()),float(np.percentile(boots,2.5)),float(np.percentile(boots,97.5)))

def main():
    t0=time.time();rows=[];images={};traces={};curves={}
    for seed in TEST_SEEDS:
        for scenario in SCENARIOS:
            for arm in ARMS:
                tr=(seed==TEST_SEEDS[0] and scenario==SCENARIOS[0])
                rec,ts,w,curve=run(seed,scenario,arm,trace=tr)
                rows.append(rec)
                if tr:images[arm]=w;traces[arm]=ts;curves[arm]=curve
        if (seed-TEST_SEEDS[0]+1)%8==0:
            print(f'{seed-TEST_SEEDS[0]+1}/{len(TEST_SEEDS)} seeds; {time.time()-t0:.1f}s',flush=True)
    csv_write('circumpunct_experiment_19_trials.csv',rows)
    summary=[]
    props=['modularity','group_retention','active_lambda2','within_phase_coherence','cross_phase_coherence','cross_budget_share','recovery_final_ratio','recovery_auc_ratio','active_budget','budget_delta']
    for scenario in SCENARIOS:
        for arm in ARMS:
            d=[x for x in rows if x['arm']==arm and x['scenario']==scenario]
            summary.append(dict(scenario=scenario,arm=arm,n=len(d),**{f'median_{k}':float(np.median([z[k] for z in d])) for k in props}))
    csv_write('circumpunct_experiment_19_summary.csv',summary)
    lookup={(r['scenario'],r['seed'],r['arm']):r for r in rows};paired=[]
    for scenario in SCENARIOS:
        for ref in ['frozen','fast','dual','scrambled','oracle','strength_only','shuffled_overlap']:
            wins=0
            for seed in TEST_SEEDS:
                a=lookup[scenario,seed,'local'];b=lookup[scenario,seed,ref]
                wins+=int(a['modularity']>b['modularity'] and a['active_lambda2']>b['active_lambda2'] and a['recovery_final_ratio']<b['recovery_final_ratio'])
            for metric in ['modularity','group_retention','active_lambda2','recovery_final_ratio','within_phase_coherence']:
                diffs=[lookup[scenario,seed,'local'][metric]-lookup[scenario,seed,ref][metric] for seed in TEST_SEEDS]
                mean,lo,hi=paired_ci(diffs,seed=124+len(paired))
                paired.append(dict(scenario=scenario,comparison='local_minus_'+ref,metric=metric,mean_diff=mean,ci_low=lo,ci_high=hi,three_way_wins=wins,n=len(TEST_SEEDS)))
    csv_write('circumpunct_experiment_19_paired.csv',paired)
    names={'frozen':'Frozen','fast':'Fast','dual':'Fast+slow','local':'Local 2-hop','scrambled':'Scrambled local','oracle':'Label-informed','strength_only':'Old strength','shuffled_overlap':'Shuffled overlap'}
    fig,axs=plt.subplots(2,4,figsize=(16.4,8.1),constrained_layout=True)
    for ir,scenario in enumerate(SCENARIOS):
        for ax,metric,label in zip(axs[ir],["modularity","group_retention","active_lambda2","recovery_final_ratio"],
                                   ['Modularity ↑','Old-group retention (ARI) ↑','Active λ₂ ↑','Phase recovery error ↓']):
            data=[[r[metric] for r in rows if r['arm']==arm and r['scenario']==scenario] for arm in ARMS]
            ax.boxplot(data,showfliers=False)
            ax.set_xticks(range(1,len(ARMS)+1));ax.set_xticklabels([names[k] for k in ARMS],rotation=48,ha='right',fontsize=8)
            ax.set_title(f'{scenario.replace("_"," ")}: {label}',fontsize=10);ax.grid(axis='y',alpha=.23)
    fig.suptitle('Experiment 19 | Held-out paired comparison: 32 seeds × 2 shocks × 8 controls')
    fig.savefig(OUT/'circumpunct_experiment_19_comparison.png',dpi=160);plt.close(fig)
    fig,axs=plt.subplots(2,4,figsize=(14,7),constrained_layout=True)
    for ax,arm in zip(axs.flat,ARMS):
        im=ax.imshow(images[arm],origin='lower',vmin=BASE,vmax=max(x.max() for x in images.values()))
        ax.set_title(names[arm]);ax.set_xticks([]);ax.set_yticks([])
    fig.colorbar(im,ax=axs.ravel().tolist(),fraction=.03,pad=.03,label='Physical coupling')
    fig.suptitle('Example network after frequency-swap disturbance, matched formation and resources')
    fig.savefig(OUT/'circumpunct_experiment_19_networks.png',dpi=160);plt.close(fig)
    fig,axs=plt.subplots(1,3,figsize=(14,4),constrained_layout=True)
    for arm in ARMS:
        ts=traces[arm]
        axs[0].plot(ts[:,0],ts[:,1],label=names[arm])
        axs[1].plot(ts[:,0],ts[:,2],label=names[arm])
        axs[2].plot(np.arange(1,len(curves[arm])+1)*10*DT,curves[arm],label=names[arm])
    axs[0].set_title('Group retention after shock');axs[1].set_title('Absolute active connectivity');axs[2].set_title('Independent phase-shock recovery')
    for a in axs:a.set_xlabel('Model time');a.grid(alpha=.2)
    axs[2].legend(fontsize=7)
    fig.savefig(OUT/'circumpunct_experiment_19_timecourse.png',dpi=160);plt.close(fig)
    print('RESULT SUMMARY',json.dumps(summary,indent=2),flush=True)
    print('budget_max_error',max(abs(r['budget_delta']) for r in rows), 'time',time.time()-t0)
    lines=['# Circumpunct Experiment 19: Local structural feedback','',
           '**Status:** synthetic numerical experiment, reproducible, not laboratory confirmation of any new physical principle.','',
           '## Question',
           'Can a network learn which edges to protect using only local feedback and two-hop structural overlap, without an externally supplied community map?',
           '', '## Model and implementation',
           '24 Kuramoto-type oscillators, 32 independent held-out formation seeds (400–431), two persistent disturbances (frequency swap and random frequency drift), six primary controllers (384 simulations). Two additional controls were added after inspecting the preliminary results (128 diagnostic simulations), for 512 total simulations. Their results are exploratory follow-up, not an untouched confirmatory test.',
           'Each condition starts from the same formed 24-node state. We explicitly report a follow-up independent phase-shock recovery probe.',
           'Local controller uses a running edgewise cosine phase statistic, its slow moving memory, and two-hop neighbor-overlap signals from the formed graph. It never reads community labels. This is **locally computable** using information at endpoints and their neighbors, but presupposes the availability of those communications and node-local coupling budgets.',
           'A node divides its own initially assigned active weight among incident links; endpoints average their directed allocations. This keeps overall active weight exactly the same across arms without a global normalizing controller. It does NOT enforce equal realized degree at each node.',
           'Bridge score: a_ij[0.05+(1-cosine(neighborhood_i,neighborhood_j))²], using baseline-subtracted link strengths. Memory blend: 0.40 fast, 0.35 slow, 0.25 local bridge. Parameters were fixed prior to evaluation, not optimized against the reported seeds.',
           'An information-rich community-oracle arm uses evaluation-only Louvain labels of the formed graph to protect links between inferred groups. This is a control, not evidence that the local controller knew the groups.',
           'Frozen, fast-only, fast+slow, shuffled local bridge, and label-informed bridge preference are the other five primary arms.',
           'Strength-only protects original edge weights but does NOT use two-hop overlap; shuffled-overlap preserves original weights while randomly permuting just the nonredundancy scores. These were added as stricter diagnostic controls after first examining the six-arm results.',
           'Active algebraic connectivity λ₂ is calculated from the Laplacian of baseline-subtracted physical coupling, avoiding the earlier normalized-connectivity trap.',
           'Modularity, old-group ARI, within-group phase coherence, global connectivity and phase recovery are distinct proxies; none by itself defines wholeness.',
           '', '## Held-out results (medians)',
           '|Shock|Arm|Modularity|Old-group ARI|Active λ₂|Recovery error|Within-group coherence|',
           '|---|---|---:|---:|---:|---:|---:|']
    for z in summary:
        lines.append(f"|{z['scenario']}|{z['arm']}|{z['median_modularity']:.3f}|{z['median_group_retention']:.3f}|{z['median_active_lambda2']:.3f}|{z['median_recovery_final_ratio']:.3f}|{z['median_within_phase_coherence']:.3f}|")
    lines+=['','## Selected paired comparisons (local minus control)','|Shock|Reference|Metric|Mean difference|Bootstrap 95% CI|3-way wins /32|','|---|---|---|---:|---|---:|']
    for x in paired:
        if x['metric'] in ('modularity','active_lambda2','recovery_final_ratio'):
            lines.append(f"|{x['scenario']}|{x['comparison'].replace('local_minus_','')}|{x['metric']}|{x['mean_diff']:.3f}|[{x['ci_low']:.3f}, {x['ci_high']:.3f}]|{x['three_way_wins']}/32|")
    # Explain the diagnostic controls explicitly. These were added after primary results,
    # so they are not presented as pre-registered confirmatory evidence.
    by={(r['scenario'],r['arm']):r for r in summary}
    lines+=['','## Interpretation and post hoc diagnostic controls',
            'The local two-hop controller strengthened active global connectivity, but did not reliably improve modular distinction, group retention, and phase-shock recovery together.',
            'After seeing initial outcomes, we added strength-only and shuffled-overlap controls to isolate whether the two-hop nonredundancy statistic added useful information beyond the original link strengths. These 128 runs are explicitly post hoc diagnostic tests.']
    for shock in SCENARIOS:
        lo=by[shock,'local'];st=by[shock,'strength_only'];sh=by[shock,'shuffled_overlap']
        lines.append(f"For {shock}: local median modularity {lo['median_modularity']:.3f}, strength-only {st['median_modularity']:.3f}, shuffled-overlap {sh['median_modularity']:.3f}; corresponding active lambda2 values {lo['median_active_lambda2']:.3f}, {st['median_active_lambda2']:.3f}, {sh['median_active_lambda2']:.3f}.")
    lines+=['Thus the two-hop rule is not shown to identify indispensable bridges. It shifts weight toward between-group coupling; by these tests, greater absolute connection often costs modular distinction. The future experiment should test functional edge importance via local perturbation and response rather than neighborhood overlap alone.',
            '', '## Caveats',
            'The initial formation step is inherited from Experiment 17 and implements a globally specified Kuramoto interaction law; the network need not be a literal autonomous biological organism. The measured communities are inferred evaluation categories, not ontological facts. The topology proxy uses a fixed snapshot of two-hop neighborhoods, not online relearning of structural role. The shared budget is initially assigned by an external environment although updated edge allocations are local. The label-informed comparator had privileged information and is not an upper bound or optimal oracle policy. No result proves consciousness, fundamental physics, or a universal wholeness theorem.',
            '', '## Reproduce',
            '`OPENBLAS_NUM_THREADS=1 python circumpunct_experiment_19.py`, alongside `circumpunct_experiment_17.py`. Requires `numpy`, `networkx`, `scikit-learn`, `matplotlib`, `scipy`. Fixed seed list and parameters in the script.']
    (OUT/'circumpunct_experiment_19_REPORT.md').write_text('\n'.join(lines))
    readme=['# Experiment 19 package','', 'Study: local two-hop structural protection in adaptive oscillator networks.','',
            'Run `OPENBLAS_NUM_THREADS=1 python circumpunct_experiment_19.py` from the extracted directory.','',
            'Included:', '- `circumpunct_experiment_19.py` source', '- `circumpunct_experiment_17.py` required common dynamics', '- Research report', '- Trial-level and paired-comparison CSV files', '- Three figures','',
            'All outputs are simulations. No new physical law is established.']
    (OUT/'circumpunct_experiment_19_README.md').write_text('\n'.join(readme))
    filelist=[OUT/'circumpunct_experiment_19.py',OUT/'circumpunct_experiment_17.py']+list(OUT.glob('circumpunct_experiment_19_*.csv'))+list(OUT.glob('circumpunct_experiment_19_*.png'))+[OUT/'circumpunct_experiment_19_REPORT.md',OUT/'circumpunct_experiment_19_README.md']
    with zipfile.ZipFile(OUT/'circumpunct_experiment_19_complete.zip','w',zipfile.ZIP_DEFLATED) as z:
        for f in filelist:z.write(f,f.name)

if __name__=='__main__':main()
