import numpy as np, itertools, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).parent
X=np.array(list(itertools.product([0,1],repeat=8)),dtype=bool).T
OPS={'AND':np.logical_and,'OR':np.logical_or,'XOR':np.logical_xor}
# A rule refers to input or previously validated module by name.
def evaluate(rule,env):
    op,a,b=rule
    return ~env[a] if op=='NOT' else OPS[op](env[a],env[b])
def candidates(env):
    keys=list(env); rules=[('NOT',a,None) for a in keys]
    rules += [(op,a,b) for a,b in itertools.combinations(keys,2) for op in OPS]
    return rules,np.array([evaluate(r,env) for r in rules])
def flat_pool():
    env={f'x{i}':x for i,x in enumerate(X)}
    r,y=candidates(env); rows=[*X,*y]
    # All trees with at most two primitive gates, including unary operations.
    for v in y:
        rows.append(~v)
        for x in X:
            rows.extend(op(v,x) for op in OPS.values())
    return np.unique(np.array(rows),axis=0)
FLAT=flat_pool()

def target_rules(p):
    a,b,c,d,e,f,g,h=[f'x{i}' for i in p]
    return {'m1':('XOR',a,b),'m2':('AND',c,d),'m3':('OR',e,f),
            'm4':('XOR','m1','m2'),'m5':('AND','m2','m3'),
            'm6':('XOR','m4','m5'),'m7':('AND','m6',g),'m8':('XOR','m6',h)}
def truth(rules):
    env={f'x{i}':x for i,x in enumerate(X)}
    for name,r in rules.items(): env[name]=evaluate(r,env)
    return env

VALIDATION_THRESHOLD=.875
def select(y,mat,train,val,rng,noise):
    yt=y[train] ^ (rng.random(len(train))<noise)
    yv=y[val] ^ (rng.random(len(val))<noise)
    losses=np.count_nonzero(mat[:,train]!=yt,axis=1)
    idx=int(np.argmin(losses)) # deterministic; no validation search
    score=float(np.mean(mat[idx,val]==yv))
    # Validation must beat constant majority prediction, and reach minimum fidelity.
    majority=np.mean(yt)>=.5
    base=float(np.mean(yv==majority))
    return idx,score,(score>=VALIDATION_THRESHOLD and score>=base+.05)

def run(seed,n):
    rng=np.random.default_rng(seed); records={}
    for mode,noise in [('clean',0.),('noise_5pct',.05),('missing_prerequisites',0.)]:
        a=[]
        for t in range(n):
            tr=target_rules(rng.permutation(8)); target=truth(tr)
            env={f'x{i}':x for i,x in enumerate(X)}; learned={}; rows=[]
            for name in tr:
                if mode=='missing_prerequisites' and name in ('m1','m2','m3'): continue
                ix=rng.permutation(256); train,val,test=ix[:128],ix[128:192],ix[192:]
                rules,mat=candidates(env)
                # identical noisy labels for both contenders
                state=rng.bit_generator.state
                k,sc,ok=select(target[name],mat,train,val,rng,noise)
                rng.bit_generator.state=state
                kf,sf,of=select(target[name],FLAT,train,val,rng,noise)
                pred=mat[k]; pf=FLAT[kf]
                rows.append(dict(name=name,accepted=bool(ok),exact=bool(np.all(pred==target[name])),test=float(np.mean(pred[test]==target[name][test])),flat_accepted=bool(of),flat_exact=bool(np.all(pf==target[name])),flat_test=float(np.mean(pf[test]==target[name][test])),candidates=len(rules)))
                if ok: learned[name]=rules[k]; env[name]=pred
            # Correction changes primitive module m1; all other true rules unchanged.
            correction=None
            if mode=='clean' and len(learned)==8 and all(np.all(env[k]==target[k]) for k in tr):
                newtr=dict(tr); _,u,v=tr['m1']; newtr['m1']=('OR',u,v); newtarget=truth(newtr)
                base={f'x{i}':x for i,x in enumerate(X)}; cr,cm=candidates(base); ix=rng.permutation(256)
                k,sc,ok=select(newtarget['m1'],cm,ix[:128],ix[128:192],rng,0.)
                assert ok
                newlearned=dict(learned); newlearned['m1']=cr[k]
                affected={'m1'}; newenv=dict(env); newenv['m1']=evaluate(cr[k],newenv)
                for name,r in learned.items():
                    if name!='m1' and (r[1] in affected or r[2] in affected):
                        affected.add(name); newenv[name]=evaluate(r,newenv)
                # Independent full truth-table audit, comparing propagation with unchanged cache and fresh recomputation.
                rebuilt=truth(newlearned)
                correction=dict(affected=sorted(affected),stale_errors=sum(np.count_nonzero(env[k]!=newtarget[k]) for k in tr),propagated_errors=sum(np.count_nonzero(newenv[k]!=newtarget[k]) for k in tr),rebuild_disagreements=sum(np.count_nonzero(newenv[k]!=rebuilt[k]) for k in tr),unaffected_changes=sum(np.count_nonzero(newenv[k]!=env[k]) for k in tr if k not in affected),learned={k:list(v) for k,v in learned.items()})
            a.append(dict(rows=rows,correction=correction))
        records[mode]=a
    return records

