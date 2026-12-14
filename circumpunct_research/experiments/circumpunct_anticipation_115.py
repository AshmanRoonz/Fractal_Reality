"""Anticipatory attention: causal sequence estimates on Experiment 111 channels.
Requires Experiment 111 and dependencies. Phase model, not physical EM.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np,json
from pathlib import Path
from circumpunct_wave_attention_111 import channels
from circumpunct_fractal_attention_109 import N,G,L,DT,wrap,circmean,PROBE_THRESHOLD
O=Path(__file__).parent; BLOCK=20; NB=160; T=BLOCK*NB
POL=['reactive_wave','marginal_wave','sequence_wave','frozen_sequence','sequence_direct','sequential']
SC=['stable','reversal','random']
def world(seed,scenario):
 r=np.random.default_rng(seed);order=r.permutation(N);nexts=np.empty(N,int);prevs=np.empty(N,int);nexts[order]=np.roll(order,-1);prevs[order]=np.roll(order,1)
 targets=np.empty(NB,int);targets[0]=r.integers(N)
 for b in range(1,NB):
  if scenario=='random' or r.random()<.10:targets[b]=r.integers(N)
  else:targets[b]=(prevs if scenario=='reversal' and b>=NB//2 else nexts)[targets[b-1]]
 f=np.zeros((T,N));sign=r.choice([-1,1],NB)
 for b,j in enumerate(targets):f[b*BLOCK:(b+1)*BLOCK,j]=.55*sign[b]
 return f,targets,*[r.normal(0,.018,(T,N)) for _ in range(4)],order

def simulate(seed,scenario,policy,M):
 f,targets,noise,obs,probe,verify,order=world(seed,scenario);r=np.random.default_rng(seed+991)
 theta=r.uniform(-.025,.025,N);phase=np.exp(1j*r.uniform(0,2*np.pi,(T//5,N)));draw=r.random(T//5)
 est=np.zeros(N);age=np.zeros(N);act=np.zeros(N);counts=np.zeros((N,N));marg=np.zeros(N);prev=-1;prevprev=-1;found=-1;prior=np.ones(N)/N;rows=[];events=[];blocks=[];first=-1;hit=-1;useful=0;false=0;pred=-1;conf=0.
 for t in range(T):
  b=t//BLOCK;within=t%BLOCK
  if within==0:
   if b:
    blocks.append([b-1,int(targets[b-1]),int(pred),float(conf),int(first),int(hit),int(found)])
    if policy!='frozen_sequence' or b<=NB//2:
     decay=.975 if policy!='frozen_sequence' else 1.
     counts*=decay;marg*=decay
     if found>=0:
      marg[found]+=1
      if prev>=0:counts[prev,found]+=1
    prev=found
   found=-1;first=-1;hit=-1
   # Forecast is computed BEFORE the new block's sensory input is seen.
   row=counts[prev] if prev>=0 else np.zeros(N)
   prior=(row+.15)/(row.sum()+.15*N);pred=int(prior.argmax()) if row.sum()>0 else -1;conf=float(row.sum()/(row.sum()+2))
   if policy=='marginal_wave':prior=(marg+.15)/(marg.sum()+.15*N);conf=float(marg.sum()/(marg.sum()+2))
  q=theta.reshape(G,L);group=circmean(q,1);root=circmean(group)
  theta=wrap(theta+DT*(f[t]-est+(.53*np.sin(group[:,None]-q)+.12*np.sin(root-group)[:,None]).ravel())+noise[t]);age+=1
  if t%5==0:
   k=t//5;q=wrap(theta+obs[t]).reshape(G,L);group=circmean(q,1);root=circmean(group)
   raw=(abs(wrap(q-group[:,None]))+.65*abs(wrap(group-root))[:,None]).ravel();act=.35*act+.65*(np.maximum(raw-.08,0)+.075*np.minimum(age/120,2))
   e=act**2 if policy=='sequence_direct' else abs(M@(act*phase[k]))**2
   share=e/max(e.sum(),1e-15)
   if policy in ('sequence_wave','frozen_sequence','sequence_direct','marginal_wave') and found<0:
    mix=.85*conf if within==0 else .50*conf if within==5 else .15*conf
    share=(1-mix)*share+mix*prior
   share=.85*share+.15/N
   j=k%N if policy=='sequential' else min(N-1,int(np.searchsorted(np.cumsum(share),draw[k])))
   if first<0:first=j
   before=est[j];a=f[t,j]+probe[t,j];v=f[t,j]+verify[t,j];da=a-before;dv=v-before
   confirmed=da*dv>0 and min(abs(da),abs(dv))>PROBE_THRESHOLD and abs(a-v)<.12
   actual=abs(f[t,j]-before)>PROBE_THRESHOLD;useful+=int(actual);age[j]=0
   if confirmed:est[j]=a;false+=int(not actual)
   # Sequence observations require independently corroborated nonzero frequency, not true labels.
   if a*v>0 and min(abs(a),abs(v))>.3 and abs(a-v)<.12:found=j
   if j==targets[b] and hit<0:hit=within
   events.append([t,int(j),float(a),float(v),bool(confirmed),int(found)])
  rows.append([float(abs(f[t]-est).mean()),float(abs(np.exp(1j*theta).mean()))])
 blocks.append([NB-1,int(targets[-1]),int(pred),float(conf),int(first),int(hit),int(found)])
 x=np.array(rows);z=np.array(blocks);lat=np.where(z[:,5]>=0,z[:,5],BLOCK)
 def window(lo,hi):
  w=z[lo:hi];a=x[lo*BLOCK:hi*BLOCK];return {'mae':float(a[:,0].mean()),'coherence':float(a[:,1].mean()),'first_hit':float(np.mean(w[:,1]==w[:,4])),'found':float(np.mean(w[:,5]>=0)),'latency':float(lat[lo:hi].mean()),'forecast_accuracy':float(np.mean(w[:,1]==w[:,2])),'forecast_coverage':float(np.mean(w[:,2]>=0))}
 out={**window(0,NB),'early':window(NB//2,NB//2+20),'late':window(NB-40,NB),'trained':window(40,NB//2),'probes':len(events),'useful':useful,'false_updates':false}
 return out,{'block_columns':['block','actual_target_eval_only','forecast_before_input','confidence','first_probe','first_target_probe_offset_or_minus1','verified_target'],'blocks':blocks,'events':events,'trace':x[::5].tolist(),'transition_counts':counts.tolist(),'latent_order_eval_only':order.tolist()}
def agg(rr):
 return {k:agg([r[k] for r in rr]) if isinstance(rr[0][k],dict) else float(np.mean([r[k] for r in rr])) for k in rr[0]}
def main():
 seeds=list(range(11500,11512));data={s:{p:[] for p in POL} for s in SC};trace={}
 for i,seed in enumerate(seeds):
  ch,_=channels(seed);M=ch['ring'][0]
  for s in SC:
   for p in POL:
    result,detail=simulate(seed,s,p,M);data[s][p].append(result)
    if i==0:trace[s+'_'+p]=detail
  print('completed',i+1,flush=True)
 out={'primary_seeds':seeds[:8],'replication_seeds':seeds[8:],'steps':T,'block':BLOCK,'policies':POL,'scenarios':SC,'notes':'Known block timing; unknown latent transition order. One probe pair every five cycles; forecast uses only prior independently corroborated nonzero observations. Forecast applied to probe distribution, never correction itself. Missed target latency capped at block length. Random scenario has no predictable transition. Same exogenous environment and noise for all policies. Marginal baseline learns nonsequential frequency. Frozen sequence stops updates halfway. Graph channels from Exp111.','results':{s:{p:{'primary':agg(rr[:8]),'replication':agg(rr[8:]),'per_seed':rr} for p,rr in d.items()} for s,d in data.items()}}
 (O/'circumpunct_anticipation_115_results.json').write_text(json.dumps(out,indent=2));(O/'circumpunct_anticipation_115_trace.json').write_text(json.dumps(trace,indent=2))
 for s,d in out['results'].items():
  print(s)
  for p,v in d.items():
   a=v['primary'];b=v['replication'];print(p,'mae',round(a['mae'],5),'rep',round(b['mae'],5),'first',round(a['first_hit'],4),'latency',round(a['latency'],3),'coh',round(a['coherence'],4),'trained forecast',round(a['trained']['forecast_accuracy'],3),'late forecast',round(a['late']['forecast_accuracy'],3),'early/late mae',round(a['early']['mae'],5),round(a['late']['mae'],5),'late first',round(a['late']['first_hit'],3))
if __name__=='__main__':main()
