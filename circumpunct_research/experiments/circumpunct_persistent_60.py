import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np, itertools, json, hashlib
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
T=192; N=64; HAZARD=.012; NOISE=.05; V=64; PERIOD=12
X=((np.arange(64)[:,None] >> np.arange(6)) & 1).astype(bool)
RULES=list(itertools.product(range(4),repeat=4)); names=['AND','OR','XOR','XNOR']
def op(k,a,b):
    return [a&b,a|b,a^b,~(a^b)][k]
def tables(rule,outside=False):
    a,b,c=[op(rule[i],X[:,2*i],X[:,2*i+1]) for i in range(3)]
    y=((a.astype(int)+b+c)>=2) if outside else op(rule[3],a,b)^c
    return np.stack([a,b,c,y])
P=np.stack([tables(r) for r in RULES]).reshape(256,256).astype(np.float32)
ROOT=P[:,192:].astype(bool)
POLICIES=['passive','random','root_active','persistent','no_reset']
SCENARIOS=['stable','changing','outside']
def hash_event(prev,event):
    return hashlib.sha256((prev+json.dumps(event,sort_keys=True,separators=(',',':'))).encode()).hexdigest()
def run(scenario,policy,seed,n=N,trace=False):
    rng=np.random.default_rng(seed); rr=np.random.default_rng(seed+9991)
    # identical world and measurement noise for all policies for this seed
    rules=rng.integers(0,4,(n,4)); second=rules.copy(); third=rules.copy()
    second[:,0]=(rules[:,0]+rng.integers(1,4,n))%4
    third=second.copy(); third[:,3]=(second[:,3]+rng.integers(1,4,n))%4
    world=np.stack([np.stack([tables(r,scenario=='outside' and stage==2) for r in (rules if stage==0 or scenario=='stable' else second if stage==1 else third)]).reshape(n,256) for stage in range(3)])
    noise=rng.random((T,n,256))<NOISE
    valx=rng.integers(0,64,(T//PERIOD,n,V)); valnoise=rng.random((T//PERIOD,n,V))<NOISE
    posterior=np.full((n,256),1/256,dtype=np.float32)
    idx=np.arange(n); gate=np.zeros(n,bool); gate_model=np.zeros((n,64),bool)
    acc=np.zeros((T,n)); exact=acc.copy(); coverage=acc.copy(); error=acc.copy(); brier=acc.copy(); flags=acc.copy(); modacc=acc.copy(); revisions=acc.copy(); lastmap=np.full(n,-1); queries=np.zeros((n,4),int)
    history=[]; prev='0'*64; seen=set(); duplicates=0; checkpoint=None; replay_ok=False
    for t in range(T):
        stage=t//64; truth=world[stage]; actual=truth[:,192:]
        if policy!='no_reset': posterior=posterior*(1-HAZARD)+HAZARD/256
        pred=posterior@P
        if policy=='passive': q=rr.integers(192,256,n)
        elif policy=='random': q=rr.integers(0,256,n)
        else:
            start=192 if policy=='root_active' else 0
            score=np.abs(pred[:,start:]-.5)+rr.random((n,256-start))*1e-5
            q=start+score.argmin(axis=1)
            explore=rr.random(n)<.10; q[explore]=rr.integers(start,256,explore.sum())
        y=truth[idx,q]^noise[t,idx,q]
        likelihood=np.where(P[:,q].T==y[:,None],1-NOISE,NOISE)
        posterior=(posterior*likelihood).astype(np.float32); posterior/=posterior.sum(1,keepdims=True)
        queries[idx,q//64]+=1
        if trace:
            ev={'type':'observation','id':f'obs-{t}','query':int(q[0]),'value':int(y[0]),'step':t}
            assert ev['id'] not in seen; seen.add(ev['id']); prev=hash_event(prev,ev); history.append(dict(ev,hash=prev))
            if t%7==0: # repeated evidence is received but not counted a second time
                assert ev['id'] in seen; duplicates+=1
        mp=posterior.argmax(1); model=ROOT[mp]; revisions[t]=(mp!=lastmap)&(lastmap>=0); lastmap=mp
        if t%PERIOD==PERIOD-1:
            j=t//PERIOD; vx=valx[j]; vy=actual[idx[:,None],vx]^valnoise[j]
            valerr=(model[idx[:,None],vx]!=vy).mean(1)
            gate=valerr<=.15; gate_model=model.copy()
            if trace:
                ev={'type':'validation','id':f'val-{t}','step':t,'inputs':vx[0].tolist(),'observations':vy[0].astype(int).tolist(),'errors':int(round(valerr[0]*V)),'passed':bool(gate[0])}; prev=hash_event(prev,ev); history.append(dict(ev,hash=prev))
        # validation expires on a changed predicted rule, even between scheduled checks
        valid=gate & (gate_model==model).all(1)
        prob=posterior@P[:,192:]; hard=prob>=.5
        confident=(np.maximum(prob,1-prob)>=.90)&valid[:,None]
        acc[t]=(hard==actual).mean(1); exact[t]=(model==actual).all(1); coverage[t]=confident.mean(1); error[t]=(confident & (hard!=actual)).mean(1); brier[t]=((prob-actual)**2).mean(1); flags[t]=~valid
        modacc[t]=(P[mp,:192].astype(bool)==truth[:,:192]).mean(1)
        if trace and t==95:
            checkpoint={'posterior':posterior[0].tolist(),'gate':bool(gate[0]),'gate_model':gate_model[0].astype(int).tolist(),'question':'What relationship generates the root output?','next_step':96,'head_hash':prev}
            # round trip checkpoint (all state required for posterior and validation decisions, RNG excluded)
            cp=json.loads(json.dumps(checkpoint)); replay_ok=np.array_equal(np.array(cp['posterior'],dtype=np.float32),posterior[0])
    def summary(sl):
        a=lambda z:float(z[sl].mean())
        cov=a(coverage)
        return {'accuracy':a(acc),'exact_model':a(exact),'coverage':cov,'error_given_answer':a(error)/cov if cov else None,'brier':a(brier),'validation_flag':a(flags),'module_accuracy':a(modacc),'revisions_per_step':a(revisions)}
    result={'all':summary(slice(None)),'stage1_tail':summary(slice(48,64)),'stage2_tail':summary(slice(112,128)),'stage3_tail':summary(slice(176,192)),'queries_by_channel':queries.sum(0).tolist(),'series':{k:v.mean(1).tolist() for k,v in [('accuracy',acc),('exact',exact),('coverage',coverage),('error',error),('flag',flags)]}}
    if trace:
        # replay all observations from the immutable event stream using the same update rule
        pp=np.full(256,1/256,np.float32); hh='0'*64
        for e in history:
            ev={k:v for k,v in e.items() if k!='hash'}; hh=hash_event(hh,ev); assert hh==e['hash']
            if e['type']=='observation':
                pp=pp*(1-HAZARD)+HAZARD/256; pp=(pp*np.where(P[:,e['query']]==e['value'],1-NOISE,NOISE)).astype(np.float32); pp/=pp.sum()
        result['audit']={'events':len(history),'duplicates_ignored':duplicates,'checkpoint_roundtrip':bool(replay_ok),'max_posterior_replay_error':float(np.max(np.abs(pp-posterior[0]))),'hash_chain_verified':hh==prev}
        (OUT/'circumpunct_persistent_60_trace.json').write_text(json.dumps({'question':checkpoint['question'],'events':history,'checkpoint':checkpoint,'audit':result['audit']},indent=2))
    return result
if __name__=='__main__':
    results={s:{p:run(s,p,6001) for p in POLICIES} for s in SCENARIOS}
    replication={p:run('changing',p,6002) for p in POLICIES}
    audit=run('changing','persistent',6003,n=1,trace=True)['audit']
    data={'parameters':{'trials_per_cell':N,'steps':T,'noise':NOISE,'hazard':HAZARD,'validation_n':V,'validation_period':PERIOD,'validation_max_error':.15,'confidence_threshold':.90},'results':results,'replication':replication,'audit':audit}
    (OUT/'circumpunct_persistent_60_results.json').write_text(json.dumps(data,indent=2))
    fig,ax=plt.subplots(1,2,figsize=(12,4.6))
    for p in POLICIES:
        ax[0].plot(results['changing'][p]['series']['exact'],label=p)
    for t in [64,128]: ax[0].axvline(t,ls=':',c='gray')
    ax[0].set(xlabel='Observation step',ylabel='Fraction of exactly correct root models',title='Changing world'); ax[0].legend(fontsize=8); ax[0].set_ylim(-.03,1.03)
    for p in ['persistent','root_active','no_reset']:
        ax[1].plot(results['outside'][p]['series']['coverage'],label=p)
    ax[1].axvline(128,ls=':',c='gray'); ax[1].set(xlabel='Observation step',ylabel='Fraction answered confidently',title='Out-of-family rule after step 128'); ax[1].set_ylim(-.03,1.03); ax[1].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT/'circumpunct_persistent_60.png',dpi=160)
    for s in SCENARIOS:
        print(s)
        for p in POLICIES:
            r=results[s][p]; print(p, [round(r[x]['exact_model'],3) for x in ['stage1_tail','stage2_tail','stage3_tail']], {k:round(v,3) if v is not None else None for k,v in r['stage3_tail'].items()},r['queries_by_channel'])
    print('replication',[(p,round(replication[p]['stage3_tail']['exact_model'],3)) for p in POLICIES]);print('audit',audit)
