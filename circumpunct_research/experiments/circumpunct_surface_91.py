"""Experiment 91. Learned lateral adjacency, prescribed chronological layers and faces.
Run alongside circumpunct_growing_coax_90.py. No physical EM simulation."""
import numpy as np, json, itertools
from pathlib import Path
from collections import Counter
from circumpunct_growing_coax_90 import Cable
O=Path(__file__).parent; K=8; L=6; STEPS=180

def components(V,E):
    p={v:v for v in V}
    def root(x):
        while p[x]!=x:x=p[x]
        return x
    for a,b in E:p[root(a)]=root(b)
    return len({root(v) for v in V})

def rank2(cols):
    piv={}
    for v in cols:
        while v:
            j=v.bit_length()-1
            if j in piv:v^=piv[j]
            else:piv[j]=v;break
    return len(piv)

def topology(layers,occ):
    V={(t,k) for t,ks in enumerate(occ) for k in ks}; E=set(); F=[]
    def edge(a,b):return tuple(sorted((a,b)))
    for t,es in enumerate(layers):
        E.update(edge((t,a),(t,b)) for a,b in es)
    for t in range(L-1):
        E.update(edge((t,k),(t+1,k)) for k in occ[t]&occ[t+1])
        for a,b in layers[t]&layers[t+1]:
            c=[(t,a),(t,b),(t+1,b),(t+1,a)];F.append([edge(c[i],c[(i+1)%4]) for i in range(4)])
    ei={e:i for i,e in enumerate(sorted(E))};inc=Counter(e for f in F for e in f)
    b0=components(V,E);r=rank2([sum(1<<ei[e] for e in f) for f in F]);b1=len(E)-len(V)+b0-r;b2=len(F)-r
    bd=[e for e in E if inc[e]==1];bv={v for e in bd for v in e};deg=Counter(v for e in bd for v in e)
    bad=0
    for v in V:
        le=[]
        for f in F:
            near=[e[1] if e[0]==v else e[0] for e in f if v in e]
            if len(near)==2:le.append(tuple(near))
        lv={u for e in le for u in e};ld=Counter(u for e in le for u in e)
        if not lv or components(lv,le)!=1 or any(d not in (1,2) for d in ld.values()) or sum(d==1 for d in ld.values()) not in (0,2):bad+=1
    loops=components(bv,bd) if bv else 0
    manifold=bool(E and all(inc[e] in (1,2) for e in E) and bad==0 and all(d==2 for d in deg.values()))
    return dict(vertices=len(V),edges=len(E),faces=len(F),b0=b0,b1=b1,b2=b2,boundary_loops=loops,manifold=manifold,cylinder=bool(manifold and (b0,b1,b2,loops)==(1,1,0,2)))

def run(seed,kind,noise=.04,shuffle=False):
    rng=np.random.default_rng(seed);proto=rng.choice([-1,1],(K,64));cable=Cable(.43)
    if kind=='ring':true={tuple(sorted((i,(i+1)%K))) for i in range(K)}
    elif kind=='line':true={(i,i+1) for i in range(K-1)}
    elif kind=='two_rings':true={tuple(sorted((b+i,b+(i+1)%4))) for b in (0,4) for i in range(4)}
    else:true=set(itertools.combinations(range(K),2))
    neigh={i:[b if a==i else a for a,b in true if i in (a,b)] for i in range(K)}
    layers=[];occ=[];labels=[];trace=[]
    for t in range(L):
        ids=[];k=int(rng.integers(K))
        for step in range(STEPS):
            x=np.zeros(64,int);mask=rng.choice(64,48,replace=False);x[mask]=proto[k,mask]*np.where(rng.random(48)<noise,-1,1)
            ids.append(cable.append(x,0));labels.append(k)
            k=int(rng.integers(K)) if rng.random()<.08 else int(rng.choice(neigh[k]))
        if shuffle:ids=list(np.random.default_rng(seed+100000+t).permutation(ids))
        counts=Counter(tuple(sorted((a,b))) for a,b in zip(ids,ids[1:]) if a!=b);deg=Counter()
        for (a,b),n in counts.items():deg[a]+=n;deg[b]+=n
        es={e for e,n in counts.items() if n>=3 and n/min(deg[e[0]],deg[e[1]])>=.15}
        layers.append(es);occ.append(set(ids));trace.append({'edges':[list(e) for e in sorted(es)],'occupied':sorted(set(ids))})
    maj={i:int(np.bincount(np.array(labels)[b['positions']],minlength=K).argmax()) for i,b in enumerate(cable.branches)}
    valid=total=0
    for es in layers:
        mapped={tuple(sorted((maj[a],maj[b]))) for a,b in es};valid+=len(mapped&true);total+=len(mapped)
    r=topology(layers,occ);r.update(branches=len(cable.branches),precision=valid/max(total,1),recall=valid/(L*len(true)),history_valid=cable.verify())
    B=len(cable.branches);A=np.zeros((B,B))
    for es in layers:
        for a,b in es:A[a,b]+=1;A[b,a]+=1
    vals,vec=np.linalg.eigh(np.diag(A.sum(1))-A);xy=vec[:,1:3]
    return r,dict(layers=trace,xy=xy.tolist(),branch_labels_evaluation_only=maj,eigenvalues=vals.tolist())

