from itertools import product
from collections import Counter
import random,csv,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def variables(n): return [sum(((i>>(n-j-1))&1)<<i for i in range(1<<n)) for j in range(n)]
def table(n,f): return sum(f(*[(i>>(n-j-1))&1 for j in range(n)])<<i for i in range(1<<n))
def apply(f,args,mask):
    # Shannon expansion on bit-parallel truth tables; NAND special case
    if len(args)==2 and f==7: return mask^(args[0]&args[1])
    if len(args)==0: return mask if f&1 else 0
    a=args[0]; half=1<<(len(args)-1); lower=f&((1<<half)-1); upper=f>>half
    if lower==upper: return apply(lower,args[1:],mask)
    return ((mask^a)&apply(lower,args[1:],mask)) | (a&apply(upper,args[1:],mask))
def compositions(total,k):
    if k==1:
        yield (total,);return
    for i in range(total+1):
        for tail in compositions(total-i,k-1): yield (i,)+tail

def enumerate_functions(n,ops,budget,seed=1):
    mask=(1<<(1<<n))-1; rng=random.Random(seed)
    layers=[variables(n)]; found={x:(0,0) for x in layers[0]}; witness={x:None for x in layers[0]}; checks=0; depth=0
    while checks<budget and len(found)<mask+1:
        depth+=1; new={}; spec=[(op,cs) for op in ops for cs in compositions(depth-1,op[0])]; rng.shuffle(spec)
        for (arity,fn,physical),cs in spec:
            pools=[layers[c] for c in cs]
            for args in product(*pools):
                if arity==2 and fn==7 and cs[0]==cs[1] and args[0]>args[1]: continue
                if arity==2 and fn==7 and cs[0]>cs[1]: continue
                checks+=1; z=apply(fn,args,mask)
                if z not in found:
                    if z not in new: new[z]=(depth,checks); witness[z]=(fn,args)
                if checks>=budget: break
            if checks>=budget: break
        found.update(new); layer=list(new); rng.shuffle(layer); layers.append(layer)
        if not layer: break
    return found,checks,witness

def support(f,n): return all(any(((f>>i)^(f>>(i^(1<<j))))&1 for i in range(1<<n)) for j in range(n))
NAND=(2,7,1)
# Task curriculum supplies examples, not symbolic gate names. Repetition drives promotion.
rng=random.Random(20261213)
family=[table(3,lambda a,b,c:int(a+b+c>=2)),table(3,lambda a,b,c:a^b^c),table(3,lambda a,b,c:b if a else c)]
training=family*8+[rng.randrange(256) for _ in range(18)]; rng.shuffle(training)
train,trainchecks,trainw=enumerate_functions(3,[NAND],2_000_000)
assert len(train)==256
counts=Counter(training)
# Promote up to three recurrent full-arity operations. No held-out tasks are examined.
selected=sorted((f for f,v in counts.items() if v>=3 and support(f,3)),key=lambda f:(-counts[f]*(train[f][0]-1),f))[:3]
macros=[(3,f,train[f][0]) for f in selected]
# Same-arity untrained library; match formula size when possible. Parity has no same-cost full-arity alternative.
control=[]
for _,f,c in macros:
    choices=[g for g in train if g not in selected and g not in [x[1] for x in control] and support(g,3) and train[g][0]==c and counts[g]==0]
    if not choices: choices=[g for g in train if g not in selected and g not in [x[1] for x in control] and support(g,3) and counts[g]==0]
    g=rng.choice(choices);control.append((3,g,train[g][0]))
vs=variables(4); mask=65535
# New targets drawn from the curriculum's compositional distribution; require all four inputs.
targets=set()
while len(targets)<60:
    inner=apply(rng.choice(family),rng.sample(vs,3),mask)
    args=rng.sample(vs,2)+[inner]; rng.shuffle(args)
    f=apply(rng.choice(family),args,mask)
    if support(f,4): targets.add(f)
other=set()
while len(other)<60:
    f=rng.randrange(65536)
    if f not in targets and support(f,4): other.add(f)
# Search whole libraries without target-dependent pruning, same candidate budget, 5 order seeds.
rows=[]; B=200_000
for seed in range(5):
    for label,ops in [('NAND only',[NAND]),('Learned library',[NAND]+macros),('Untrained library',[NAND]+control)]:
        found,checks,witness=enumerate_functions(4,ops,B,seed)
        # Independently evaluate witnesses one input assignment at a time.
        def scalar(f,i):
            if witness[f] is None: return (i>>(3-vs.index(f)))&1
            fn,args=witness[f]; j=0
            for a in args: j=2*j+scalar(a,i)
            return (fn>>j)&1
        for f in (targets|other)&found.keys():
            assert all(scalar(f,i)==((f>>i)&1) for i in range(16))
        for family_name,fs in [('Compositional',targets),('Uniform random',other)]:
            for f in sorted(fs):
                r=found.get(f);rows.append([seed,label,family_name,f,int(r is not None),r[1] if r else '',r[0] if r else '',checks,len(found)])
        print(seed,label,'visited',checks,'distinct',len(found),'compositional',len(targets&found.keys()),'random',len(other&found.keys()),flush=True)
with open(ROOT/'adaptive_mereological_logic.csv','w',newline='') as file:
    w=csv.writer(file); w.writerow(['seed','system','task_family','target_mask','solved','first_candidate','module_formula_size','total_candidates','distinct_functions']);w.writerows(rows)
print('training candidates',trainchecks,'learned',[(f,counts[f],c) for _,f,c in macros],'control',control)
for label in ['NAND only','Learned library','Untrained library']:
    for fam in ['Compositional','Uniform random']:
        rr=[r for r in rows if r[1]==label and r[2]==fam]; ss=[r for r in rr if r[4]]
        print(label,fam,len(ss),len(rr),'median discovery',statistics.median([r[5] for r in ss]) if ss else None,'median size',statistics.median([r[6] for r in ss]) if ss else None)

for label in ["NAND only","Learned library","Untrained library"]:
    rr=[r for r in rows if r[1]==label and r[2]=="Compositional"]
    print(label,"median budget-capped effort",statistics.median([r[5] if r[4] else B for r in rr]))
base={(r[0],r[3]):r[5] for r in rows if r[1]=="NAND only" and r[2]=="Compositional" and r[4]}
paired=[base[r[0],r[3]]/r[5] for r in rows if r[1]=="Learned library" and r[2]=="Compositional" and (r[0],r[3]) in base]
print("paired median speed ratio in candidate count",statistics.median(paired),"pairs",len(paired),"witness entries checked",sum(r[4] for r in rows)*16)
