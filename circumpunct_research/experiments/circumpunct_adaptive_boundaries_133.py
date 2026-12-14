"""Experiment 133. Synthetic dynamic causal networks. Run with numpy and matplotlib."""
import json,csv
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
N=20; SEEDS=40; T=66; STRONG=.10; EDGE=.018; NOISE=.003; REPS=3; ALARM=.021
EVENTS=['grow','merge','split','dissolve','form','reroute']; OUT=Path(__file__).resolve().parent

def partition(B):
    adj=np.maximum(abs(B),abs(B.T))>STRONG; unseen=set(range(N)); groups=[]
    while unseen:
        root=min(unseen); unseen.remove(root); stack=[root]; g={root}
        while stack:
            for j in np.flatnonzero(adj[stack.pop()]):
                j=int(j)
                if j in unseen: unseen.remove(j); g.add(j); stack.append(j)
        groups.append(tuple(sorted(g)))
    return tuple(sorted(groups))
def labels(groups):
    a=np.empty(N,int)
    for k,g in enumerate(groups): a[list(g)]=k
    return a
def interfaces(B,fixed):
    l=labels(partition(B)); cross=(abs(B)>EDGE)&(l[:,None]!=l[None,:]); return set(fixed)|set(np.flatnonzero(cross.any(0)|cross.any(1)))
def edges(B): return abs(B)>EDGE
def f1(a,b):
    a=set(a); b=set(b); return 2*len(a&b)/(len(a)+len(b)) if a or b else 1.
def pair_f1(a,b):
    la=labels(a); lb=labels(b); i,j=np.triu_indices(N,1); return f1(np.flatnonzero(la[i]==la[j]),np.flatnonzero(lb[i]==lb[j]))
def environment(seed):
    rng=np.random.default_rng(seed); p=rng.permutation(N); a,b,c,d=[list(p[i:i+4]) for i in range(0,16,4)]; free=list(p[16:]); fixed=[g[0] for g in (a,b,c,d)]; B=np.zeros((N,N))
    def link(i,j,strong=True):
        lo,hi=(.115,.145) if strong else (.034,.052); B[i,j]=rng.uniform(lo,hi); B[j,i]=rng.uniform(lo,hi)
    def unlink(i,j): B[i,j]=B[j,i]=0
    for g in (a,b,c,d):
        for i,j in zip(g,g[1:]+g[:1]): link(i,j)
    link(a[1],b[1],False); link(b[2],c[1],False); link(c[2],d[1],False); snapshots=[B.copy()]
    link(a[2],free[0]); snapshots.append(B.copy())
    link(b[3],c[3]); link(b[2],c[2]); snapshots.append(B.copy())
    unlink(b[3],c[3]); unlink(b[2],c[2]); snapshots.append(B.copy())
    for i in d:
        for j in d: B[i,j]=0
    snapshots.append(B.copy())
    link(free[1],free[2]); link(free[2],free[3]); link(free[3],free[1]); snapshots.append(B.copy())
    unlink(a[1],b[1]); link(a[3],b[3],False); snapshots.append(B.copy())
    starts=[0]+[8+9*k+int(rng.integers(-1,2)) for k in range(6)]
    assert all(np.linalg.norm(M,np.inf)<1 for M in snapshots)
    return snapshots,starts,fixed
class Sensor:
    def __init__(self,rng): self.rng=rng; self.audit=0; self.routine=0
    def direct(self,B,j):
        self.audit+=1; return B[:,j]+self.rng.normal(0,NOISE/np.sqrt(REPS),N)
    def response(self,B,ports):
        self.routine+=len(ports); R=np.linalg.inv(np.eye(N)-B)[np.ix_(ports,ports)]; return R+self.rng.normal(0,NOISE/np.sqrt(REPS),R.shape)
def update(est,B,j,sensor):
    col=sensor.direct(B,j); col[abs(col)<EDGE]=0; col[j]=0; est[:,j]=col
def initial(B,sensor):
    est=np.zeros_like(B)
    for j in range(N): update(est,B,j,sensor)
    return est
