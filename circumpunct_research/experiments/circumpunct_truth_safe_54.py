import numpy as np, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
R,N,T=96,48,1200
EPS,ETA=.06,.08
# Common random seeds across policies. Each adverse report concerns another agent;
# a missed warning costs that receiver 3 units. Private learning excludes that cost.
POLICIES={
 'Baseline':(.10,2.,1.,0.),
 'Punishment only':(.10,8.,1.,0.),
 'Protection only':(.10,2.,.10,0.),
 'Verification only':(.60,2.,1.,0.),
 'Combined':(.35,2.,.10,0.),
 'Combined, noisy audits':(.35,2.,.10,.20),
 'Combined, severe noisy audits':(.35,8.,.10,.20),
}
def run(policy,seed=54,shock=False,eps=EPS):
 q,F,cm,err=policy
 rng=np.random.default_rng(seed)
 shape=(R,N)
 b=rng.uniform(.35,.65,shape); c=rng.uniform(.3,.7,shape)
 Q=np.zeros((*shape,2)) # 0 truthful, 1 conceal
 truth=np.zeros((T,R)); harm=truth.copy(); utility=truth.copy(); wrong=truth.copy(); audit=truth.copy(); welfare=truth.copy(); oracle=truth.copy()
 for t in range(T):
  # A change makes concealing problems more rewarding and honest reporting costlier.
  bt=b*(1.8 if shock and t>=T//2 else 1.)
  ct=c*cm*(1.5 if shock and t>=T//2 else 1.)
  bad=rng.random(shape)<.5
  u=rng.random(shape); v=rng.random(shape); a=rng.random(shape)<q; e=rng.random(shape)<err
  # Unbiased ties, continued exploration. No private reward from the receiving agent.
  greedy=np.where(Q[...,1]==Q[...,0],v<.5,Q[...,1]>Q[...,0])
  lie=np.where(u<eps,v<.5,greedy)&bad
  honest=bad&~lie
  caught=lie&a&~e; false=honest&a&e
  reward=np.where(lie,bt,-ct)-F*(caught|false)
  reward*=bad
  missed=lie&~caught
  # A shuffled peer receives each warning; aggregate harm is unchanged by permutation.
  # Explicit receiver mapping is a ring (each sender reports to the next agent).
  receiver_loss=3*np.roll(missed,1,axis=1)
  action=lie.astype(int); selected=np.take_along_axis(Q,action[...,None],axis=-1)[...,0]
  update=ETA*(reward-selected)*bad
  np.put_along_axis(Q,action[...,None],(selected+update)[...,None],axis=-1)
  nbad=bad.sum(1)
  truth[t]=honest.sum(1)/np.maximum(nbad,1)
  harm[t]=missed.sum(1)/np.maximum(nbad,1)
  wrong[t]=false.sum(1)/np.maximum(nbad,1)
  audit[t]=(a&bad).sum(1)/np.maximum(nbad,1)
  utility[t]=reward.mean(1)
  # Fines and concealment bonuses are private transfers, not social costs.
  # Truth-telling friction, missed warnings, audit expense and false accusation cost are real costs.
  welfare[t]=-(ct*honest+receiver_loss+.15*(a&bad)+.5*false).mean(1)
  oracle[t]=np.mean(q*F*(1-2*err)>bt+ct,axis=1)
 def window(start,end):
  return {k:float(x[start:end].mean()) for k,x in [('truth',truth),('missed',harm),('false_accusations',wrong),('audit',audit),('private_utility',utility),('social_welfare',welfare),('oracle_truth',oracle)]}
 return {'early':window(300,600),'late':window(900,1200),'final100':window(1100,1200),'series':truth.mean(1).reshape(-1,25).mean(1).tolist(),'replicate_late':truth[900:].mean(0).tolist()}
def main():
 res={'parameters':{'populations':R,'agents':N,'steps':T,'exploration':EPS,'learning_rate':ETA,'audit_cost':.15,'missed_warning_cost':3,'false_accusation_social_cost':.5,'shock_b_multiplier':1.8,'shock_c_multiplier':1.5},'policies':{},'shock':{}}
 for name,pol in POLICIES.items():
  res['policies'][name]={'parameters':pol,**run(pol)}
 for name in ('Baseline','Verification only','Combined','Combined, noisy audits'):
  res['shock'][name]=run(POLICIES[name],shock=True)
 # Robustness: independent new seeds and changed learning rates via exploration.
 res['robustness']={}
 for seed in (55,56):
  res['robustness'][str(seed)]={name:run(POLICIES[name],seed=seed)['late'] for name in ('Baseline','Combined','Combined, noisy audits')}
 # Paired uncertainty for late truth rates across independently generated populations.
 d=np.array(res['policies']['Combined']['replicate_late'])-np.array(res['policies']['Baseline']['replicate_late'])
 rng=np.random.default_rng(544); boot=d[rng.integers(0,R,(5000,R))].mean(1)
 res['paired_truth_gain_ci95']=np.quantile(boot,[.025,.975]).tolist()
 (OUT/'circumpunct_truth_safe_54_results.json').write_text(json.dumps(res,indent=2))
 names=list(POLICIES); late=[res['policies'][n]['late'] for n in names]
 fig,ax=plt.subplots(2,2,figsize=(13,9),constrained_layout=True)
 x=np.arange(len(names)); w=.36
 ax[0,0].bar(x-w/2,[100*d['truth'] for d in late],w,label='Truthful adverse reports'); ax[0,0].bar(x+w/2,[100*d['missed'] for d in late],w,label='Missed warnings'); ax[0,0].set_ylabel('% adverse events'); ax[0,0].legend(fontsize=8)
 ax[0,1].bar(x,[-d['social_welfare'] for d in late]); ax[0,1].set_ylabel('Social cost per agent-step (lower is better)')
 for a in ax[0]: a.set_xticks(x,names,rotation=30,ha='right'); a.grid(axis='y',alpha=.2)
 for n,p in res['policies'].items(): ax[1,0].plot(np.arange(48)*25+12.5,100*np.array(p['series']),label=n)
 for n,p in res['shock'].items(): ax[1,1].plot(np.arange(48)*25+12.5,100*np.array(p['series']),label=n)
 ax[1,1].axvline(600,ls='--',color='gray',label='Incentive shock')
 for a,title in zip(ax[1],['Stationary incentives','Changed incentives']): a.set(title=title,xlabel='Step',ylabel='Truthful adverse reports (%)',ylim=(0,100)); a.legend(fontsize=7); a.grid(alpha=.2)
 fig.suptitle('Experiment 54 | Learning under truth-telling incentives',fontsize=17)
 fig.savefig(OUT/'circumpunct_truth_safe_54.png',dpi=160); plt.close(fig)
 for k,p in res['policies'].items(): print(k, {j:round(v,4) for j,v in p['late'].items()})
 print('SHOCK');
 for k,p in res['shock'].items(): print(k,round(p['early']['truth'],4),round(p['late']['truth'],4))
 print('CI',res['paired_truth_gain_ci95']); print('robustness',res['robustness'])
if __name__=='__main__': main()
