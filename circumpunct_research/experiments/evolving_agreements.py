"""Local voluntary coalition formation in a synthetic three-account economy.
Run python evolving_agreements.py; results written alongside script.
Each pair is a unit of negotiation with two members and equal split. Transferable
surplus, truthful reports, additive internal costs and repairable external effects.
No global optimizer is used for local proposals; global enumeration is a benchmark.
"""
import numpy as np, itertools, csv
from pathlib import Path
from functools import lru_cache
N=1600; P=6; T=24; EPS=1e-9
rng=np.random.default_rng(20261214)
@lru_cache(None)
def options(n):return np.array(list(itertools.product(range(3),repeat=n)),dtype=int)
def make_world():
    v=np.zeros((P,3)); e=np.zeros((P,3,3))
    v[:,1]=(rng.uniform(.1,3,(P,2))-rng.uniform(0,1.6,(P,2))).sum(1)
    v[:,2]=(rng.uniform(-.5,2,(P,2))-rng.uniform(0,.8,(P,2))).sum(1)
    e[:,1]=rng.uniform(-2.2,.4,(P,3)); e[:,2]=rng.uniform(-.7,1.8,(P,3))
    return v,e

def evaluate(v,e,m,choices):
    x=np.array(m); vals=v[x,choices].sum(axis=-1); impacts=e[x,choices].sum(axis=-2)
    return vals-np.maximum(-impacts,0).sum(axis=-1)

def best(v,e,m):
    opts=options(len(m)); scores=evaluate(v,e,m,opts); k=scores.argmax()
    return float(scores[k]),tuple(opts[k])

def negotiate(v,e,mode,seed,initial=None):
    r=np.random.default_rng(seed); calls=0; cost=0; accepted=0; triples=0
    cache={}
    def quote(m):
        nonlocal calls,cost
        if m not in cache:
            cache[m]=best(v,e,m); calls+=1; cost+=3**len(m)
        return cache[m]
    # Groups: membership, project choices, promised payoff for each pair.
    groups=[]
    for i in range(P):
        s,c=quote((i,));groups.append(((i,),c,np.array([s])))
    base=sum(g[2].sum() for g in groups)
    if initial is not None: # Reconstitution after changed world: each legacy group proposes new deal against new standalone outside options.
        single={g[0][0]:g for g in groups};groups=[]
        for m,c,pay in initial:
            floors=np.array([single[i][2][0] for i in m]); s,newc=quote(m)
            if s>=floors.sum()-EPS:
                groups.append((m,newc,floors+max(0,s-floors.sum())/len(m)))
            else:groups.extend(single[i] for i in m)
    if mode=='standalone': return groups,base,0,cost,0,0
    for t in range(T):
        if len(groups)<2:break
        k=3 if mode=='triple' and len(groups)>=3 and t%2==1 else 2
        ids=sorted(r.choice(len(groups),k,replace=False)); sel=[groups[i] for i in ids]
        pairs=sorted((i,c,p) for m,ch,pay in sel for i,c,p in zip(m,ch,pay));m=tuple(i for i,c,p in pairs)
        oldc=tuple(c for i,c,p in pairs); floors=np.array([p for i,c,p in pairs]); old=floors.sum()
        if mode=='fixed': s=float(evaluate(v,e,m,np.array(oldc))); c=oldc;cost+=1
        else:s,c=quote(m)
        # voluntary unanimous acceptance, split new surplus equally across pairs.
        if s>old+EPS:
            pay=floors+(s-old)/len(m); assert np.all(pay>=floors-EPS)
            assert abs(pay.sum()-s)<1e-8
            groups=[g for i,g in enumerate(groups) if i not in ids]+[(m,c,pay)]
            accepted+=1;triples+=k==3
    return groups,base,accepted,cost,triples,calls

def total(groups):return sum(g[2].sum() for g in groups)
def report(groups):return len(groups),max(len(g[0]) for g in groups)
def main():
    rows=[]; dynamic=[]; trap=[]
    for t in range(N):
        v,e=make_world(); opt,_=best(v,e,tuple(range(P)))
        gs={}
        for mode in ('standalone','fixed','pair','triple'):
            g,base,a,c,tr,ca=negotiate(v,e,mode,t+481);gs[mode]=g
            s=total(g); assert s<=opt+1e-8 and s>=base-EPS
            # Every group's payments match actual fully repaired project surplus.
            for m,ch,pay in g:assert abs(float(evaluate(v,e,m,np.array(ch)))-pay.sum())<1e-8
            rows.append((t,mode,s,base,opt,a,c,tr,*report(g)))
        # Change two pairs' underlying project valuations and impacts. Compare
        # frozen projects/promises with renegotiation under new outside options.
        vv,ee=make_world(); ids=rng.choice(P,2,replace=False);v2=v.copy();e2=e.copy();v2[ids]=vv[ids];e2[ids]=ee[ids]
        old=gs['triple']; frozen=sum(float(evaluate(v2,e2,m,np.array(ch))) for m,ch,p in old)
        short=sum(max(0,p.sum()-float(evaluate(v2,e2,m,np.array(ch)))) for m,ch,p in old)
        oldpay=np.zeros(P)
        for m,ch,p in old:oldpay[list(m)]=p
        g,b,a,c,tr,ca=negotiate(v2,e2,'triple',t+981,initial=old)
        newpay=np.zeros(P)
        for m,ch,p in g:newpay[list(m)]=p
        o2,_=best(v2,e2,tuple(range(P)))
        dynamic.append((t,frozen,short,total(g),b,o2,int(np.any(newpay<oldpay-EPS)),np.sum(newpay<oldpay-EPS)))
    # Exact three-way complementarity trap: three cyclic projects, each costs
    # 1 resource and restores another. Each yields .4 after internal repairs.
    # Other three pairs have no beneficial projects, no environmental effects.
    v=np.zeros((P,3));e=np.zeros((P,3,3));v[:3,1]=.4;v[:,2]=-1
    for i in range(3):e[i,1,i]=-1;e[i,1,(i+1)%3]=1
    for t in range(N):
        for mode in ('pair','triple'):
            g,b,a,c,tr,ca=negotiate(v,e,mode,t+4000);trap.append((t,mode,total(g),a,c))
    def save(name,head,data):
        with Path(__file__).with_name(name).open('w') as f:w=csv.writer(f);w.writerow(head);w.writerows(data)
    save('evolving_agreements.csv',['trial','mode','surplus','standalone','global_optimum','merges','candidate_evaluations','triple_merges','groups','largest_group'],rows)
    save('evolving_agreements_revision.csv',['trial','frozen_project_surplus','unfunded_old_promises','revised_surplus','new_standalone','new_optimum','any_old_payoff_reduced','pairs_with_reduced_payoff'],dynamic)
    save('evolving_agreements_trap.csv',['trial','mode','surplus','merges','candidate_evaluations'],trap)
    for mode in ('standalone','fixed','pair','triple'):
        x=np.array([r[2:] for r in rows if r[1]==mode]);print(mode,'mean',x.mean(0),'opt freq',np.mean(abs(x[:,0]-x[:,2])<EPS),'improved',np.mean(x[:,0]>x[:,1]+EPS))
    x=np.array(dynamic);print('revision mean',x[:,1:].mean(0),'short freq',np.mean(x[:,2]>EPS),'revised optimum freq',np.mean(abs(x[:,3]-x[:,5])<EPS))
    for mode in ('pair','triple'):
        x=np.array([r[2:] for r in trap if r[1]==mode]);print('trap',mode,x.mean(0),'success',np.mean(x[:,0]>EPS))
if __name__=='__main__':main()
