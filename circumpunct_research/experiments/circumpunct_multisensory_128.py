import numpy as np,json
from scipy.optimize import linear_sum_assignment
from pathlib import Path
K=8; T=2400; SHIFT=1200; AUDIT=8; TRAIN=2048
SEEDS=list(range(12801,12817)); CONDITIONS=['independent','duplicate','failed','shared']; POL=['single','naive','deduplicate','adaptive','calibrated']
def noisy(r,x,p):
 return np.where(r.random(x.shape)<p,x,(x+r.integers(1,K,size=x.shape))%K)
def metrics(t,p,c):
 ok=t==p; h=c>=.9
 return dict(accuracy=float(ok.mean()),confidence=float(c.mean()),brier=float(np.mean((c-ok)**2)),high_fraction=float(h.mean()),high_wrong=float((h&~ok).mean()),high_accuracy=float(ok[h].mean()) if h.any() else None)
def run(seed,condition):
 r=np.random.default_rng(seed); perm=np.stack([r.permutation(K) for _ in range(3)])
 x=r.integers(K,size=TRAIN); y=np.stack([perm[j,noisy(r,x,.8)] for j in range(3)],1); maps=[np.arange(K)]
 for j in (1,2):
  c=np.zeros((K,K)); np.add.at(c,(y[:,j],y[:,0]),1); a,b=linear_sum_assignment(-c); m=np.empty(K,int);m[a]=b;maps.append(m)
 maps=np.stack(maps); aligned=all(np.array_equal(maps[j,perm[j]],perm[0]) for j in range(3))
 x=r.integers(K,size=T); latent=x.copy()
 if condition=='shared': latent[SHIFT:]=noisy(r,x[SHIFT:],.65)
 raw=np.stack([noisy(r,latent,.8) for _ in range(3)],1)
 if condition=='duplicate': raw[SHIFT:,2]=raw[SHIFT:,1]
 if condition=='failed': raw[SHIFT:,2]=(x[SHIFT:]+1)%K
 obs=np.stack([maps[j,perm[j,raw[:,j]]] for j in range(3)],1); truth=perm[0,x]; ref=perm[0,noisy(r,x,.98)]
 pred=np.zeros((5,T),int); conf=np.zeros((5,T)); success=np.full(3,16.); count=20.; agree=0.; cs=np.zeros(4); cn=np.zeros(4); traces=[]; base=np.log(28.)
 for t,o in enumerate(obs):
  agree=.96*agree+.04*(o[1]==o[2]); keep=np.array([1.,1.,float(agree<.98)])
  rel=np.clip((success/count-.02/7)/(.98-.02/7),.125001,.99); weights=np.log(rel*7/(1-rel)); logits=np.stack([np.bincount(o,weights=w,minlength=K) for w in [np.full(3,base),base*keep,weights*keep]])
  p=np.exp(logits-logits.max(1,keepdims=True)); p/=p.sum(1,keepdims=True); idx=p.argmax(1); c=p.max(1); b=int(np.searchsorted([.5,.8,.95],c[2])); calibrated=(cs[b]+4*c[2])/(cn[b]+4); calibrated=np.clip((calibrated-.02/7)/(.98-.02/7),.125,1.)
  pred[:,t]=[o[0],*idx,idx[2]]; conf[:,t]=[.8,*c,calibrated]
  if t%AUDIT==0:
   success=.97*success+(o==ref[t]); count=.97*count+1; cs*=.985;cn*=.985;cs[b]+=idx[2]==ref[t];cn[b]+=1
  if t%200==0: traces.append(dict(t=t,reliability=rel.tolist(),duplicate_agreement=float(agree),confidence=conf[:,t].tolist()))
 ids=np.arange(T); late=(ids>=SHIFT+400)&(ids%AUDIT!=0); early=(ids>=400)&(ids<SHIFT)&(ids%AUDIT!=0)
 return dict(seed=seed,condition=condition,aligned=bool(aligned),pre={p:metrics(truth[early],pred[i,early],conf[i,early]) for i,p in enumerate(POL)},post={p:metrics(truth[late],pred[i,late],conf[i,late]) for i,p in enumerate(POL)},trace=traces)
def complementary(seed):
 r=np.random.default_rng(seed+1000); n=5000;x=r.integers(2,size=(n,3)); pairs=[(0,1),(1,2),(0,2)]; y=[x[:,list(p)]^(r.random((n,2))<.15) for p in pairs]; states=(np.arange(8)[:,None]>>np.arange(3))&1; out={}
 for name,channels in [('one',[0]),('two',[0,1]),('three',[0,1,2]),('duplicate',[0,0,0])]:
  l=np.zeros((n,8))
  for j in channels: l+=np.where(y[j][:,None,:]==states[:,list(pairs[j])][None,:,:],np.log(.85),np.log(.15)).sum(2)
  p=np.exp(l-l.max(1,keepdims=True));p/=p.sum(1,keepdims=True);idx=p.argmax(1);m=metrics(x@np.array([1,2,4]),idx,p.max(1));m['bit_accuracy']=float((states[idx]==x).mean());out[name]=m
 return out
def agg(rows):
 return {k:float(np.mean([r[k] for r in rows if r[k] is not None])) if any(r[k] is not None for r in rows) else None for k in rows[0]}
if __name__=='__main__':
 rows=[];comp=[]
 for s in SEEDS:
  for c in CONDITIONS: rows.append(run(s,c))
  comp.append(complementary(s));print('completed',s,flush=True)
 summary={g:{c:{p:agg([r['post'][p] for r in rows if r['condition']==c and r['seed'] in ss]) for p in POL} for c in CONDITIONS} for g,ss in [('all',SEEDS),('primary',SEEDS[:12]),('replication',SEEDS[12:])]}
 result=dict(config=dict(seeds=SEEDS,T=T,train=TRAIN,shift=SHIFT,audit_period=AUDIT),alignment=sum(r['aligned'] for r in rows),summary=summary,complementary={p:agg([r[p] for r in comp]) for p in comp[0]},runs=rows)
 Path(__file__).with_name('circumpunct_multisensory_128_results.json').write_text(json.dumps(result,indent=2)); print('alignment',result['alignment']);print(json.dumps(summary['all'],indent=1)); print('complementary',result['complementary'])
