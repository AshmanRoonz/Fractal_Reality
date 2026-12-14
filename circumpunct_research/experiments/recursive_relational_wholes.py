"""Reproducible synthetic experiment: learned relation macros, exact semantics, repair.
Run: python recursive_relational_wholes.py. Requires numpy.
"""
from collections import Counter
from pathlib import Path
import csv
import numpy as np

N=32; K=6; SEEDS=16; BUDGET=24

def replace(seq,pair,symbol):
    out=[]; i=0
    while i<len(seq):
        if i+1<len(seq) and (seq[i],seq[i+1])==pair:
            out.append(symbol); i+=2
        else: out.append(seq[i]); i+=1
    return tuple(out)

def discover(corpus):
    seqs=list(corpus); rules=[]
    for _ in range(BUDGET):
        counts=Counter(p for seq in seqs for p in zip(seq,seq[1:]))
        if not counts: break
        pair=max(counts,key=lambda p:(counts[p],-p[0],-p[1]))
        symbol=K+len(rules)
        new=[replace(seq,pair,symbol) for seq in seqs]
        saved=sum(map(len,seqs))-sum(map(len,new))
        # Charge 2 symbols for the rule plus N entries for compiled lookup.
        if saved<=2+N: break
        rules.append(pair); seqs=new
    return rules,seqs

def encode(seq,rules):
    for i,pair in enumerate(rules): seq=replace(seq,pair,K+i)
    return seq

def compile_tables(base,rules):
    tables=list(base.copy())
    for a,b in rules: tables.append(tables[b][tables[a]])
    return tables

def run(seq,tables):
    states=np.arange(N)
    for s in seq: states=tables[s][states]
    return states

def depth(rules):
    d=[0]*K
    for a,b in rules:d.append(1+max(d[a],d[b]))
    return max(d)

def one(seed):
    rng=np.random.default_rng(seed)
    truth=np.stack([rng.permutation(N) for _ in range(K)])
    # Relation identity supplied, all start states observed, shuffled observations.
    base=np.full_like(truth,-1)
    observations=[(r,i,int(truth[r,i])) for r in range(K) for i in range(N)]
    rng.shuffle(observations)
    for r,i,j in observations:base[r,i]=j
    motifs=[tuple(rng.integers(K,size=5)) for _ in range(5)]
    # Generate structured episodes using hidden motifs and pairs of motifs.
    # Holdout episodes have different motif-index sequences from all training episodes.
    def episode(ids):return sum((motifs[i] for i in ids),())
    train_ids=[tuple(rng.integers(5,size=8)) for _ in range(160)]
    train=[episode(ids) for ids in train_ids]
    held=[]
    while len(held)<100:
        ids=tuple(rng.integers(5,size=8))
        if ids not in train_ids and ids not in held:held.append(ids)
    tests=[episode(ids) for ids in held]
    shuffled=[tuple(rng.permutation(seq)) for seq in train]
    random_tests=[tuple(rng.integers(K,size=40)) for _ in range(100)]
    rules, compressed=discover(train); control,_=discover(shuffled)
    tables=compile_tables(base,rules); ct=compile_tables(base,control)
    changed=base.copy(); changed[0,[0,1]]=changed[0,[1,0]]
    repaired=list(tables)
    repaired[0]=changed[0]
    dirty={0}
    for j,(a,b) in enumerate(rules,K):
        if a in dirty or b in dirty:
            dirty.add(j)
            repaired[j]=repaired[b][repaired[a]]
    assert all(np.array_equal(a,b) for a,b in zip(repaired,compile_tables(changed,rules)))
    rows=[]
    for label,seqs in [('structured',tests),('random',random_tests)]:
        lengths=[]; clengths=[]; wrong=0; stale=0; repaired_wrong=0
        for seq in seqs:
            enc=encode(seq,rules); ce=encode(seq,control)
            target=run(seq,truth)
            wrong+=np.count_nonzero(run(enc,tables)!=target)+np.count_nonzero(run(ce,ct)!=target)
            new_target=run(seq,changed)
            stale+=np.count_nonzero(run(enc,tables)!=new_target)
            repaired_wrong+=np.count_nonzero(run(enc,repaired)!=new_target)
            lengths.append(len(enc)); clengths.append(len(ce))
        rows.append(dict(seed=seed,test=label,episodes=len(seqs),original=sum(map(len,seqs)),learned=sum(lengths),shuffled=sum(clengths),rules=len(rules),control_rules=len(control),max_depth=depth(rules),train_original=sum(map(len,train)),train_compiled=sum(map(len,compressed)),rule_storage_entries=len(rules)*(N+2),checks=2*N*len(seqs),errors=wrong,stale_errors=stale,repaired_errors=repaired_wrong,repair_checks=N*len(seqs),affected_rules=len(dirty)-1))
    return rows

if __name__=='__main__':
    rows=[r for seed in range(SEEDS) for r in one(seed)]
    with open(Path(__file__).with_suffix('.csv'),'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for kind in ['structured','random']:
        rr=[r for r in rows if r['test']==kind]
        print(kind,{k:sum(r[k] for r in rr) for k in ['original','learned','shuffled','checks','errors','stale_errors','repaired_errors','repair_checks']})
        print('mean rules',np.mean([r['rules'] for r in rr]),'control',np.mean([r['control_rules'] for r in rr]),'depth',np.mean([r['max_depth'] for r in rr]),'max depth',max(r['max_depth'] for r in rr),'affected',np.mean([r['affected_rules'] for r in rr]))
        print('training tokens and storage',*[sum(r[k] for r in rr) for k in ['train_original','train_compiled','rule_storage_entries']])
    # Exhaustive test of transitivity on finite relations.
    order=np.triu(np.ones((N,N),dtype=bool),1)
    adjacency=np.roll(np.eye(N,dtype=bool),1,axis=1)
    for name,R in [('strict order',order),('cyclic successor',adjacency)]:
        two=(R.astype(int)@R.astype(int))>0
        print(name,'two-step pairs',two.sum(),'not direct',np.count_nonzero(two & ~R))
