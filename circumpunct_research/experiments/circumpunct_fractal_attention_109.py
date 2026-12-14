"""Experiment 109: reduced phase model of Experiment 108's translating hierarchy.
No full oscillator simulation; costly diagnostic = noisy independent frequency probe.
All controllers receive identical matched disturbances and measurement noise.
"""
import numpy as np, json
from pathlib import Path
OUT=Path(__file__).parent
N=12; G=3; L=4; T=600; DT=.2; THRESH=.19; PROBE_THRESHOLD=.075
POLICIES=['none','scheduled','flat','hierarchical','hybrid','sentinel']
STAGES=['quiet','local drift','group drift','phase disturbance','common drift','small local drift']
def wrap(x): return np.angle(np.exp(1j*x))
def circmean(x,axis=None): return np.angle(np.mean(np.exp(1j*x),axis=axis))
def scenario(seed):
 r=np.random.default_rng(seed); a=int(r.integers(N)); g=int(r.integers(G)); b=int(r.integers(N)); k=int(r.integers(N));
 freq=np.zeros((T,N)); freq[100:200,a]=r.choice([-1,1])*.55; freq[200:300,g*L:(g+1)*L]=r.choice([-1,1])*.4; freq[400:500,:]=r.choice([-1,1])*.32; freq[500:,b]=r.choice([-1,1])*.12
 kicks=np.zeros((T,N)); kicks[300,k]=1.7
 return freq,kicks,r.normal(0,.018,(T,N)),r.normal(0,.018,(T,N)),r.uniform(-.025,.025,N)
def simulate(seed,policy):
 freq,kicks,noise,obs,theta=scenario(seed); est=np.zeros(N); diag=updates=wrong=0; pointer=0; rows=[]; probes=[]
 for t in range(T):
  theta=wrap(theta+kicks[t]); q=theta.reshape(G,L); group=circmean(q,1); root=circmean(group)
  # Reduced dynamics of local and inter-group phase coupling in translated coordinates.
  theta=wrap(theta+DT*(freq[t]-est+(.53*np.sin(group[:,None]-q)+.12*np.sin(root-group)[:,None]).ravel())+noise[t])
  if t%5==0:
   q=wrap(theta+obs[t]).reshape(G,L); group=circmean(q,1); root=circmean(group)
   local=abs(wrap(q-group[:,None])); between=abs(wrap(group-root)); flat=abs(wrap(q-root)).ravel(); selected=[]
   if policy=='scheduled': selected=list(range(pointer*L,(pointer+1)*L)); pointer=(pointer+1)%G
   elif policy=='flat' and flat.max()>THRESH: selected=np.argsort(-flat)[:L].tolist()
   elif policy in ('hierarchical','hybrid','sentinel'):
    score=np.maximum(local.max(1),between); g=int(score.argmax())
    if score[g]>THRESH: selected=list(range(g*L,(g+1)*L))
    elif policy=='hybrid' and t%25==0: selected=list(range(pointer*L,(pointer+1)*L)); pointer=(pointer+1)%G
   if policy=='sentinel' and t%15==0:
    j=pointer%N; pointer+=1
    if abs(freq[t,j]+obs[t,j]-est[j])>PROBE_THRESHOLD: selected=list(range(N))
    elif j not in selected: selected.append(j)
   for j in selected:
    # Independent probe of intrinsic frequency: same noisy measurement for all policies.
    reading=freq[t,j]+obs[t,j]; diag+=1
    if abs(reading-est[j])>PROBE_THRESHOLD:
     wrong+=int(abs(freq[t,j]-est[j])<=PROBE_THRESHOLD); est[j]=reading; updates+=1
   if selected: probes.append([t,selected])
  q=theta.reshape(G,L); group=circmean(q,1)
  rows.append([abs(np.exp(1j*q).mean(1)).mean(),abs(np.exp(1j*theta).mean()),abs(freq[t]-est).mean(),np.mean(abs(freq[t]-est)>.09),diag,updates,wrong])
 x=np.asarray(rows); stages={}
 for i,name in enumerate(STAGES):
  a=i*100; b=a+100; prev=x[a-1,4:] if a else np.zeros(3)
  stages[name]={'coherence':float(x[a:b,1].mean()),'frequency_mae':float(x[a:b,2].mean()),'late_frequency_mae':float(x[b-25:b,2].mean()),'diagnostics':int(x[b-1,4]-prev[0]),'updates':int(x[b-1,5]-prev[1]),'false_updates':int(x[b-1,6]-prev[2])}
 return dict(coherence=float(x[:,1].mean()),local_coherence=float(x[:,0].mean()),frequency_mae=float(x[:,2].mean()),bad_calibration_fraction=float(x[:,3].mean()),diagnostics=diag,updates=updates,false_updates=wrong,stages=stages),x,probes

def aggregate(runs):
 keys=['coherence','local_coherence','frequency_mae','bad_calibration_fraction','diagnostics','updates','false_updates']; out={k:float(np.mean([x[k] for x in runs])) for k in keys}
 out['stages']={s:{k:float(np.mean([x['stages'][s][k] for x in runs])) for k in runs[0]['stages'][s]} for s in STAGES}; return out
if __name__=='__main__':
 result={'model':'reduced classical phase hierarchy; independent noisy frequency diagnostics','steps':T,'dt':DT,'primary_seeds':list(range(10900,10932)),'replication_seeds':list(range(10932,10948)),'results':{}}; trace={}
 for p in POLICIES:
  primary=[]; rep=[]
  for seed in range(10900,10948):
   r,x,pr=simulate(seed,p); (primary if seed<10932 else rep).append(r)
   if seed==10900: trace[p]={'columns':['local_coherence','global_coherence','frequency_mae','bad_calibration_fraction','cumulative_probes','cumulative_updates','cumulative_false_updates'],'values':x.tolist(),'probes':pr}
  result['results'][p]={'primary':aggregate(primary),'replication':aggregate(rep),'per_seed':primary+rep}
  print(p, {k:round(v,4) for k,v in result['results'][p]['primary'].items() if isinstance(v,float)},flush=True)
  print('stages',[(s,round(v['frequency_mae'],4),round(v['diagnostics'],2),round(v['coherence'],4)) for s,v in result['results'][p]['primary']['stages'].items()],flush=True)
 (OUT/'circumpunct_fractal_attention_109_results.json').write_text(json.dumps(result,indent=2)); (OUT/'circumpunct_fractal_attention_109_trace.json').write_text(json.dumps(trace,indent=2))
