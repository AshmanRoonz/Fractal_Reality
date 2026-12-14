import numpy as np, json, hashlib
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
N=8; M=56; TRIALS=128; STEPS=80
worlds=((np.arange(2**N)[:,None]>>np.arange(N))&1).astype(bool)

def graph(rng):
    masks=[worlds[:,i] for i in range(N)]; deps=[1<<i for i in range(N)]; rules=[]
    # Force shared-ancestor test: A OR (A AND B) = A.
    specs=[('and',0,1),('or',0,8),('xor',0,0),('not',2,2)]
    for k in range(N,M):
        if k-N<len(specs): op,a,b=specs[k-N]
        else:
            op=rng.choice(['and','or','xor','not']); a,b=rng.integers(0,k,2)
        rules.append((str(op),int(a),int(b)))
        x,y=masks[a],masks[b]
        masks.append({'and':x&y,'or':x|y,'xor':x^y,'not':~x}[op]); deps.append(deps[a] if op=='not' else deps[a]|deps[b])
    return np.array(masks,dtype=float),np.array(deps),rules

def weights(p): return np.prod(np.where(worlds,p,1-p),axis=1)
def approx(p,rules):
    v=list(p)
    for op,a,b in rules:
        x,y=v[a],v[b]; v.append({'and':x*y,'or':x+y-x*y,'xor':x+y-2*x*y,'not':1-x}[op])
    return np.array(v)
def posterior(ledger):
    odds=np.zeros(N)
    for i,bit,r in ledger.values(): odds[i]+=(2*bit-1)*np.log(r/(1-r))
    return 1/(1+np.exp(-odds))
def run(seed,trials):
    rng=np.random.default_rng(seed); errs=np.zeros((3,trials,STEPS)); work=[]; unaffected=[]; truth_err=[]; duplicate_ok=0; audits=0; log_example=[]; max_diff=0.; max_unaffected=0.
    for t in range(trials):
        masks,deps,rules=graph(rng); ledger={}; history=[]; prev='0'*64
        for i in range(N): ledger[f'initial{i}']=(i,int(rng.integers(2)),.8)
        initial=ledger.copy(); p=posterior(ledger); exact=masks@weights(p); stale=exact.copy(); inc=exact.copy()
        for s in range(STEPS):
            before=inc.copy(); oldp=p.copy(); key=f'event{s}'; mode=s%5
            if mode==0:
                key=str(rng.choice(list(ledger))); i,bit,r=ledger[key]; old=ledger[key]; ledger[key]=(i,1-bit,r); action='correct'
            elif mode==1:
                key=str(rng.choice(list(ledger))); old=ledger[key]; del ledger[key]; action='retract'
            elif mode==2:
                key=str(rng.choice(list(ledger))); old=ledger[key]; action='duplicate'; ledger[key]=old
            else:
                old=None; ledger[key]=(int(rng.integers(N)),int(rng.integers(2)),float(rng.uniform(.6,.96))); action='add'
            entry={'step':s,'action':action,'id':key,'old':old,'new':ledger.get(key),'prev':prev}; prev=hashlib.sha256(json.dumps(entry,sort_keys=True).encode()).hexdigest(); entry['hash']=prev; history.append(entry)
            p=posterior(ledger); changed=np.flatnonzero(np.abs(p-oldp)>1e-14); bits=sum(1<<int(i) for i in changed); affected=(deps&bits)!=0
            w=weights(p); exact=masks@w; inc[affected]=masks[affected]@w; stale[:N]=p; naive=approx(p,rules)
            for j,v in enumerate([stale,naive,inc]): errs[j,t,s]=np.mean(np.abs(v[N:]-exact[N:]))
            max_diff=max(max_diff,float(np.max(np.abs(inc-exact)))); max_unaffected=max(max_unaffected,float(np.max(np.abs(inc[~affected]-before[~affected]),initial=0)))
            if action=='duplicate': duplicate_ok+=int(np.array_equal(inc,before))
            else: work.append(int(affected.sum())); unaffected.append(int((~affected).sum()))
            # Check hash chain and replay event history from initial snapshot at end.
        replay=initial.copy()
        prev='0'*64; ok=True
        for e in history:
            payload={k:v for k,v in e.items() if k!='hash'}; h=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest(); ok &= h==e['hash'] and e['prev']==prev and replay.get(e['id'])==e['old']; prev=h
            if e['new'] is None: replay.pop(e['id'],None)
            else: replay[e['id']]=e['new']
        audits+=int(ok and replay==ledger)
        if t==0: log_example={'initial':initial,'events':history,'final':ledger}
    return {'seed':seed,'trials':trials,'steps':STEPS,'mean_errors':errs.mean(axis=(1,2)).tolist(),'final_errors':errs[:,:,-1].mean(axis=1).tolist(),'mean_errors_by_step':errs.mean(axis=1).tolist(),'max_incremental_error':max_diff,'max_unaffected_change':max_unaffected,'mean_recomputed':float(np.mean(work)),'mean_untouched':float(np.mean(unaffected)),'duplicate_checks_passed':duplicate_ok,'duplicate_checks_total':trials*(STEPS//5),'audit_checks_passed':audits,'example_log':log_example}
if __name__=='__main__':
    r=run(56,TRIALS); rep=run(156,64); data={'primary':r,'replication':rep,'nodes':M,'base_facts':N,'possible_worlds':2**N,'methods':['local only','independence approximation','dependency-aware exact'],'note':'full exact rebuild is reference, not real-world truth; independent base facts and known evidence provenance assumed'}
    (OUT/'circumpunct_belief_56_results.json').write_text(json.dumps(data,indent=2))
    fig,ax=plt.subplots(1,2,figsize=(11,4.3)); names=['Local only','Independent inputs','Dependency-aware'];
    for i,n in enumerate(names): ax[0].plot(np.arange(1,STEPS+1),r['mean_errors_by_step'][i],label=n)
    ax[0].set(xlabel='Evidence event',ylabel='Mean absolute probability error',title='Agreement with full exact rebuild'); ax[0].legend(); ax[0].grid(alpha=.2)
    ax[1].bar(['Full rebuild','Selective rebuild'],[M,r['mean_recomputed']]); ax[1].set(ylabel='Belief nodes evaluated per nonduplicate event',title='Recomputation workload'); ax[1].grid(axis='y',alpha=.2)
    fig.tight_layout(); fig.savefig(OUT/'circumpunct_belief_56.png',dpi=170); plt.close(fig)
    print(json.dumps({k:{a:b for a,b in v.items() if a not in ['mean_errors_by_step','example_log']} for k,v in [('primary',r),('replication',rep)]},indent=2))
