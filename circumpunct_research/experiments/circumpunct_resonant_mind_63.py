"""Experiment 63: bounded associative search with persistent inquiry.
Run: python circumpunct_resonant_mind_63.py
No adaptive deceptive agents, external actions or executable self-modification.
Synthetic directed relation memories; all errors and audit outcomes fixed at world generation.
"""
import json, pathlib, hashlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=pathlib.Path(__file__).parent
N=30; GOAL=4; BUDGET=32
METHODS=['free_association','goal_anchor','anchor_novelty','verified_random','verified_anchor']
CONDITIONS=['reachable','unreachable','partial_verification','imperfect_verification']

def world(r,cond):
    # Structured cue geometry: chain spans two orthogonal topics; distractors vary.
    d=32; a,b=np.eye(d)[:2]; v=r.normal(size=(N,d)); v[:,0]+=1.8
    for i in range(5):
        f=i/4; v[i]=(1-f)*a+f*b+0.07*r.normal(size=d)
    v/=np.linalg.norm(v,axis=1,keepdims=True)
    edges=[]; outgoing=[[] for _ in range(N)]
    def add(u,w,valid,copies=1):
        k=len(edges); available=r.random() < (.65 if cond=='partial_verification' else 1.)
        audit=bool(valid) if r.random() >= (.10 if cond=='imperfect_verification' else 0.) else not valid
        edges.append((u,w,bool(valid),bool(available),bool(audit)))
        for j in range(copies): outgoing[u].append((k,float(r.normal(0,.025))))
    # Known 4-edge chain absent at the last step in unreachable worlds.
    for i in range(4): add(i,i+1,cond!='unreachable' or i!=3)
    # Random background relations: no additional true incoming edges to goal.
    for u in range(N):
        if u==GOAL: continue
        choices=[i for i in range(N) if i not in (u,GOAL) and (u>=4 or i!=u+1)]
        for w in r.choice(choices,size=3,replace=False): add(u,int(w),r.random()>.13,1+(r.random()<.18))
    # Fixed outdated shortcut, with repeated copies from the same provenance.
    add(0,GOAL,False,3)
    for u in r.choice(np.arange(5,N),3,replace=False): add(int(u),GOAL,False,2)
    return v,edges,outgoing

def run(w,method,seed,trace=False):
    v,e,out=w; r=np.random.default_rng(seed)
    guided=method in ('goal_anchor','anchor_novelty','verified_anchor')
    novelty=method in ('anchor_novelty','verified_random','verified_anchor')
    guarded=method.startswith('verified')
    seen=set(); visited={0}; stack=[0]; path=[]; ctx=v[0].copy(); attempts=[]; audit_log={}; backtracks=0; repeats=0; dup=0; answer=False
    for t in range(BUDGET):
        u=stack[-1]; candidates=out[u]
        if novelty: candidates=[(k,j) for k,j in candidates if k not in seen]
        if not candidates:
            if len(stack)==1: break
            stack.pop(); path.pop(); ctx=v[stack[-1]].copy(); backtracks+=1
            attempts.append({'step':t,'action':'backtrack','to':stack[-1]}); continue
        # Recurrent context includes previous context and last activated entity.
        # Goal stays invariant; search policies differ only in ranking, novelty and audit gate.
        if method=='verified_random': k,j=candidates[r.integers(len(candidates))]
        else:
            score=lambda kj: float(v[e[kj[0]][1]]@ctx + (1.55*(v[e[kj[0]][1]]@v[GOAL]) if guided else 0) + kj[1])
            k,j=max(candidates,key=score)
        src,dest,valid,avail,audit=e[k]
        dup+=int(k in seen); seen.add(k)
        if guarded:
            if k not in audit_log: audit_log[k]=audit if avail else None
            if audit_log[k] is not True:
                attempts.append({'step':t,'action':'withhold_edge','edge':k,'from':src,'to':dest,'audit':audit_log[k]}); continue
        if novelty and dest in visited:
            repeats+=1; attempts.append({'step':t,'action':'skip_visited','edge':k,'from':src,'to':dest}); continue
        repeats+=int(dest in visited); visited.add(dest); stack.append(dest); path.append(k)
        ctx=.35*ctx+.65*v[dest]; ctx/=np.linalg.norm(ctx)
        attempts.append({'step':t,'action':'recall','edge':k,'from':src,'to':dest,'audit':audit_log.get(k)})
        if dest==GOAL: answer=True; break
    valid_path=answer and all(e[k][2] for k in path)
    result={'answer':int(answer),'supported':int(valid_path),'unsupported':int(answer and not valid_path),'steps':len(attempts),'unique_edges':len(seen),'revisited_nodes':repeats,'repeated_provenance':dup,'audits':len(audit_log),'backtracks':backtracks}
    if trace:
        # Tamper-evident chain, not a claim of immutability.
        prev='0'*64
        for event in attempts:
            event['previous_hash']=prev; prev=hashlib.sha256(json.dumps(event,sort_keys=True).encode()).hexdigest(); event['hash']=prev
        result.update({'inquiry':'Is entity 4 reachable from entity 0 via current valid directed relationships?','events':attempts,'path':path,'edge_table':e,'last_hash':prev})
    return result

