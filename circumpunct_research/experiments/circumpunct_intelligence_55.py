import numpy as np, json
from pathlib import Path
from scipy.special import expit, logit
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=Path(__file__).parent
N,T,B=256,600,3
GROUP=np.array([0,0,0,1,2,3,4])
FIRST=np.array([.92,.80,.65,.58,.86]); SECOND=np.array([.20,.80,.90,.70,.54])
HAZARD=.08; DELAY=6; ETA=.12; EXPLORE=.18; THRESHOLD=.80
POLICIES={
 'Fixed naive':(False,False,False,False),
 'Fixed calibrated':(True,False,False,True),
 'Adaptive no provenance':(False,True,True,True),
 'Adaptive no exploration':(True,True,False,True),
 'Circumpunct':(True,True,True,True),
 'Oracle reliability':(True,False,False,True),
}

def environment(seed,mode):
 rng=np.random.default_rng(seed)
 truth=np.logical_xor.accumulate(rng.random((T,N))<HAZARD,axis=0)^rng.integers(0,2,N).astype(bool)
 p=np.tile(FIRST,(T,1))
 if mode!='Stable': p[T//2:]=SECOND
 observations=np.where(rng.random((T,N,5))<p[:,None,:],truth[:,:,None],~truth[:,:,None])[:,:,GROUP]
 audit=rng.random((T,N))<(.04 if mode=='Sparse verification' else .25)
 return truth,observations,audit,p,rng.random((T,N)),rng.random((T,N,7))

def simulate(env,name,record=False):
 truth,obs,audit,p,explore,random=env
 provenance,adaptive,exploration,calibrated=POLICIES[name]
 groups=GROUP if provenance else np.arange(7)
 G=5 if provenance else 7
 initial=FIRST if provenance else FIRST[GROUP]
 rel=np.tile(initial if calibrated else np.full(G,.8),(N,1))
 posterior=np.full(N,.5); rows=np.arange(N)
 chosen=np.zeros((T,N,G),bool); reported=np.zeros((T,N,G),bool)
 probs=np.zeros((T,N)); actions=np.zeros((T,N),int); logs=[]
 for t in range(T):
  # Independent audit for a past fact. A duplicate source is updated once when provenance is known.
  if t>=DELAY and adaptive:
   k=t-DELAY; mask=chosen[k]&audit[k,:,None]
   correct=reported[k]==truth[k,:,None]
   rel=np.where(mask,rel+ETA*(correct-rel),rel)
   rel=np.clip(rel,.025,.975)
  if t>=DELAY and record and audit[t-DELAY,0]:
   k=t-DELAY; logs.append({'fact_time':k,'verification_time':t,'original_probability':float(probs[k,0]),'verified_fact':int(truth[k,0]),'corrected_probability':float(truth[k,0]),'reliability_after_audit':rel[0].tolist()})
  effective=np.tile(p[t],(N,1)) if name=='Oracle reliability' else rel
  chan_rel=effective[:,groups]
  score=np.abs(logit(chan_rel))+1e-5*random[t]
  if name=='Fixed naive': score=np.tile(np.arange(7,0,-1),(N,1)).astype(float)
  available=np.ones((N,7),bool); evidence=np.zeros(N)
  for j in range(B):
   rank=score.copy()
   if j==0 and exploration: rank=np.where((explore[t]<EXPLORE)[:,None],random[t],rank)
   idx=np.argmax(np.where(available,rank,-np.inf),axis=1)
   g=groups[idx]; val=obs[t,rows,idx]
   chosen[t,rows,g]=True; reported[t,rows,g]=val
   evidence+=(2*val.astype(float)-1)*logit(effective[rows,g])
   available &= groups[None,:]!=g[:,None]
  prior=HAZARD+(1-2*HAZARD)*posterior
  posterior=expit(logit(prior)+evidence)
  probs[t]=posterior
  actions[t]=np.where(posterior>=THRESHOLD,1,np.where(posterior<=1-THRESHOLD,0,-1))
 def metrics(start,end):
  y=truth[start:end]; pr=probs[start:end]; a=actions[start:end]; yes=a>=0; wrong=yes&(a!=y)
  cost=wrong.astype(float)+.2*(~yes)
  # equal-weight per trajectory values, paired comparisons possible
  return {'accuracy':float(np.mean((pr>=.5)==y)), 'brier':float(np.mean((pr-y)**2)), 'coverage':float(yes.mean()), 'confident_error_rate':float(wrong.sum()/max(yes.sum(),1)), 'cost':float(cost.mean()),'cost_per_trial':cost.mean(axis=0).tolist()}
 return {'overall':metrics(0,T),'pre':metrics(200,300),'shock':metrics(300,350),'late':metrics(500,600),'windows':[metrics(i,i+25)['cost'] for i in range(0,T,25)],'audit_log':logs,'final_reliability_mean':rel.mean(0).tolist()}

def run():
 results={}; seeds={'Stable':551,'Reversal':552,'Sparse verification':553}
 for mode,seed in seeds.items():
  env=environment(seed,mode); results[mode]={}
  for name in POLICIES:
   results[mode][name]=simulate(env,name,mode=='Reversal' and name=='Circumpunct')
  print(mode, {k: [round(v['overall']['cost'],4),round(v['late']['cost'],4),round(v['overall']['accuracy'],4)] for k,v in results[mode].items()},flush=True)
 # Paired bootstrap of main comparison over independent trajectories
 rng=np.random.default_rng(5555); r=results['Reversal']; d=np.array(r['Fixed calibrated']['late']['cost_per_trial'])-np.array(r['Circumpunct']['late']['cost_per_trial'])
 boot=d[rng.integers(0,N,(10000,N))].mean(1)
 ci=np.quantile(boot,[.025,.975]).tolist()
 # Duplication invariance, fixed probability estimates and same independent observations.
 prior=.5; reliability=.92; one=expit(logit(prior)+logit(reliability)); triple=expit(logit(prior)+3*logit(reliability))
 # explicit out-of-sample second seed
 extra={name:simulate(environment(1552,'Reversal'),name)['late']['cost'] for name in ['Fixed calibrated','Circumpunct','Adaptive no provenance']}
 out={'settings':{'trials':N,'steps':T,'budget':B,'audit_delay':DELAY,'audit_probability':.25,'sparse_probability':.04,'hazard':HAZARD,'learning_rate':ETA,'exploration':EXPLORE,'threshold':THRESHOLD,'source_groups':GROUP.tolist(),'initial_reliability':FIRST.tolist(),'changed_reliability':SECOND.tolist(),'seeds':seeds},'results':results,'paired_late_cost_improvement':float(d.mean()),'paired_95_bootstrap_ci':ci,'duplicate_test':{'one_or_deduplicated':float(one),'naive_triple':float(triple)},'replication_late_cost':extra}
 (OUT/'circumpunct_intelligence_55_results.json').write_text(json.dumps(out,indent=2))
 print('CI',ci,'extra',extra,'dup',one,triple,flush=True)
 fig,ax=plt.subplots(1,2,figsize=(12,4.7),layout='constrained')
 for name in POLICIES:
  ax[0].plot(np.arange(12.5,T,25),r[name]['windows'],label=name,linewidth=2 if name=='Circumpunct' else 1.2)
 ax[0].axvline(300,color='gray',linestyle='--');ax[0].set(title='Changing reliability: decision cost',xlabel='Step',ylabel='Mean loss (lower is better)');ax[0].legend(fontsize=8)
 names=list(POLICIES); x=np.arange(len(names));
 for i,mode in enumerate(seeds):
  ax[1].bar(x+(i-1)*.25,[results[mode][name]['late']['cost'] for name in names],.25,label=mode)
 ax[1].set_xticks(x,names,rotation=30,ha='right');ax[1].set(title='Final 100 steps',ylabel='Mean loss');ax[1].legend(fontsize=8)
 fig.suptitle('Experiment 55 | Evidence, provenance and correction')
 fig.savefig(OUT/'circumpunct_intelligence_55.png',dpi=170)

if __name__=='__main__':run()
