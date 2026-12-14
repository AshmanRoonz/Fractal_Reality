import numpy as np,json
from pathlib import Path
from circumpunct_fractal_memory_76 import Bank,hadamard
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parent
T=500; CHANGE=250; M=12; A=3
METHODS=['random_goal','fixed_goal','urgent','random_query','adaptive','stale','oracle']
def world(seed):
 r=np.random.default_rng(seed);patterns=hadamard(64)[r.choice(64,M,False)][:,r.permutation(64)]*r.choice([-1,1],64);bank=Bank(M)
 for _ in range(3):
  for i in r.permutation(M):bank.learn(patterns[i])
 slots=bank.choose(patterns);assert len(set(slots))==M
 ids=4*np.arange(3)+r.integers(4,size=(T,3));cues=patterns[ids].copy();mask=np.zeros(cues.shape,bool)
 for row in mask.reshape(-1,64):row[r.choice(64,16,False)]=True
 cues*=mask;cues[r.random(cues.shape)<.07]*=-1;routes=bank.choose(cues.reshape(-1,64)).reshape(T,3)
 a0=r.integers(A,size=M);a1=(a0+r.integers(1,A,size=M))%A;truth=np.tile(a0,(T,1));truth[CHANGE:]=a1
 prior=np.full((M,A),.05);prior[slots,a0]=.9
 load=r.uniform(.035,.075,(T,3))+(r.random((T,3))<.075)*r.uniform(.12,.45,(T,3))
 return dict(ids=ids,routes=routes,truth=truth,prior=prior,load=load,noise=r.random(T),wrong=r.integers(1,A,T),random_need=r.integers(3,size=T),random_q=r.random(T),cue_accuracy=float(np.mean(routes==slots[ids])))
def run(w,mode,error=.05,change=True):
 need=np.full(3,.25);belief=w['prior'].copy();trace=[]
 for t in range(T):
  need+=w['load'][t];route=w['routes'][t];true=w['truth'][t if change else 0,w['ids'][t]]
  if mode not in ('stale','oracle'):belief=.998*belief+.002/A
  confidence=belief[route].max(1);uncertainty=1-confidence;n=int(need.argmax());q=False
  if mode=='random_goal':n=int(w['random_need'][t])
  elif mode=='fixed_goal':n=t%3
  if mode=='adaptive':
   j=int((uncertainty*(.3+need)).argmax())
   if uncertainty[j]>.30 and (need.max()<1.25 or (j==n and confidence[j]<.58)):q=True;n=j
  elif mode=='random_query':q=bool(w['random_q'][t]<.10)
  s=route[n];a=int(belief[s].argmax()) if mode!='oracle' else int(true[n]);success=False
  if q:
   ans=int(true[n]);ans=(ans+int(w['wrong'][t]))%A if w['noise'][t]<error else ans
   like=np.full(A,error/(A-1));like[ans]=1-error
  else:
   success=a==true[n];need[n]=max(0,need[n]-(.52 if success else -.06));observed=success ^ bool(w['noise'][t]<error)
   like=np.full(A,error if observed else 1-error);like[a]=1-error if observed else error
  if mode not in ('stale','oracle'):
   posterior=belief[s]*like;belief[s]=posterior/posterior.sum()
  trace.append([np.mean(need**2),need.max()>1,need.mean(),q,success])
 a=np.array(trace);out={}
 for name,z in [('before',a[:CHANGE]),('shock',a[CHANGE:CHANGE+60]),('after',a[CHANGE:]),('late',a[-100:]),('all',a)]:
  out[name]={'rms':float(np.sqrt(z[:,0].mean())),'outside':float(z[:,1].mean()),'mean_need':float(z[:,2].mean()),'queries':int(z[:,3].sum()),'action_accuracy':float(z[:,4].sum()/max(1,len(z)-z[:,3].sum()))}
 return out,a
def avg(rows):
 if isinstance(rows[0],dict):return {k:avg([r[k] for r in rows]) for k in rows[0]}
 return float(np.mean(rows))
def main():
 seeds=list(range(16))+list(range(100,108));result={};curves={};worlds=[world(s) for s in seeds]
 for error,change,label in [(.05,True,'change'),(.15,True,'noisier'),(.05,False,'stationary')]:
  rows=[];traces=[]
  for w in worlds:
   rr={};tt={}
   for m in METHODS:rr[m],tt[m]=run(w,m,error,change)
   rows.append(rr);traces.append(tt)
  result[label]={'primary':avg(rows[:16]),'replication':avg(rows[16:]),'routing_accuracy':float(np.mean([w['cue_accuracy'] for w in worlds])),'per_seed':rows}
  if label=='change':curves={m:np.mean([a[m][:,2] for a in traces[:16]],axis=0) for m in METHODS}
 result['settings']={'steps':T,'change_step':CHANGE,'seeds':seeds,'needs':3,'contexts':M,'actions_per_need':A,'cue_fraction':.25,'cue_noise':.07,'initial_prior_correct':.9,'query_cost':'one full action opportunity','note':'Simulated needs, programmed urgency and uncertainty policy, fixed resonant routing bank from experiment 76, explicit Bayesian updates; all mappings change simultaneously; queries return true action with symmetric noise; actions supply noisy binary outcome. No physical hardware or emergent goal invention.'}
 (P/'circumpunct_self_directing_78_results.json').write_text(json.dumps(result,indent=2))
 for label in ['change','noisier','stationary']:
  print(label,'routing',result[label]['routing_accuracy'])
  for m,v in result[label]['primary'].items():print(m,' '.join(f'{k}: {v[k]["rms"]:.3f}' for k in ['before','shock','after','late']),'q',v['all']['queries'],'outside',v['after']['outside'],'acc',v['after']['action_accuracy'],'rep after',result[label]['replication'][m]['after']['rms'])
 fig,ax=plt.subplots(1,2,figsize=(12,4.8));r=result['change']['primary'];x=np.arange(len(METHODS));labels=['Random goal','Fixed goal','Urgency','Random query','Adaptive','Stale','Oracle']
 for j,phase in enumerate(['before','shock','late']):ax[0].bar(x+(j-1)*.24,[r[m][phase]['rms'] for m in METHODS],.24,label=phase)
 ax[0].set_yscale('log');ax[0].set_xticks(x,labels,rotation=35,ha='right');ax[0].set_ylabel('RMS unmet need (log scale)');ax[0].legend();ax[0].set_title('Regulation before and after change')
 for m in ['urgent','random_query','adaptive','oracle']:
  y=np.convolve(curves[m],np.ones(15)/15,mode='valid');ax[1].plot(np.arange(len(y))+7,y,label=m)
 ax[1].axvline(CHANGE,color='black',ls=':');ax[1].set_xlabel('Step');ax[1].set_ylabel('Mean unmet need (15-step average)');ax[1].legend();ax[1].set_title('Response to changed action effects');fig.tight_layout();fig.savefig(P/'circumpunct_self_directing_78.png',dpi=160)
if __name__=='__main__':main()
