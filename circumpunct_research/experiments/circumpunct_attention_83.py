import heapq,itertools,json
from pathlib import Path
import numpy as np
N=6; T=130; MODES=['uncoupled','broadcast','selective','sentinel','confirm','address_window','address_wide','address_sync','address_wide_confirm']
def run(seed,mode,correlated=False):
 rng=np.random.default_rng(seed); periods=rng.uniform(.87,1.16,N); out=rng.uniform(.025,.055,N); inc=rng.uniform(.025,.055,N); phase=rng.random(N); power=rng.uniform(.85,1.15,(T,N)); q=[]; seq=itertools.count(); gen=np.zeros(N,int); fires=[[] for _ in range(N)]; pending={}; records=[]; flags=np.zeros(N,int); focus=0; latency=None; false=False
 def push(t,k,i=-1,v=0): heapq.heappush(q,(float(t),next(seq),k,i,v))
 def schedule(i,t,p):
  gen[i]+=1; push(t+(1-p)*periods[i],'fire',i,int(gen[i]))
 for i in range(N): schedule(i,0,phase[i])
 push(0,'root',v=0)
 while q:
  t,_,k,i,v=heapq.heappop(q)
  if t>=T: break
  if k=='root':
   if v in (40,100): focus=2; flags[:]=0
   pending[v]=[]
   for j in (range(N) if mode=='broadcast' else [focus] if mode in ('selective','sentinel','confirm','address_sync') else []): push(t+out[j],'pulse',j)
   push(t+.95,'read',v=v); push(t+1,'root',v=v+1)
  elif k=='pulse': schedule(i,t,.35)
  elif k=='fire':
   if v!=gen[i]: continue
   fires[i].append(t); schedule(i,t,0.)
   flag=int((i==5 and 80<=t<100) or (i==4 and 55<=t<(58 if correlated else 56)))
   push(t+inc[i],'arrival',i,flag)
  elif k=='arrival':
   c=int(t); rel=t-c
   if c in pending and (mode in ('address_wide','address_wide_confirm') or .55<=rel<=.90): pending[c].append((i,v))
   if mode in ('sentinel','confirm','address_wide_confirm'):
    flags[i]=flags[i]+1 if v else 0
    if flags[i]>=(2 if mode in ('confirm','address_wide_confirm') else 1) and focus!=i:
     focus=i
     if i==5 and latency is None: latency=t-80
     if i==4: false=True
  elif k=='read':
   cand=pending.pop(v,[])
   if mode.startswith('address'): cand=[p for p in cand if p[0]==focus]
   chosen=max(cand,key=lambda p:power[v,p[0]],default=None)
   if chosen and chosen[1] and mode not in ('sentinel','confirm') and not mode.startswith('address'):
    focus=chosen[0]
    if focus==5 and latency is None: latency=t-80
    if focus==4: false=True
   desired=0 if v<40 else 5 if 80<=v<100 else 2
   records.append((v,focus,desired,chosen[0] if chosen else -1,len(cand)))
 r=np.array(records); result={}
 for label,lo,hi in [('initial',5,40),('switch',40,55),('false',55,80),('alert',80,100),('final',100,130)]:
  a=r[(r[:,0]>=lo)&(r[:,0]<hi)]; result[label]={'desired_payload':float(np.mean(a[:,3]==a[:,2])),'focus_correct':float(np.mean(a[:,1]==a[:,2])),'empty':float(np.mean(a[:,3]==-1)),'candidates':float(np.mean(a[:,4]))}
 result.update(alert_detected=float(latency is not None),alert_latency=latency,false_redirect=float(false),background_rate=float(np.mean([sum(5<=t<40 for t in fires[i])/35 for i in range(1,N)])),trace={'records':r.tolist(),'fires':fires})
 return result

def avg(rs):
 if isinstance(rs[0],dict): return {k:avg([r[k] for r in rs]) for k in rs[0] if k!='trace'}
 vals=[r for r in rs if r is not None]; return float(np.mean(vals)) if vals else None

def main():
 p=Path(__file__).parent; out={}; traces={}
 for split,seeds in [('primary',range(64)),('replication',range(1000,1032))]:
  out[split]={}
  for m in MODES:
   rows=[run(s,m) for s in seeds]; out[split][m]=avg(rows)
   if split=='primary': traces[m]=rows[0]['trace']
  out[split]['correlated_false_confirm']=avg([run(s,'confirm',True) for s in seeds])
 out['settings']={'regions':N,'cycles':T,'receive_window':[.55,.90],'primary_seeds':64,'replication_seeds':32,'note':'One decoded packet per root cycle. Root oscillator fixed period, phase alignment explicit. Wide address receiver listens until .95; sentinel adds flag-only channel. No resonant memory bank or physical RF hardware.'}
 (p/'circumpunct_attention_83_results.json').write_text(json.dumps(out,indent=2)); (p/'circumpunct_attention_83_trace.json').write_text(json.dumps(traces))
 for s in ['primary','replication']:
  print(s)
  for m,d in out[s].items(): print(m,'initial',round(d['initial']['desired_payload'],3),'switch',round(d['switch']['desired_payload'],3),'alert',round(d['alert']['desired_payload'],3),'detect',d['alert_detected'],'latency',d['alert_latency'],'false',d['false_redirect'],'bg',round(d['background_rate'],3),'final',round(d['final']['desired_payload'],3),flush=True)
 import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
 fig,ax=plt.subplots(2,2,figsize=(15,8),layout='constrained'); x=np.arange(len(MODES)); labels=['Uncoupled','Broadcast','Selective','Sentinel','Confirm','Address\nwindow','Address\nwide','Address +\nsync','Wide +\nconfirm']; d=out['primary']
 for j,w in enumerate(['initial','switch','alert']): ax[0,0].bar(x+(j-1)*.25,[d[m][w]['desired_payload']*100 for m in MODES],.25,label=w)
 ax[0,0].set(xticks=x,xticklabels=labels,ylabel='Desired source decoded (%)',ylim=(0,105)); ax[0,0].legend()
 for j,k in enumerate(['alert_detected','false_redirect']): ax[0,1].bar(x+(j-.5)*.35,[d[m][k]*100 for m in MODES],.35,label=k.replace('_',' '))
 ax[0,1].set(xticks=x,xticklabels=labels,ylim=(0,105),ylabel='Trials (%)'); ax[0,1].legend()
 ax[1,0].bar(x,[d[m]['background_rate'] for m in MODES]); ax[1,0].set(xticks=x,xticklabels=labels,ylabel='Unattended firings / unit time')
 r=np.array(traces['confirm']['records']); ax[1,1].plot(r[:,0],r[:,2],label='Desired',lw=3,alpha=.5); ax[1,1].step(r[:,0],r[:,1],where='post',label='Selected'); ax[1,1].scatter(r[:,0],r[:,3],s=6,label='Decoded'); ax[1,1].set(xlabel='Root cycle',ylabel='Region (-1 = none)',yticks=range(-1,N)); ax[1,1].legend(); fig.suptitle('Experiment 83: selective phase alignment and attention'); fig.savefig(p/'circumpunct_attention_83.png',dpi=160)
if __name__=='__main__': main()