def summarize(rec):
    out={}
    for mode,trials in rec.items():
        rows=[x for t in trials for x in t['rows']]; n=len(rows)
        by={}
        for name in sorted(set(r['name'] for r in rows)):
            rr=[r for r in rows if r['name']==name]
            by[name]={k:float(np.mean([r[k] for r in rr])) for k in ('accepted','exact','test','flat_accepted','flat_exact','flat_test','candidates')}
            by[name]['verified_exact']=float(np.mean([r['accepted'] and r['exact'] for r in rr])); by[name]['flat_verified_exact']=float(np.mean([r['flat_accepted'] and r['flat_exact'] for r in rr]))
        corr=[t['correction'] for t in trials if t['correction'] is not None]
        out[mode]=dict(trials=len(trials),tasks=n,verified_exact=float(np.mean([r['accepted'] and r['exact'] for r in rows])),flat_verified_exact=float(np.mean([r['flat_accepted'] and r['flat_exact'] for r in rows])),accepted=float(np.mean([r['accepted'] for r in rows])),false_accepts=sum(r['accepted'] and not r['exact'] for r in rows),full_success=sum(all(r['accepted'] and r['exact'] for r in t['rows']) for t in trials),mean_candidates=float(np.mean([r['candidates'] for r in rows])),by_task=by,corrections=dict(count=len(corr),mean_affected=float(np.mean([len(c['affected']) for c in corr])) if corr else None,stale_errors=sum(c['stale_errors'] for c in corr),propagated_errors=sum(c['propagated_errors'] for c in corr),rebuild_disagreements=sum(c['rebuild_disagreements'] for c in corr),unaffected_changes=sum(c['unaffected_changes'] for c in corr)))
    return out
if __name__=='__main__':
    rec=run(5801,128); rep=run(5802,64); s=summarize(rec); sr=summarize(rep)
    VALIDATION_THRESHOLD=.95
    strict=summarize(run(5801,128))
    out=dict(flat_unique_candidates=len(FLAT),primary=s,replication=sr,strict_validation_95pct=strict,raw_primary=rec,raw_replication=rep)
    (P/'circumpunct_recursive_58_results.json').write_text(json.dumps(out,indent=2,default=lambda x:x.item()))
    print(json.dumps(dict(flat_candidates=len(FLAT),primary=s,replication=sr),indent=2,default=lambda x:x.item()))
    fig,axs=plt.subplots(1,2,figsize=(12,4.7),layout='constrained')
    names=list(s['clean']['by_task']); pos=np.arange(len(names)); w=.36
    for ax,mode in zip(axs,['clean','noise_5pct']):
        d=s[mode]['by_task']; ax.bar(pos-w/2,[100*d[k]['flat_verified_exact'] for k in names],w,label='Flat: up to 2 gates'); ax.bar(pos+w/2,[100*d[k]['verified_exact'] for k in names],w,label='Reusable modules'); ax.set(xticks=pos,xticklabels=names,ylim=(0,105),ylabel='Accepted and exact (%)',title=mode.replace('_',' ')); ax.legend(loc='lower left'); ax.grid(axis='y',alpha=.2)
    fig.suptitle('Experiment 58 | Recursive Boolean module learning')
    fig.savefig(P/'circumpunct_recursive_58.png',dpi=170)
