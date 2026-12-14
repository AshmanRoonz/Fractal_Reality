import numpy as np, json, math, collections as C, pathlib
P=pathlib.Path(__file__).parent

def entropy(c):
 n=sum(c.values());return -sum(v/n*math.log2(v/n) for v in c.values()) if n else 0

def discover(x,v,policy):
 freq=C.Counter(x); n=len(x); cand=[]
 for L in range(2,8):
  ct=C.Counter(tuple(x[i:i+L]) for i in range(n-L+1));vc=C.Counter(tuple(v[i:i+L]) for i in range(len(v)-L+1))
  keep={k:c for k,c in ct.items() if c>=12 and vc[k]>=5 and vc[k]*(L-1)>L+1 and math.log2(c/n)-sum(math.log2(freq[t]/n) for t in k)>=2.5}
  left=C.defaultdict(C.Counter);right=C.defaultdict(C.Counter)
  for i in range(n-L+1):
   k=tuple(x[i:i+L])
   if k in keep:
    if i:left[k][x[i-1]]+=1
    if i+L<n:right[k][x[i+L]]+=1
  for k,c in keep.items():
   h=min(entropy(left[k]),entropy(right[k]))
   if policy=='context' and h<1.15:continue
   cand.append(((c*(L-1)-L-1)*(min(h,3)/3 if policy=='context' else 1),k,c,h))
 if policy=='context':
  lookup={k:c for _,k,c,_ in cand}; dominated=set()
  for _,k,c,_ in cand:
   for L in range(2,len(k)):
    for i in range(len(k)-L+1):
     a=k[i:i+L]
     if a in lookup and c>=.8*lookup[a]:dominated.add(a)
  cand=[z for z in cand if z[1] not in dominated]
 return sorted(cand,reverse=True)

def parse(x,rules):
 by=C.defaultdict(list)
 for k,j in rules.items():by[k[0]].append((k,j))
 n=len(x);dp=np.zeros(n+1);pick=[None]*n
 for i in range(n-1,-1,-1):
  dp[i]=dp[i+1]
  for k,j in by.get(x[i],[]):
   L=len(k)
   if tuple(x[i:i+L])==k and L-1+dp[i+L]>dp[i]+1e-9:dp[i]=L-1+dp[i+L];pick[i]=(L,j)
 out=[];i=0
 while i<n:
  if pick[i]:L,j=pick[i];out.append(j);i+=L
  else:out.append(x[i]);i+=1
 return out

def expand(j,defs):return (j,) if j not in defs else tuple(t for c in defs[j] for t in expand(c,defs))
def apply(x,layers):
 for rules in layers:x=parse(x,rules)
 return x

def generate(seed,variable):
 rng=np.random.default_rng(seed);vocab=[]
 for lev in range(3):
  pool=list(range(16 if lev==0 else len(vocab[-1])));count=[8,6,5][lev];lo,hi=[(3,7),(2,5),(2,5)][lev];L=int(rng.integers(lo,hi));vs=[]
  while len(vs)<count:
   l=int(rng.integers(lo,hi)) if variable else L;k=tuple(map(int,rng.choice(pool,l,replace=False)))
   if k not in vs and not any(tuple(q[i:i+len(k)])==k for q in vs for i in range(len(q)-len(k)+1)) and not any(tuple(k[i:i+len(q)])==q for q in vs for i in range(len(k)-len(q)+1)):vs.append(k)
  vocab.append(vs)
 def ex(lev,k):return vocab[lev][k] if lev==0 else tuple(t for c in vocab[lev][k] for t in ex(lev-1,c))
 actual=[{ex(l,k) for k in range(len(vocab[l]))} for l in range(3)]
 def stream(lev,N):return [t for k in rng.integers(0,len(vocab[lev]),N) for t in ex(lev,k)]
 batches=[]
 for lev in [-1,0,1,2,-1]:
  if lev==-1:b=[rng.integers(0,16,n).tolist() for n in [2400,800,800]]
  else:b=[stream(lev,n) for n in [360,120,120]]
  batches.append((lev,b))
 return batches,actual

def run(seed,variable,policy,exposure):
 batches,actual=generate(seed,variable);layers=[];defs={};nextid=16;rows=[]
 if exposure=='nested':
  top=batches[3][1]
  for idx in [1,2]:
   _,old=batches[idx];batches[idx]=(idx-1,[z[:len(o)] if len(z)>=len(o) else (z*((len(o)//len(z))+1))[:len(o)] for z,o in zip(top,old)])
 for stage,(lev,(tr,va,te)) in enumerate(batches):
  before=len(defs);raw_n=len(te);new=[];x=apply(tr,layers);v=apply(va,layers)
  for _ in range(3):
   cand=discover(x,v,policy);rules={}
   for score,k,c,h in cand[:24]:
    trial={**rules,k:nextid+len(rules)}
    if len(parse(v,rules))-len(parse(v,trial))>len(k)+1:rules=trial
    if len(rules)>=12:break
   if not rules:break
   nv=parse(v,rules);nx=parse(x,rules)
   if (len(v)-len(nv)-sum(len(k)+1 for k in rules))/len(v)<.025:break
   for k,j in rules.items():defs[j]=k;new.append(j)
   layers.append(rules);nextid+=len(rules);x,v=nx,nv
  pred=apply(te,layers);reconstructed=[t for j in pred for t in expand(j,defs)];assert reconstructed==te
  found={expand(j,defs) for j in defs};true=set().union(*actual);recall=[len(found&a)/len(a) for a in actual]
  rows.append(dict(stage=stage,lev=lev,raw=raw_n,train=len(tr),validation=len(va),active=len(pred),ratio=len(pred)/raw_n,rules=len(defs),new=len(defs)-before,precision=len(found&true)/max(1,len(found)),recall=recall,storage=sum(len(k)+1 for k in defs.values()),exact=True,example=[list(expand(j,defs)) for j in new[:3]] if seed==12301 else []))
 # Revisit first-level test stream with all learned rules and check retrieval of original dictionary types.
 te=batches[1][1][2];pred=apply(te,layers);assert [t for j in pred for t in expand(j,defs)]==te
 return dict(seed=seed,variable=variable,policy=policy,exposure=exposure,stages=rows,revisit_ratio=len(pred)/len(te),definitions={str(j):list(k) for j,k in defs.items()} if seed==12301 else None)

def main():
 import sys
 rows=[];a=int(sys.argv[1]) if len(sys.argv)>1 else 12301;b=int(sys.argv[2]) if len(sys.argv)>2 else 12313
 out=P/f'circumpunct_metabolism_123_{a}_{b}.json'
 for seed in range(a,b):
  for variable in [False,True]:
   for policy,exposure in [('context','staged'),('compression','staged'),('context','nested')]:rows.append(run(seed,variable,policy,exposure))
  out.write_text(json.dumps(rows,indent=2));print(seed,[(r['variable'],r['policy'],r['exposure'],r['stages'][3]['recall'],r['stages'][3]['rules']) for r in rows[-6:]],flush=True)
if __name__=='__main__':main()