def audit_group(est,B,j,sensor,done):
    mapping={v:set(g) for g in partition(est) for v in g}; q=list(mapping[j]); done=set(done)
    while q:
        i=q.pop(0)
        if i in done: continue
        before=edges(est[:,i]); update(est,B,i,sensor); done.add(i)
        for v in np.flatnonzero(before!=edges(est[:,i])): q.extend(sorted(mapping[int(v)]-done))
    return done
def compression(B,fixed):
    keep=sorted(interfaces(B,fixed)|{i for g in partition(B) if len(g)==1 for i in g}); hidden=sorted(set(range(N))-set(keep))
    if not hidden: return 0.,0.
    eff=B[np.ix_(keep,keep)]+B[np.ix_(keep,hidden)]@np.linalg.solve(np.eye(len(hidden))-B[np.ix_(hidden,hidden)],B[np.ix_(hidden,keep)])
    r=np.linalg.inv(np.eye(N)-B)[np.ix_(keep,keep)]; r2=np.linalg.inv(np.eye(len(keep))-eff); return 1-len(keep)/N,float(np.max(abs(r-r2)))
def score(est,B,fixed):
    return dict(exact=int(partition(est)==partition(B)),pair=pair_f1(partition(est),partition(B)),interface=f1(interfaces(est,fixed),interfaces(B,fixed)),edge=f1(np.flatnonzero(edges(est)),np.flatnonzero(edges(B))),topology=int(np.array_equal(edges(est),edges(B))))
def run(seed):
    snapshots,starts,fixed=environment(seed); methods=('adaptive','random','frozen','full','no_explore','random_total'); sensors={k:Sensor(np.random.default_rng(100000+seed*10+i)) for i,k in enumerate(methods)}
    estimates={k:initial(snapshots[0],s) for k,s in sensors.items()}; rng=np.random.default_rng(200000+seed); order=list(rng.permutation(N)); cursor=0; rows=[]
    for t in range(T):
        stage=max(i for i,x in enumerate(starts) if x<=t); B=snapshots[stage]; age=t-starts[stage]; costs={}; alarms={}
        for k in ('adaptive','no_explore'):
            ad=estimates[k]; s=sensors[k]; start=s.audit; start_routine=s.routine; ports=sorted(interfaces(ad,fixed)); measured=s.response(B,ports); pred=np.linalg.inv(np.eye(N)-ad)[np.ix_(ports,ports)]; alarm=bool(np.abs(measured-pred).max()>ALARM); done=set(); alarms[k]=alarm
            if alarm:
                for _ in range(3):
                    pred=np.linalg.inv(np.eye(N)-ad)[np.ix_(ports,ports)]; res=np.abs(measured-pred)
                    if res.max()<=ALARM: break
                    ranking=np.argsort(-np.maximum(res.max(0),res.max(1))); candidate=next((ports[i] for i in ranking if ports[i] not in done),None)
                    if candidate is None: break
                    done=audit_group(ad,B,candidate,s,done)
            if k=='adaptive':
                j=int(order[cursor%N]); cursor+=1
                if j not in done:
                    old=ad[:,j].copy(); oldgroup=next(g for g in partition(ad) if j in g); update(ad,B,j,s); done.add(j); changed=np.flatnonzero(edges(old)!=edges(ad[:,j]))
                    if len(changed):
                        for v in [*oldgroup,*map(int,changed)]: done=audit_group(ad,B,v,s,done)
            costs[k]=s.audit-start
            if k=='adaptive': total_cost=costs[k]+s.routine-start_routine
        cost=costs['adaptive']
        for j in rng.choice(N,size=cost,replace=False): update(estimates['random'],B,int(j),sensors['random'])
        for batch in range(0,total_cost,N):
            for j in rng.choice(N,size=min(N,total_cost-batch),replace=False): update(estimates['random_total'],B,int(j),sensors['random_total'])
        if t>0:
            for j in range(N): update(estimates['full'],B,j,sensors['full'])
        cr,err=compression(estimates['adaptive'],fixed)
        for k,est in estimates.items():
            delta=edges(B)!=edges(snapshots[stage-1]) if stage else np.zeros_like(B,dtype=bool)
            local=int(np.all(edges(est)[delta]==edges(B)[delta]))
            r=dict(local=local,seed=seed,t=t,stage=stage,event=EVENTS[stage-1] if stage else 'initial',age=age,method=k,alarm=int(alarms.get(k,0)),step_audits=costs.get(k,cost if k=='random' else total_cost if k=='random_total' else N if k=='full' and t>0 else 0),**score(est,B,fixed)); rows.append(r)
            if k=='adaptive': r.update(compression=cr,schur_error=err)
    return rows,{k:dict(direct=s.audit,routine=s.routine) for k,s in sensors.items()}
