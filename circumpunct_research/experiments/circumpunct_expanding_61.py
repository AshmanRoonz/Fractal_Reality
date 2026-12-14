import itertools, json, hashlib
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
X=((np.arange(64)[:,None]>>np.arange(6))&1).astype(bool)
B=((np.arange(8)[:,None]>>np.arange(3))&1).astype(bool)
OPS={'AND':np.logical_and,'OR':np.logical_or,'XOR':np.logical_xor}
def op(k,a,b): return [a&b,a|b,a^b,~(a^b)][k]
def code(v): return int(np.dot(v.astype(int),1<<np.arange(8)))
def arr(c): return ((c>>np.arange(8))&1).astype(bool)
# Semantic deduplication: each function retains its simplest discovered expression.
# Expression cost counts gates in a tree, not execution cost or circuit size.
base={code(B[:,i]):(0,'abc'[i]) for i in range(3)}
allf=base.copy()
for cost in range(1,5):
    prev=list(allf.items()); new={}
    def put(v,s):
        k=code(v)
        if k not in allf and k not in new: new[k]=(cost,s)
    for k,(d,s) in prev:
        if d+1==cost: put(~arr(k),f'NOT({s})')
    for k,(d,s) in prev:
        for j,(e,t) in prev:
            if d+e+1==cost:
                for name,f in OPS.items(): put(f(arr(k),arr(j)),f'{name}({s},{t})')
    allf.update(new)
initial={code(op(k,B[:,0],B[:,1])^B[:,2]) for k in range(4)}
# Initial family matches Experiment 60. First expansion includes all <=2 gates,
# second includes <=3, third <=4. Initial family stays available at all levels.
levels=[sorted(initial)]+[sorted(initial|{k for k,(d,s) in allf.items() if d<=c},key=lambda k:(allf.get(k,(9,''))[0],k)) for c in (2,3,4)]
M=np.array([[[op(k,X[:,2*j],X[:,2*j+1]) for k in range(4)] for j in range(3)]])[0]
TABLES=np.array([arr(k) for k in range(256)])
MAJ=code(B.sum(1)>=2); MUX=code(np.where(B[:,0],B[:,1],B[:,2]))
POL=['fixed','always_expanded','triggered','triggered_no_noise_check','triggered_random']
SC=['stable','novel_rules','noise_burst','outside']
N=24; BLOCKS=24; PHASE=8; VAL=128; REPEAT=96

def world(r,root,outside=False):
    mods=M[np.arange(3),r[:3]]
    z=(mods.T.astype(int)@(1<<np.arange(3)))
    y=arr(root)[z]
    if outside: y=y^X[:,0]
    return mods,y

