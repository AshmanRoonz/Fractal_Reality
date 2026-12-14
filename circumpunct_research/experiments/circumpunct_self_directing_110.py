"""Exp110: distributed integrate-and-fire attention on Exp109 phase hierarchy.
No destination ranking in field policies. Shared scalar normalization; local firing.
Matched-budget controls replay field probe counts. Not physical wave propagation.
"""
import numpy as np,json
from pathlib import Path
from circumpunct_fractal_attention_109 import scenario,wrap,circmean,N,G,L,T,DT,STAGES,PROBE_THRESHOLD
OUT=Path(__file__).parent
POLICIES=['field','field_reactive','central','random','round_robin','scheduled','none','field_audit','audit_round_robin']
def simulate(seed,policy,budget_trace=None):
 freq,kicks,noise,obs,theta=scenario(seed); rng=np.random.default_rng(seed+910000)
 est=np.zeros(N); age=np.zeros(N); activation=np.zeros(N); credit=np.zeros(N); diag=pointer=updates=useful=0; records=[]; events=[]; counts=[]; budget=0.; audit=False
 for t in range(T):
  theta=wrap(theta+kicks[t]); q=theta.reshape(G,L); group=circmean(q,1); root=circmean(group)
  theta=wrap(theta+DT*(freq[t]-est+(.53*np.sin(group[:,None]-q)+.12*np.sin(root-group)[:,None]).ravel())+noise[t]); age+=1
  if t%5==0:
   q=wrap(theta+obs[t]).reshape(G,L); group=circmean(q,1); root=circmean(group)
   raw=(abs(wrap(q-group[:,None]))+.65*abs(wrap(group-root))[:,None]).ravel()
   curious=policy!='field_reactive'; novelty=np.minimum(age/120,2.) if curious else np.zeros(N)
   signal=np.maximum(raw-.08,0)+.075*novelty; activation=.35*activation+.65*signal
   selected=[]; k=t//5
   if policy in ('field','field_reactive','field_audit'):
    strength=activation.reshape(G,L)**2; group_strength=strength.sum(1); total=group_strength.sum()
    if total>1e-12:
     b=(.5 if curious else 0.)+min(2.5,max(0.,(np.sqrt(total)-.12)*5))
     shares=np.divide(strength,group_strength[:,None],out=np.zeros_like(strength),where=group_strength[:,None]>0)
     credit+=(b*group_strength[:,None]/total*shares).ravel(); budget+=b
     selected=np.flatnonzero(credit>=1).tolist(); credit[selected]-=1
    if policy=='field_audit' and audit:
     selected=list(range(N)); audit=False; credit[:]=0
   elif policy=='central': selected=np.argsort(-activation,kind='stable')[:budget_trace[k]].tolist()
   elif policy=='random': selected=rng.choice(N,budget_trace[k],replace=False).tolist()
   elif policy in ('round_robin','audit_round_robin'):
    n=budget_trace[k]; selected=[(pointer+i)%N for i in range(n)]; pointer=(pointer+n)%N
   elif policy=='scheduled': selected=list(range(pointer*L,(pointer+1)*L)); pointer=(pointer+1)%G
   counts.append(len(selected))
   for j in selected:
    reading=freq[t,j]+obs[t,j]; diag+=1; age[j]=0; useful+=int(abs(freq[t,j]-est[j])>PROBE_THRESHOLD)
    if abs(reading-est[j])>PROBE_THRESHOLD:
     if policy=='field_audit' and len(selected)<N and raw[j]<.12: audit=True
     est[j]=reading; updates+=1
   if selected: events.append([t,selected])
  err=abs(freq[t]-est); records.append([abs(np.exp(1j*theta).mean()),err.mean(),(err>.09).mean(),diag,updates,useful])
 x=np.array(records); res={'coherence':float(x[:,0].mean()),'mae':float(x[:,1].mean()),'bad_fraction':float(x[:,2].mean()),'probes':diag,'updates':updates,'useful':useful,'budget':budget,'stages':{}}
 for i,s in enumerate(STAGES):
  a=i*100;b=a+100;res['stages'][s]={'mae':float(x[a:b,1].mean()),'late_mae':float(x[b-25:b,1].mean()),'coherence':float(x[a:b,0].mean()),'probes':int(x[b-1,3]-(x[a-1,3] if a else 0))}
 return res,counts,events,x

def aggregate(rows):
 return {**{k:float(np.mean([r[k] for r in rows])) for k in rows[0] if k!='stages'},'stages':{s:{k:float(np.mean([r['stages'][s][k] for r in rows])) for k in rows[0]['stages'][s]} for s in STAGES}}
if __name__=='__main__':
 seeds=list(range(11000,11032)); results={p:[] for p in POLICIES}; trace={}
 for seed in seeds:
  budget=None
  for p in POLICIES:
   r,counts,events,x=simulate(seed,p,budget)
   if p in ('field','field_audit'): budget=counts
   results[p].append(r)
   if seed==seeds[0]: trace[p]={'columns':['coherence','mae','bad_fraction','probes','updates','useful'],'values':x.tolist(),'events':events,'probe_counts':counts}
  if (seed-seeds[0]+1)%8==0: print('Completed',seed-seeds[0]+1,'matched seeds',flush=True)
 out={'primary_seeds':seeds[:24],'replication_seeds':seeds[24:],'steps':T,'results':{p:{'primary':aggregate(rows[:24]),'replication':aggregate(rows[24:]),'per_seed':rows} for p,rows in results.items()}}
 for p,r in out['results'].items():
  print(p,{k:round(v,5) for k,v in r['primary'].items() if k!='stages'},'stage mae',[round(v['mae'],4) for v in r['primary']['stages'].values()],flush=True)
 (OUT/'circumpunct_self_directing_110_results.json').write_text(json.dumps(out,indent=2));(OUT/'circumpunct_self_directing_110_trace.json').write_text(json.dumps(trace,indent=2))