def main():
    rows=[]; costs=[]; methods=('adaptive','random','frozen','full','no_explore','random_total')
    for seed in range(SEEDS):
        rr,cc=run(seed); rows.extend(rr); costs.append(cc)
    fields=sorted(set().union(*(r.keys() for r in rows)))
    with open(OUT/'exp133_trials.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
    summary={'settings':dict(seeds=SEEDS,n=N,epochs=T,events=EVENTS,noise=NOISE,repeats=REPS,strong_threshold=STRONG,edge_threshold=EDGE,alarm_threshold=ALARM),'methods':{},'events':{}}
    for k in methods:
        rr=[r for r in rows if r['method']==k and r['stage']>0]; settled=[r for r in rr if r['age']>=5]
        summary['methods'][k]={**{x:float(np.mean([r[x] for r in rr])) for x in ('exact','pair','interface','edge','topology')},'settled_exact':float(np.mean([r['exact'] for r in settled])),'settled_topology':float(np.mean([r['topology'] for r in settled])),'direct_probes':sum(c[k]['direct'] for c in costs),'routine_probes':sum(c[k]['routine'] for c in costs)}
    for i,event in enumerate(EVENTS,1):
        summary['events'][event]={}
        for k in methods:
            groups=[[r for r in rows if r['seed']==seed and r['method']==k and r['stage']==i] for seed in range(SEEDS)]; rec=[next((r['age'] for r in g if r['topology']),None) for g in groups]
            summary['events'][event][k]={'recovered':sum(x is not None for x in rec),'median_latency':float(np.median([x for x in rec if x is not None])) if any(x is not None for x in rec) else None,'end_exact':float(np.mean([g[-1]['exact'] for g in groups])),'end_topology':float(np.mean([g[-1]['topology'] for g in groups])),'local_recovered':sum(any(r['local'] for r in g) for g in groups),'local_end':float(np.mean([g[-1]['local'] for g in groups]))}
    ad=[r for r in rows if r['method']=='adaptive']; summary['adaptive_diagnostics']={'mean_compression':float(np.mean([r['compression'] for r in ad])),'max_schur_error':max(r['schur_error'] for r in ad),'initial_alarm_rate':float(np.mean([r['alarm'] for r in ad if r['stage']==0]))}
    (OUT/'circumpunct_adaptive_boundaries_133_results.json').write_text(json.dumps(summary,indent=2)); print(json.dumps(summary,indent=2))
    fig,axs=plt.subplots(2,1,figsize=(10,8),layout='constrained')
    for k in methods:
        yy=[np.mean([r['topology'] for r in rows if r['method']==k and r['t']==t]) for t in range(T)]; axs[0].plot(range(T),yy,label=k)
    axs[0].set(ylabel='Exact directed topology recovery',xlabel='Epoch',ylim=(-.04,1.04)); axs[0].legend(ncol=3); axs[0].grid(alpha=.2)
    x=np.arange(len(EVENTS)); width=.19
    for j,k in enumerate(('adaptive','random','random_total','no_explore')): axs[1].bar(x+(j-1.5)*width,[summary['events'][e][k]['recovered']/SEEDS for e in EVENTS],width,label=k)
    axs[1].set(xticks=x,xticklabels=EVENTS,ylabel='Fraction recovered before next change',ylim=(0,1.08)); axs[1].legend(); axs[1].grid(axis='y',alpha=.2); fig.suptitle('Experiment 133 | Adaptive causal boundaries'); fig.savefig(OUT/'exp133_results.png',dpi=160)
if __name__=='__main__': main()