def main():
    conditions=[('ring',.04,False),('ring_shuffled',.04,True),('line',.04,False),('two_rings',.04,False),('random',.04,False),('ring_noisy',.20,False)]
    out={};examples={}
    for name,noise,sh in conditions:
        kind='ring' if name.startswith('ring') else name;trials=[]
        for s in range(24):
            r,e=run(91000+s,kind,noise,sh);trials.append(r)
            if s==0 or (r['cylinder'] and not examples[name].get('cylinder',False)):examples[name]={**e,'cylinder':r['cylinder'],'seed':91000+s}
        def summary(rows):return {k:float(np.mean([r[k] for r in rows])) for k in rows[0]}
        out[name]={'primary':summary(trials[:16]),'replication':summary(trials[16:]),'trials':trials}
        print(name,out[name]['primary'],out[name]['replication'],flush=True)
    (O/'circumpunct_surface_91_results.json').write_text(json.dumps(out,indent=2));(O/'circumpunct_surface_91_example.json').write_text(json.dumps(examples,indent=2,default=int))
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig=plt.figure(figsize=(13,8))
    for n,name in enumerate(['ring','ring_shuffled','line','two_rings']):
        ax=fig.add_subplot(2,3,n+1,projection='3d');e=examples[name];xy=np.array(e['xy'])
        for t,row in enumerate(e['layers']):
            ids=row['occupied'];ax.scatter(xy[ids,0],xy[ids,1],np.full(len(ids),t),s=10)
            for a,b in row['edges']:ax.plot(xy[[a,b],0],xy[[a,b],1],[t,t],color='tab:blue',alpha=.8)
        for t in range(L-1):
            for k in set(e['layers'][t]['occupied'])&set(e['layers'][t+1]['occupied']):ax.plot([xy[k,0]]*2,[xy[k,1]]*2,[t,t+1],color='gray',alpha=.4)
        ax.set_title(name.replace('_',' ')+' | seed '+str(e['seed']));ax.set_zlabel('history window');ax.set_xticks([]);ax.set_yticks([])
    ax=fig.add_subplot(2,3,5);names=list(out);p=np.arange(len(names));ax.bar(p-.17,[out[n]['primary']['cylinder']*100 for n in names],.34,label='primary');ax.bar(p+.17,[out[n]['replication']['cylinder']*100 for n in names],.34,label='replication');ax.set_xticks(p,names,rotation=40,ha='right');ax.set_ylabel('Cylinder classification (%)');ax.legend()
    ax=fig.add_subplot(2,3,6);ax.bar(p,[out[n]['primary']['b1'] for n in names]);ax.set_xticks(p,names,rotation=40,ha='right');ax.set_ylabel('Mean first Betti number');fig.suptitle('Experiment 91 | Learned lateral connections and prescribed axial layering');fig.tight_layout();fig.savefig(O/'circumpunct_surface_91.png',dpi=150)
if __name__=='__main__':main()