def run(seed,n):
    rng=np.random.default_rng(seed); result={}; sample_trace=None
    for sc in SC:
        store={p:[] for p in POL}
        for tr in range(n):
            r0=rng.integers(0,4,3); r0[0]=0 # hidden x0 not recoverable from AND module
            r1=r0.copy();r1[1]=(r1[1]+rng.integers(1,4))%4
            r2=r1.copy();r2[2]=(r2[2]+rng.integers(1,4))%4
            roots=[int(rng.choice(levels[0])),MAJ,MUX]
            worlds=[]
            for stage in range(3):
                r,root=(r0,roots[0]) if sc in ('stable','noise_burst') else ([r0,r1,r2][stage],roots[stage])
                if sc=='outside' and stage==2: r=r2;root=MAJ
                worlds.append(world(np.r_[r,0],root,sc=='outside' and stage==2))
            # Pre-generated read-only observation streams. Each query's noise is fixed
            # across policies, but fresh across query slots and blocks.
            seeds=rng.integers(0,2**32-1,BLOCKS)
            for pol in POL:
                lev=3 if pol=='always_expanded' else 0; fails=0; records=[]; old=[]; prevhash='0'*64
                for t,ss in enumerate(seeds):
                    rr=np.random.default_rng(ss); stage=t//PHASE; mods,y=worlds[stage]; p=.22 if sc=='noise_burst' and stage==1 else .05
                    mi=rr.integers(0,64,(3,32)); mn=rr.random((3,32))<p
                    ri=rr.integers(0,64,48); rn=rr.random((48,64))<p
                    vi=rr.integers(0,64,VAL); vn=rr.random(VAL)<p
                    pi=rr.integers(0,64,REPEAT); pn=rr.random((2,REPEAT))<p
                    tie=rr.random((24,64)); explore=rr.random(24)<.2
                    # Fit each intermediate module to its own observations.
                    mo=mods[np.arange(3)[:,None],mi]^mn
                    mloss=(M[np.arange(3)[:,None,None],np.arange(4)[None,:,None],mi[:,None,:]]!=mo[:,None,:]).sum(2)
                    mr=mloss.argmin(1); mp=M[np.arange(3),mr]; z=mp.T.astype(int)@(1<<np.arange(3))
                    codes=levels[lev]; mat=TABLES[np.array(codes)[:,None],z]; obs=[]; ix=[]
                    for k in range(48):
                        q=int(ri[k])
                        if k>=40 and pol!='triggered_random' and not explore[k-24]:
                            loss=(mat[:,ix]!=np.array(obs)).sum(1); w=np.exp(-1.8*(loss-loss.min())); pred=w@mat/w.sum(); q=int(np.argmin(abs(pred-.5)+tie[k-24]*1e-5))
                        ix.append(q);obs.append(bool(y[q]^rn[k,q]))
                    loss=(mat[:,ix]!=np.array(obs)).sum(1); j=int(loss.argmin()); model=mat[j]; vobs=y[vi]^vn; verr=float(np.mean(model[vi]!=vobs)); repeat=(y[pi][None,:]^pn); disagree=float(np.mean(repeat[0]!=repeat[1])); noisy=disagree>.22
                    # Validation is not used to pick the candidate within a block.
                    passed=verr<=.125; previous=lev
                    if passed: fails=0
                    elif noisy and pol!='triggered_no_noise_check': fails=0
                    else: fails+=1
                    if pol.startswith('triggered') and fails>=2 and lev<3: lev+=1;fails=0
                    exact=bool(np.all(model==y)); acc=float(np.mean(model==y))
                    ev={'step':t,'module_rules':mr.tolist(),'root_expression':allf.get(codes[j],(None,'initial'))[1],'root_code':codes[j],'level':previous,'next_level':lev,'validation_error':verr,'repeat_disagreement':disagree,'accepted':passed,'exact':exact,'accuracy':acc,'module_accuracy':float(np.mean(mp==mods)),'noisy_flag':noisy,'expanded':lev>previous}
                    if sc=='novel_rules' and tr==0 and pol=='triggered' and seed==6101:
                        ev.update({'question':'What relationship generates the root output?','module_queries':mi.tolist(),'module_observations':mo.astype(int).tolist(),'root_queries':ix,'root_observations':[int(v) for v in obs],'validation_inputs':vi.tolist(),'validation_observations':vobs.astype(int).tolist(),'repeat_inputs':pi.tolist(),'repeat_observations':repeat.astype(int).tolist()})
                        prevhash=hashlib.sha256((prevhash+json.dumps(ev,sort_keys=True)).encode()).hexdigest();ev['hash']=prevhash
                    records.append(ev)
                if sc=='novel_rules' and tr==0 and pol=='triggered' and seed==6101: sample_trace=records
                store[pol].append(records)
        result[sc]={}
        for pol,rows in store.items():
            def summ(start,end):
                cells=[e for row in rows for e in row[start:end]]; a=lambda k:float(np.mean([e[k] for e in cells])); accepted=[e for e in cells if e['accepted']]
                return dict(exact=a('exact'),accuracy=a('accuracy'),coverage=a('accepted'),accepted_exact=float(np.mean([e['accepted'] and e['exact'] for e in cells])),wrong_given_accepted=float(np.mean([not e['exact'] for e in accepted])) if accepted else None,point_error_given_accepted=float(np.mean([1-e['accuracy'] for e in accepted])) if accepted else None,expansions=float(sum(e['expanded'] for e in cells)/len(rows)),noise_flag=a('noisy_flag'),module_accuracy=a('module_accuracy'))
            result[sc][pol]={'all':summ(0,24),'phase1':summ(0,8),'phase2':summ(8,16),'phase3':summ(16,24),'tail2':summ(13,16),'tail3':summ(21,24),'final_expanded':float(np.mean([r[-1]['next_level']>0 for r in rows])),'series':{k:[float(np.mean([r[t][k] for r in rows])) for t in range(24)] for k in ('exact','accepted','level','noisy_flag')}}
    return result,sample_trace
if __name__=='__main__':
    a,trace=run(6101,N); b,_=run(6102,12)
    data={'params':{'primary_trials_per_scenario':N,'replication_trials_per_scenario':12,'blocks':BLOCKS,'validation_n':VAL,'repeat_pairs':REPEAT,'module_queries_per_block':96,'root_queries_per_block':48,'candidate_counts':[len(x) for x in levels],'majority_min_gate_cost':allf[MAJ][0],'mux_min_gate_cost':allf[MUX][0]},'primary':a,'replication':b}
    (OUT/'circumpunct_expanding_61_results.json').write_text(json.dumps(data,indent=2));(OUT/'circumpunct_expanding_61_trace.json').write_text(json.dumps(trace,indent=2))
    fig,ax=plt.subplots(2,2,figsize=(11,7))
    for p in POL:
        ax[0,0].plot(a['novel_rules'][p]['series']['exact'],label=p);ax[0,1].plot(a['novel_rules'][p]['series']['level'],label=p);ax[1,0].plot(a['noise_burst'][p]['series']['level'],label=p);ax[1,1].plot(a['outside'][p]['series']['accepted'],label=p)
    for x,title,yl in zip(ax.flat,['Novel rules','Expansion in novel world','Noise-only disturbance','Out-of-family world'],['Exact model fraction','Grammar level','Grammar level','Accepted fraction']):
        for t in (8,16):x.axvline(t-.5,c='gray',ls=':')
        x.set(title=title,xlabel='Investigation block',ylabel=yl);x.legend(fontsize=7)
    fig.tight_layout();fig.savefig(OUT/'circumpunct_expanding_61.png',dpi=150)
    print(data['params']);
    for s in SC:
        print(s)
        for p in POL:
            r=a[s][p];print(p, 'tail2',r['tail2'],'tail3',r['tail3'],'expanded',r['final_expanded'])
    print('replicate novel',[(p,b['novel_rules'][p]['tail3']['exact']) for p in POL])
