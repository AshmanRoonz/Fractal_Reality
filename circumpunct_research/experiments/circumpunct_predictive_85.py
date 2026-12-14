"""Experiment 85. Synthetic predictive control using experiment 76 memory bank."""
import numpy as np,json
from pathlib import Path
from circumpunct_fractal_memory_76 import Bank,make_patterns
OUT=Path(__file__).resolve().parent; T=800
MODES=['reactive','frozen','naive','provenance','oracle']; periods={'before':(250,400),'early':(400,460),'recovery':(460,519),'fault':(520,619),'late':(700,800)}
def world(seed):
 r=np.random.default_rng(seed);p=make_patterns(r,8);bank=Bank(4)
 for _ in range(5):
  for j in r.permutation(8):bank.learn(p[j])
 ids=r.integers(0,8,T);mask=np.zeros((T,64),bool)
 for m in mask:m[r.choice(64,16,False)]=True
 cue=p[ids]*mask;cue[r.random(cue.shape)<.1]*=-1
 _,slot=bank.recall(cue);full=bank.choose(p)
 mapping=np.array([np.bincount((np.arange(8)//2)[full==j],minlength=4).argmax() if np.any(full==j) else -1 for j in range(4)])
 b=r.uniform(.28,.48,4)*r.choice([-1,1],4);d=r.uniform(.08,.20,4)*r.choice([-1,1],4)
 return ids//2,slot,b,d,r.normal(0,.055,T),r.normal(0,.045,(T+1,3)),r.random(T),r.integers(0,3,T),float(np.mean(mapping[slot]==ids//2))
def run(w,mode,common):
 ids,slots,b,d,noise,sensors,explore,random_action,_=w
 theta=np.zeros((4,2));theta[:,0]=.25;P=np.tile(np.eye(2)*8,(4,1,1));x=0.;rows=[];actions=np.array([-1.,0.,1.])
 def sense(x,t):
  y=x+sensors[t].copy()
  if 520<=t<620:
   y[0]+=.85
   if common:y[1:]+=.85
  return (float(y[0]) if mode=='naive' else float(np.median(y))),float(np.ptp(y)>.35)
 obs,_=sense(x,0)
 for t in range(T):
  k=ids[t];s=slots[t];sign=1 if t<400 else -1;gain=sign*b[k];drift=sign*d[k]
  pars=np.array([gain,drift]) if mode=='oracle' else np.array([.35,0]) if mode=='reactive' else theta[s].copy()
  preds=.85*(x if mode=='oracle' else obs)+pars[0]*actions+pars[1];i=int(np.argmin(preds**2+.015*actions**2))
  if mode!='oracle' and explore[t]<.12:i=random_action[t]
  a=actions[i];pred=preds[i];nxt=.85*x+gain*a+drift+noise[t];obs2,disagree=sense(nxt,t+1);err=obs2-pred
  if mode in ['naive','provenance'] or (mode=='frozen' and t<400):
   phi=np.array([a,1.]);mat=P[s];lam=.94;g=mat@phi/(lam+phi@mat@phi);theta[s]+=g*err;P[s]=(mat-np.outer(g,phi)@mat)/lam
  rows.append([t,nxt,pred,err,disagree,a,pars[0],gain,obs2]);x=nxt;obs=obs2
 ar=np.array(rows);out={}
 for name,(lo,hi) in periods.items():
  q=ar[lo:hi];out[name]=dict(body=float(np.sqrt(np.mean(q[:,1]**2))),prediction=float(np.sqrt(np.mean((q[:,2]-q[:,1])**2))),large_error=float(np.mean(abs(q[:,3])>.30)),disagreement=float(q[:,4].mean()),gain_sign=float(np.mean(np.sign(q[:,6])==np.sign(q[:,7]))))
 return out,ar

def mean(rows):
 return {k:mean([r[k] for r in rows]) for k in rows[0]} if isinstance(rows[0],dict) else float(np.mean(rows))
def main():
 out={};trace={}
 for split,seeds in [('primary',range(32)),('replication',range(1000,1016))]:
  ws=[world(s) for s in seeds];out[split]={'recognition':float(np.mean([w[-1] for w in ws]))}
  for common in [False,True]:
   key='common' if common else 'duplicated';out[split][key]={}
   for m in MODES:
    pairs=[run(w,m,common) for w in ws];out[split][key][m]=mean([p[0] for p in pairs]);
    if split=='primary':trace[key+'_'+m]=pairs[0][1].tolist()
 out['settings']={'steps':T,'primary_seeds':32,'replication_seeds':16,'change':400,'fault_sensor_samples':[520,619],'exploration':.12,'forgetting':.94,'notes':'Naive uses median of three copies of first sensor and one each of two others (equal to first sensor). Provenance median of three roots; disagreement diagnostic only, not a learning gate. Oracle observes true state and parameters and does not explore. Others share exploratory choices. Frozen learns until 400. Known passive decay, no temporal coupling learning. Metrics mean per-seed RMS.'}
 (OUT/'circumpunct_predictive_85_results.json').write_text(json.dumps(out,indent=2));(OUT/'circumpunct_predictive_85_trace.json').write_text(json.dumps({'columns':['t','true_next','prediction','observed_residual','disagreement','action','estimated_gain','true_gain','observed_next'],'data':trace}))
 for split in ['primary','replication']:
  print(split,'recognition',out[split]['recognition'])
  for key in ['duplicated','common']:
   print(key)
   for m,z in out[split][key].items():print(m,'body',*[round(z[k]['body'],3) for k in periods],'pred',*[round(z[k]['prediction'],3) for k in periods],'disagreement',z['fault']['disagreement'],'large',*[round(z[k]['large_error'],3) for k in ['before','early','fault']])
 import matplotlib.pyplot as plt
 fig,ax=plt.subplots(2,2,figsize=(12,8),layout='constrained');x=np.arange(len(MODES));d=out['primary']['duplicated'];c=out['primary']['common']
 for a,metric in zip(ax[0],['body','prediction']):
  for j,p in enumerate(['before','early','recovery','late']):a.bar(x+(j-1.5)*.19,[d[m][p][metric] for m in MODES],.19,label=p)
  a.set_title(metric+' RMS across change');a.legend()
 for j,v in enumerate([d,c]):ax[1,0].bar(x+(j-.5)*.35,[v[m]['fault']['body'] for m in MODES],.35,label=['Duplicated','Common'][j])
 ax[1,0].set_title('Bodily deviation during sensor fault');ax[1,0].legend()
 for k,v in [('Duplicated',d),('Common',c)]:ax[1,1].plot(list(periods),[v['provenance'][p]['disagreement'] for p in periods],marker='o',label=k)
 ax[1,1].set_title('Independent-source disagreement');ax[1,1].legend();ax[1,1].set_ylim(-.03,1.03)
 for a in ax.flat[:3]:a.set_xticks(x,MODES,rotation=20,ha='right')
 for a in ax.flat:a.grid(axis='y',alpha=.2)
 fig.suptitle('Experiment 85 | Predictive control (32 primary seeds)');fig.savefig(OUT/'circumpunct_predictive_85.png',dpi=150);plt.close(fig)
if __name__=='__main__':main()
