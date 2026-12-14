"""104: body-funded complex field and costed computation; synthetic energy units."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np, json, hashlib, argparse
from pathlib import Path
from circumpunct_embodied_103 import world,N,T
from circumpunct_integrated_102 import NeuralSurface,Field,G
from circumpunct_integrated_101 import build,query
P=Path(__file__).parent
MODES=['adaptive','fixed_high','fixed_low','adaptive_no_sleep_rebuild','adaptive_direct','adaptive_no_guard']
SCALE=.04; DT=.15; CAP=14.; MAINT=.04
# Exact gain substep, passive RK4 substep. Body pays for measured squared-norm increase.
def power_step(field,gain,budget):
 a=field.x[0]; old=float(np.sum(abs(a)**2)); g=np.maximum(gain+field.drive,0) if gain else np.zeros(24)
 inc=abs(a)**2*np.expm1(2*DT*g); total=float(inc.sum()); paid=min(max(budget,0),SCALE*total)
 if total>0:a*=np.sqrt(1+paid/(SCALE*total)*np.expm1(2*DT*g))
 after_gain=float(np.sum(abs(field.x)**2));assert abs((float(np.sum(abs(a)**2))-old)*SCALE-paid)<1e-9
 x=field.x;p=field.rhs(x,0.);q=field.rhs(x+DT*p/2,0.);r=field.rhs(x+DT*q/2,0.);s=field.rhs(x+DT*r,0.);field.x=x+DT*(p+2*q+2*r+s)/6
 loss=after_gain-float(np.sum(abs(field.x)**2));assert loss>=-1e-7
 return paid,loss

def run(seed,mode,surface,save=False):
 b,target,noise=world(seed);r=np.random.default_rng(seed+9);wr=np.random.default_rng(seed+10);p=surface.observe(b,np.random.default_rng(seed+11));avail=np.ones((T,2),bool);missing=r.random(T)<.15;avail[missing,r.integers(0,2,missing.sum())]=False;dec=surface.fuse(p,avail)
 explore=r.random(T)<.25;rand=r.choice([-1,1],T)
 field=None if mode=='adaptive_direct' else Field(seed+1024)
 initial_field=SCALE*field.stats()['energy'] if field else 0.;energy=8-initial_field;states={};old=set();birth={};bx=[];ax=[];yx=[];hist=[];prev='0'*64;rows=[];struct=[];fstats=[];last_build=-128;last_n=0;recent=2.;sleeping=False;rebuild_count=0;replay_count=0;ledger=0.;field_ledger=0.
 node=build(np.empty((0,4),int),np.array([]),np.array([]),'single',{},set(),[]);birth={():0}
 for t in range(T):
  pre=energy;d=np.repeat(dec[t:t+1],2,axis=0);acts=np.array([-1.,1.]);cheap,_,_=query(node,d,acts,'integrated_direct',wr,birth,t);gap=abs(cheap[1]-cheap[0]);context=float(np.mean(dec[t]>=0))
  guard=mode!='adaptive_no_guard'
  if guard and energy<4.8:sleeping=True
  if energy>=7.:sleeping=False
  sleep=sleeping and guard
  effort=0 if sleep else (2 if mode=='fixed_high' else 1 if mode=='fixed_low' else 2 if energy>6.5 and (gap<4. or recent>1.5 or t-last_build>=64) else 1)
  interval=32 if effort==2 else 96
  rebuild=len(ax)-last_n>=16 and t-last_build>=interval and effort>0
  if sleep and mode!='adaptive_no_sleep_rebuild':rebuild=len(ax)-last_n>=16 and t-last_build>=32
  compute=(.018 if effort==1 else .09 if effort==2 else .008)+(.28 if rebuild else 0.)
  if energy<compute+MAINT:rebuild=False;effort=0;compute=min(.008,max(0,energy-MAINT))
  energy-=compute
  if rebuild:
   ds=np.array(bx[-512:],int).reshape(-1,4);x=np.array(ax[-512:],float);y=np.array(yx[-512:],float);log=[];node=build(ds,x,y,'integrated_wave',states,old,log);old=node.keys();birth={l.path:birth.get(l.path,t) for l in node.leaves()};last_build=t;last_n=len(ax);rebuild_count+=1;replay_count+=int(sleep)
   if save:struct.append(dict(t=t,rest=sleep,tree=node.asdict()))
  paid=loss=0.;st=None
  if field:
   if t==N+N//2:field.disturb()
   gain=G*(1. if effort==2 else .72 if effort==1 else .25)
   paid,loss=power_step(field,gain,max(0,energy-MAINT));energy-=paid;field_ledger+=paid-SCALE*loss;st=field.stats();fstats.append(st)
  if effort==2 and field:pred,_=field.communicate(node,d,acts,wr,birth,t,context)
  else:pred,_,_=query(node,d,acts,'integrated_direct',wr,birth,t)
  if sleep or effort==0:a=0
  elif explore[t] or len(ax)<32:a=int(rand[t])
  elif pred.max()<.35:a=0
  else:a=int(acts[np.argmax(pred)])
  delta=.8 if a==0 else (2.2 if a==target[t] else -3.8)+noise[t]
  energy+=delta-MAINT;collapse=energy<=0;reset=(8.-energy) if collapse else 0.;energy+=reset;spill=max(0,energy-CAP);energy-=spill
  ledger+=delta-MAINT-compute-paid+reset-spill;assert abs(energy-(8-initial_field+ledger))<1e-8
  if a!=0:
   recent=.95*recent+.05*abs(float(pred[0 if a==-1 else 1])-delta)
   if np.all(dec[t]>=0):bx.append(dec[t].tolist());ax.append(a);yx.append(float(delta))
  rows.append(dict(action=a,correct=int(target[t]),energy=energy,collapse=int(collapse),net=delta-MAINT-compute-paid,compute=compute,field_cost=paid,effort=effort,sleep=int(sleep),rebuild=int(rebuild),spill=spill,reset=reset,leaves=len(node.leaves()),recent=recent))
  if save:
   h=dict(t=t,context=dec[t].tolist(),action=a,transfer=float(delta),energy_before=pre,energy_after=energy,compute=compute,field_cost=paid,field_dissipation=SCALE*loss,effort=effort,sleep=sleep,reset=reset,spill=spill,field=st,previous=prev);prev=hashlib.sha256(json.dumps(h,sort_keys=True).encode()).hexdigest();h['hash']=prev;hist.append(h)
 def summarize(rs):
  a=np.array([v['action'] for v in rs]);tar=np.array([v['correct'] for v in rs]);m=a!=0;return dict(success=float(np.mean(a[m]==tar[m])) if m.any() else None,harvest_fraction=float(m.mean()),net=float(np.mean([v['net'] for v in rs])),energy=float(np.mean([v['energy'] for v in rs])),collapses=sum(v['collapse'] for v in rs),compute=float(np.mean([v['compute'] for v in rs])),field_cost=float(np.mean([v['field_cost'] for v in rs])),sleep=float(np.mean([v['sleep'] for v in rs])),high=float(np.mean([v['effort']==2 for v in rs])),leaves=float(np.mean([v['leaves'] for v in rs])),reset=sum(v['reset'] for v in rs),spill=sum(v['spill'] for v in rs))
 out=dict(overall=summarize(rows),late=[summarize(rows[(i+1)*N-256:(i+1)*N]) for i in range(3)],rebuilds=rebuild_count,sleep_rebuilds=replay_count,body_balance_error=abs(energy-(8-initial_field+ledger)))
 if field:
  balance=abs(SCALE*field.stats()['energy']-initial_field-field_ledger);assert balance<1e-8
  out['field']=dict(coherent=float(np.mean([s['coherent'] for s in fstats])),sleep_coherent=float(np.mean([s['coherent'] for s,v in zip(fstats,rows) if v['sleep']])) if any(v['sleep'] for v in rows) else None,awake_norm=float(np.mean([s['energy'] for s,v in zip(fstats,rows) if not v['sleep']])),sleep_norm=float(np.mean([s['energy'] for s,v in zip(fstats,rows) if v['sleep']])) if any(v['sleep'] for v in rows) else None,balance_error=balance)
 if save:
  prev='0'*64
  for h in hist:
   assert h['previous']==prev and h['hash']==hashlib.sha256(json.dumps({k:v for k,v in h.items() if k!='hash'},sort_keys=True).encode()).hexdigest();prev=h['hash']
  (P/'circumpunct_metabolism_104_trace.json').write_text(json.dumps(dict(history_valid=True,history=hist,structures=struct),indent=2))
 return out

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--seeds',type=int,default=6);args=ap.parse_args();rows=[]
 for seed in range(10400,10400+args.seeds):
  surf=NeuralSurface(seed);row={}
  for mode in MODES:
   row[mode]=run(seed,mode,surf,save=seed==10400 and mode=='adaptive');v=row[mode];print(seed,mode,{k:round(x,4) if isinstance(x,float) else x for k,x in v['overall'].items()},'sleep rebuilds',v['sleep_rebuilds'],flush=True)
  rows.append(row);(P/'circumpunct_metabolism_104_results.json').write_text(json.dumps(dict(seeds=list(range(10400,seed+1)),events_per_run=T,results=rows),indent=2))
if __name__=='__main__':main()
