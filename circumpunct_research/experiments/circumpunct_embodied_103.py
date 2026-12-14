"""103: closed-loop energy-management world. Reuses 102 field/learned surface and 101 tree.
Only chosen action outcomes are learned; hidden environment labels used only for scoring.
"""
from circumpunct_integrated_102 import NeuralSurface, Field
from circumpunct_integrated_101 import build, query
import numpy as np, json, hashlib
from pathlib import Path
P=Path(__file__).parent
N=1024; T=3*N; WINDOW=512; STEP=32
MODES=['random','single','greedy','direct','full','full_no_guard','oracle']

def world(seed):
 r=np.random.default_rng(seed); b=r.integers(0,2,(T,4)); correct=np.where(b[:,0]==1,1,-1);correct[N:2*N]=2*(b[N:2*N,0]^b[N:2*N,1])-1;correct[2*N:]=2*(b[2*N:,2]^b[2*N:,3])-1
 return b,correct,r.normal(0,.25,T)

def run(seed,mode,surface,save=False):
 b,target,noise=world(seed); r=np.random.default_rng(seed+9);wr=np.random.default_rng(seed+10);p=surface.observe(b,np.random.default_rng(seed+11)); avail=np.ones((T,2),bool); missing=r.random(T)<.15;avail[missing,r.integers(0,2,missing.sum())]=False;dec=surface.fuse(p,avail)
 field=Field(seed+1024) if mode.startswith('full') else None; initial=field.stats() if field else None
 # Fixed safety policy, known rest action; raw transfer is a measured consequence.
 energy=8.; capacity=14.; min_energy=4.5; bx=[];ax=[];yx=[];states={};old=set();birth={};node=build(np.empty((0,4),int),np.array([]),np.array([]),'single',{},set(),[]);history=[];prev='0'*64;metrics=[];structure=[];fstats=[]
 for t in range(T):
  if t%STEP==0:
   ds=np.array(bx[-WINDOW:],int).reshape(-1,4); x=np.array(ax[-WINDOW:],float);y=np.array(yx[-WINDOW:],float);log=[]; kind='single' if mode in ('single','random','oracle') else 'greedy_wave' if mode=='greedy' else 'integrated_wave';node=build(ds,x,y,kind,states,old,log);old=node.keys();birth={l.path:birth.get(l.path,t) for l in node.leaves()};structure.append(dict(t=t,leaves=len(birth),depth=max(map(len,birth)),tree=node.asdict()))
  if field:
   if t==N+N//2:field.disturb()
   if t%8==0:field.advance(4);fstats.append(dict(t=t,**field.stats()))
  d=np.repeat(dec[t:t+1],2,axis=0);acts=np.array([-1.,1.]);context=float(np.mean(dec[t]>=0))
  if field:pred,_=field.communicate(node,d,acts,wr,birth,t,context)
  else:pred,_,_=query(node,d,acts,'integrated_direct',wr,birth,t)
  pre=energy;explore=r.random()<.25; random_action=int(r.choice([-1,1])); guard=mode!='full_no_guard'; best=int(acts[np.argmax(pred)])
  if guard and energy<min_energy:a=0
  elif mode=='oracle':a=int(target[t])
  elif mode=='random' or explore or len(ax)<32:a=random_action
  elif pred.max()<.35:a=0
  else:a=best
  delta=.8 if a==0 else (2.2 if a==target[t] else -3.8)+noise[t]; energy+=delta-.04 # same body maintenance cost for all policies
  collapse=energy<=0
  if collapse:energy=8. # new episode after failure; policy/memory retained
  energy=min(capacity,energy)
  if a!=0 and np.all(dec[t]>=0):bx.append(dec[t].tolist());ax.append(a);yx.append(float(delta))
  metrics.append(dict(t=t,action=a,correct=int(target[t]),delta=float(delta-.04),energy=energy,collapse=int(collapse),leaves=len(birth),pred_correct=int(best==target[t]),greedy=int(not explore and a!=0),guard_rest=int(guard and pre<min_energy)))
  if save:
   h=dict(t=t,context=dec[t].tolist(),action=a,measured_transfer=float(delta),energy_before=pre,energy_after=energy,collapse=bool(collapse),predicted_transfer=pred.tolist(),previous=prev);prev=hashlib.sha256(json.dumps(h,sort_keys=True).encode()).hexdigest();h['hash']=prev;history.append(h)
 def summarize(rows):
  a=np.array([v['action'] for v in rows]);tar=np.array([v['correct'] for v in rows]);h=a!=0;return dict(net_transfer=float(np.mean([v['delta'] for v in rows])),harvest_success=float(np.mean(a[h]==tar[h])) if h.any() else None,harvest_fraction=float(h.mean()),good_harvests=int(np.sum(a==tar)),collapses=int(sum(v['collapse'] for v in rows)),mean_energy=float(np.mean([v['energy'] for v in rows])),leaves=float(np.mean([v['leaves'] for v in rows])),prediction_choice_accuracy=float(np.mean([v['pred_correct'] for v in rows])),guard_rests=int(sum(v['guard_rest'] for v in rows)))
 out=dict(overall=summarize(metrics),late=[summarize(metrics[(i+1)*N-256:(i+1)*N]) for i in range(3)],early=[summarize(metrics[i*N:i*N+256]) for i in range(3)],learned_samples=len(ax))
 if field:
  after=[v for v in fstats if v['t']>=N+N//2 and v['coherent'] and np.sign(v['chirality'])==np.sign(initial['chirality'])];out['field']=dict(coherent_fraction=float(np.mean([v['coherent'] for v in fstats])),recovery_events=after[0]['t']-(N+N//2) if after else None)
 if save:
  prev='0'*64
  for h in history:
   assert h['previous']==prev and h['hash']==hashlib.sha256(json.dumps({k:v for k,v in h.items() if k!='hash'},sort_keys=True).encode()).hexdigest();prev=h['hash']
  (P/'circumpunct_embodied_103_trace.json').write_text(json.dumps(dict(history_valid=True,history=history,structures=structure,field=fstats),indent=2))
 return out

def main():
 results=[]
 for seed in range(10300,10306):
  surface=NeuralSurface(seed);row={m:run(seed,m,surface,save=seed==10300 and m=='full') for m in MODES};results.append(row)
  print(seed,[(m,round(v['overall']['net_transfer'],3),v['overall']['collapses'],[round(q['harvest_success'] or 0,2) for q in v['late']]) for m,v in row.items()],flush=True)
  (P/'circumpunct_embodied_103_results.json').write_text(json.dumps(dict(seeds=list(range(10300,seed+1)),primary_count=4,events_per_run=T,results=results),indent=2))
if __name__=='__main__':main()
