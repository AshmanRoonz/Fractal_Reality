"""Experiment 23. Wave-field closed-loop recovery. Requires earlier modules 12,14,15,18."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import json
import numpy as np
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from circumpunct_memory_test import prepare,base_step,N,DT,GAIN,corr
from circumpunct_attention_test import smooth,TAUS,WEIGHTS
OUT=Path(__file__).parent
TRAIN=list(range(310,318));TEST=list(range(410,418));G=np.array([0.,.5,1.,2.,4.]);H=20;D=5;COST=.01
MODES=['passive','fixed_0.5','fixed_1','fixed_2','fixed_4','random','reactive','learned','oracle']
def clone(s):return [x.copy() for x in s]
def shock(s,lesion):
 p,d=lesion;s[0]*=np.sqrt(1-d)*np.exp(1j*p);s[0]/=np.sqrt(np.mean(abs(s[0])**2));s[1][:,d>.15]=0;s[2][:,d>.15]=0
def setup(seed):
 q,w,b,m,ref=prepare(seed);ref=smooth(ref);rng=np.random.default_rng(seed+23000);c=rng.integers(N,size=2);x,y=np.indices((N,N))
 def bump(c):return np.exp(-(np.minimum(abs(x-c[0]),N-abs(x-c[0]))**2+np.minimum(abs(y-c[1]),N-abs(y-c[1]))**2)/18.)
 cue=bump(c);cue2=bump((c+[N//2,N//3])%N);kind='single' if seed in TRAIN else ['single','double','persistent'][(seed-TEST[0])%3]
 def lesion(cue):return ((cue>.35)*rng.uniform(-np.pi,np.pi,(N,N)),cue*rng.uniform(.3,.9))
 s=[q,w,b,np.repeat(m[None],3,axis=0)];shock(s,lesion(cue));return s,ref,kind,lesion(cue2),cue2
def error(q,ref):return float(np.mean((smooth(abs(q)**2)-ref)**2)/(ref.var()+1e-12))
def feat(s,ref):
 q,w,b,m=s;r=smooth(abs(q)**2);e=ref-r;v=np.zeros_like(r)
 for ax in (0,1):
  j=(1-b[ax])*np.imag(q.conj()*np.roll(q,-1,axis=ax));v+=np.roll(j,1,axis=ax)-j
 return [error(q,ref),corr(r,ref),float(r.std()),float(ref.std()),float(np.mean(abs(e))),float(np.mean(e*smooth(v))),float(np.mean(v*v)),float(np.mean(abs(w))),float(b.mean()),corr(smooth(m[2]),ref)]
def evolve(s,ref,g,k,kind,cue):
 q,w,b,m=clone(s);errs=[];effort=0.;norm=0.
 for t in range(H):
  r=abs(q)**2;m+=(1-np.exp(-DT/TAUS))*(r-m);eff=(WEIGHTS*m).sum(0)
  a=g*np.clip(ref-smooth(r),-2.,2.);a-=a.mean();effort+=float(np.mean(a*a))/H
  u=.8*cue if kind=='persistent' and 2<=k<=4 else 0.
  q*=np.exp(1j*DT*(GAIN*(eff-eff.mean())+a-u));q=base_step(q,w,b,k*H+t)
  norm=max(norm,abs(np.mean(abs(q)**2)-1))
  if t>=H-5:errs.append(error(q,ref))
 return [q,w,b,m],float(np.mean(errs)),effort,norm
def collect(seed):
 s,ref,kind,lesion,cue=setup(seed);rng=np.random.default_rng(seed+331);rows=[]
 for k in range(D):
  f=feat(s,ref);opts=[evolve(s,ref,g,k,kind,cue) for g in G];rows.append(dict(seed=seed,k=k,x=f,errors=[o[1] for o in opts],effort=[o[2] for o in opts]));s=opts[rng.integers(len(G))][0]
 return rows
def test(args):
 seed,sc,model=args;s0,ref,kind,lesion,cue=setup(seed);rows=[];rng=np.random.default_rng(seed+771);random=rng.integers(len(G),size=D)
 for mode in MODES:
  s=clone(s0);hist=[]
  for k in range(D):
   if k==2 and kind=='double':shock(s,lesion)
   f=feat(s,ref);pred=model.predict(sc.transform([f]))[0];pe=pred[:5]+f[0];pc=np.maximum(pred[5:],0.)
   if mode=='oracle':
    opts=[evolve(s,ref,g,k,kind,cue) for g in G];j=int(np.argmin([o[1]+COST*o[2] for o in opts]));o=opts[j]
   else:
    j={'passive':0,'fixed_0.5':1,'fixed_1':2,'fixed_2':3,'fixed_4':4,'random':int(random[k]),'reactive':int(np.argmin(abs(G-np.clip(2*np.sqrt(f[0]),0,4)))),'learned':int(np.argmin(pe+COST*pc))}[mode];o=evolve(s,ref,G[j],k,kind,cue)
   s=o[0];hist.append(dict(k=k,start_error=f[0],error=o[1],effort=o[2],norm_error=o[3],gain=float(G[j]),corr=corr(smooth(abs(s[0])**2),ref),predicted_error=float(pe[j]),predicted_effort=float(pc[j])))
  rows.append(dict(seed=seed,kind=kind,mode=mode,history=hist))
 return rows
def main():
 with ProcessPoolExecutor(max_workers=4) as pool:
  train=[r for rr in pool.map(collect,TRAIN) for r in rr];print('train complete',len(train),flush=True)
  x=np.array([r['x'] for r in train]);y=np.array([np.r_[np.array(r['errors'])-r['x'][0],r['effort']] for r in train]);sc=StandardScaler().fit(x);model=Ridge(alpha=5.).fit(sc.transform(x),y)
  rows=[]
  for rr in pool.map(test,[(s,sc,model) for s in TEST]):rows+=rr;print('test',rr[0]['seed'],flush=True)
 summary={}
 for mode in MODES:
  rs=[r for r in rows if r['mode']==mode];h=[r['history'] for r in rs];summary[mode]=dict(mean_error=float(np.mean([[v['error'] for v in a] for a in h])),final_error=float(np.mean([a[-1]['error'] for a in h])),mean_effort=float(np.mean([[v['effort'] for v in a] for a in h])),final_corr=float(np.mean([a[-1]['corr'] for a in h])),score=float(np.mean([[v['error']+COST*v['effort'] for v in a] for a in h])),mean_gain=[float(np.mean([a[k]['gain'] for a in h])) for k in range(D)],per_seed_score=[float(np.mean([v['error']+COST*v['effort'] for v in a])) for a in h],by_kind={kind:float(np.mean([[v['error'] for v in r['history']] for r in rs if r['kind']==kind])) for kind in ['single','double','persistent']})
 data=dict(params=dict(N=N,dt=DT,steps_per_decision=H,decisions=D,gains=G.tolist(),cost=COST,train_seeds=TRAIN,test_seeds=TEST),summary=summary,max_norm_error=max(v['norm_error'] for r in rows for v in r['history']),train=train,runs=rows)
 (OUT/'circumpunct_agency_results.json').write_text(json.dumps(data,indent=2));print(json.dumps(summary,indent=2),flush=True);print('norm',data['max_norm_error'])
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 fig,ax=plt.subplots(1,2,figsize=(12,4.5),constrained_layout=True)
 for mode in ['passive','fixed_1','fixed_2','fixed_4','reactive','learned','oracle']:
  rs=[r for r in rows if r['mode']==mode];ax[0].plot(range(1,D+1),np.mean([[v['error'] for v in r['history']] for r in rs],axis=0),'-o',label=mode);ax[1].scatter(summary[mode]['mean_effort'],summary[mode]['mean_error'],label=mode)
 ax[0].set(xlabel='Decision interval',ylabel='Normalized pattern error',title='Recovery after disturbances');ax[0].legend(fontsize=8);ax[1].set(xlabel='Mean squared control potential',ylabel='Mean normalized pattern error',title='Control effort versus recovery');ax[1].legend(fontsize=8);fig.savefig(OUT/'circumpunct_agency_test.png',dpi=160)
if __name__=='__main__':main()