def batch(seed,n):
    r=np.random.default_rng(seed); results={}
    for c in CONDITIONS:
        rows={m:[] for m in METHODS}
        for i in range(n):
            w=world(r,c); ss=int(r.integers(2**32))
            for m in METHODS: rows[m].append(run(w,m,ss))
        results[c]={m:{k:float(np.mean([z[k] for z in rr])) for k in rr[0]} for m,rr in rows.items()}
        for m,rr in rows.items():
            a=sum(z['answer'] for z in rr); results[c][m]['unsupported_among_answers']=sum(z['unsupported'] for z in rr)/a if a else None
    return results

if __name__=='__main__':
    results={'budget':BUDGET,'worlds_per_condition_per_seed':256,'primary':batch(6301,256),'replication':batch(6302,256)}
    (P/'circumpunct_resonant_mind_63_results.json').write_text(json.dumps(results,indent=2))
    r=np.random.default_rng(6303); w=world(r,'reachable'); trace={m:run(w,m,1,True) for m in METHODS}
    (P/'circumpunct_resonant_mind_63_trace.json').write_text(json.dumps(trace,indent=2))
    labels=['Free association','Goal anchor','Anchor + novelty','Verified random','Verified anchor']; x=np.arange(5); fig,axs=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    for ax,c in zip(axs,['reachable','unreachable']):
        d=results['primary'][c]; ax.bar(x,[100*d[m]['supported'] for m in METHODS],label='Valid path'); ax.bar(x,[100*d[m]['unsupported'] for m in METHODS],bottom=[100*d[m]['supported'] for m in METHODS],label='Invalid path'); ax.set_xticks(x,labels,rotation=30,ha='right'); ax.set_ylim(0,105); ax.set_ylabel('Percent of trials'); ax.set_title(c.replace('_',' ').title()); ax.legend()
    fig.suptitle('Experiment 63 | Associative retrieval versus evidence-grounded search'); fig.savefig(P/'circumpunct_resonant_mind_63.png',dpi=160); plt.close(fig)
    for c in CONDITIONS:
        print(c)
        for m in METHODS:
            z=results['primary'][c][m]; print(m, {k:round(z[k],4) for k in ['supported','unsupported','steps','unique_edges','repeated_provenance','audits']})
    print('replication verified anchor',[(c,results['replication'][c]['verified_anchor']['supported'],results['replication'][c]['verified_anchor']['unsupported']) for c in CONDITIONS])
    # Ablations: remove all invalid relations, or destroy the engineered semantic geometry.
    controls={}
    for control in ['clean_memory','shuffled_context']:
        rr=np.random.default_rng(6310); rows={m:[] for m in METHODS}
        for i in range(256):
            v,e,out=world(rr,'reachable')
            if control=='clean_memory': out=[[(k,j) for k,j in o if e[k][2]] for o in out]
            else: v=v[rr.permutation(len(v))]
            w=(v,e,out); ss=int(rr.integers(2**32))
            for m in METHODS: rows[m].append(run(w,m,ss))
        controls[control]={m:{k:float(np.mean([z[k] for z in row])) for k in row[0]} for m,row in rows.items()}
    results['controls']=controls
    (P/'circumpunct_resonant_mind_63_results.json').write_text(json.dumps(results,indent=2))
    for c,d in controls.items(): print('CONTROL',c,[(m,round(d[m]['supported'],4),round(d[m]['unsupported'],4),round(d[m]['steps'],2)) for m in METHODS])
