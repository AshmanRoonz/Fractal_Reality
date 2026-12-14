"""Experiment 79: packetized reciprocal controller, retained state and remapping.
Discrete-time software simulation. Not an EM simulation or consciousness test.
Requires NumPy, SciPy, matplotlib and experiment 76 module in same directory.
"""
import hashlib,struct,json
from pathlib import Path
import numpy as np
from circumpunct_fractal_memory_76 import Bank,hadamard
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parent
T=650; SLEEP=200; WAKE=240; CHANGE=440; M=12; A=3
MODES=['intact','aligned','unaligned','reset_memory','reset_cursor','stale']
SEEDS=list(range(16))+list(range(100,108))
ZERO=bytes(32)
def world(seed):
 r=np.random.default_rng(seed); p=hadamard(64)[r.choice(64,M,False)][:,r.permutation(64)]*r.choice([-1,1],64)
 b0,b1=Bank(M),Bank(M)
 for b in [b0,b1]:
  for _ in range(3):
   for j in r.permutation(M): b.learn(p[j])
 old,new=b0.choose(p),b1.choose(p); assert len(set(old))==len(set(new))==M
 # Each context is stable for 12 steps. 25% cues, 7% sign flips.
 ids=np.repeat(4*np.arange(3)+r.integers(4,size=((T+11)//12,3)),12,axis=0)[:T]
 c=p[ids].copy();mask=np.zeros(c.shape,bool)
 for row in mask.reshape(-1,64):row[r.choice(64,16,False)]=True
 c*=mask;c[r.random(c.shape)<.07]*=-1
 routes=[b.choose(c.reshape(-1,64)).reshape(T,3) for b in [b0,b1]]
 # Calibration uses full known patterns, without action labels.
 align=np.empty(M,int);align[new]=old
 a0=r.integers(A,size=M);a1=(a0+r.integers(1,A,size=M))%A
 truth=np.tile(a0,(T,1));truth[CHANGE:]=a1
 load=r.uniform(.035,.075,(T,3))+(r.random((T,3))<.075)*r.uniform(.12,.35,(T,3));load[SLEEP:WAKE]*=.12
 return dict(ids=ids,routes=routes,align=align,old=old,truth=truth,load=load,noise=r.random(T),routing=float(np.mean(routes[0]==old[ids])),new_routing=float(np.mean(align[routes[1]]==old[ids])))
def run(w,mode):
 need=np.full(3,.25); belief=np.full((M,A),1/A); cursor=0;digest=ZERO;last_pre=None;first_post=None;reset=False;trace=[];pending=None;sensors={};feedback=None;packet_count=0
 def packet(t,direction,payload):
  nonlocal cursor,digest,packet_count,first_post
  prev=digest; data=struct.pack('>IIB',cursor,t,direction)+payload
  digest=hashlib.sha256(prev+data).digest();cursor+=1;packet_count+=1
  if t>=WAKE and first_post is None:first_post=(cursor-1,prev.hex())
 for t in range(T):
  need+=w['load'][t];sleep=SLEEP<=t<WAKE;success=False;acted=False;route_ok=False
  if t==SLEEP: last_pre=(cursor,digest.hex());pending=None;feedback=None
  if t==WAKE:
   if mode=='reset_memory':belief[:]=1/A
   if mode=='reset_cursor':cursor=0;digest=ZERO;reset=True
  if not sleep:
   # Body receives previous tick's outgoing packet; acts on its current context.
   if pending is not None:
    n,a=pending;actual=int(w['truth'][t,w['ids'][t,n]]);success=a==actual;acted=True
    need[n]=max(0,need[n]-(.52 if success else -.06))
    obs=success ^ bool(w['noise'][t]<.05)
    feedback=(int(n),int(a),int(obs))
   # The packet carries a quantized bodily state, resonant routing result and action outcome.
   # The route is obtained from the 64-mode region bank, not from truth labels.
   bank=1 if t>=WAKE and mode!='intact' else 0
   slots=w['routes'][bank][t].copy()
   if bank and mode!='unaligned':slots=w['align'][slots]
   route_ok=bool(np.all(slots==w['old'][w['ids'][t]]))
   quant=np.clip(np.round(need*100),0,65535).astype(int)
   fb=feedback if feedback is not None else (255,255,255)
   raw=struct.pack('>3H3B3B',*quant,*slots,*fb);packet(t,0,raw);sensors[t]=raw
   # Mind sees one-tick-old sensory packet. Stale control adds 12 ticks after wake.
   lag=13 if mode=='stale' and t>=WAKE else 1
   incoming=sensors.get(t-lag)
   if incoming is not None:
    values=struct.unpack('>3H3B3B',incoming);ns=np.array(values[:3])/100;rs=np.array(values[3:6]);n0,a0,o=values[6:]
    belief=.995*belief+.005/A
    if n0!=255:
     s=rs[n0];like=np.full(A,.05 if o else .95);like[a0]=.95 if o else .05
     post=belief[s]*like;belief[s]=post/post.sum()
    n=int(ns.argmax());a=int(belief[rs[n]].argmax());pending=(n,a);packet(t,1,struct.pack('>2B',n,a))
   else:pending=None
  trace.append([np.mean(need**2),need.mean(),acted,success,route_ok])
 a=np.asarray(trace);out={}
 for label,z in [('before',a[100:SLEEP]),('wake_40',a[WAKE:WAKE+40]),('wake_100',a[WAKE:WAKE+100]),('pre_change',a[WAKE:CHANGE]),('change_100',a[CHANGE:CHANGE+100]),('late',a[-100:])]:
  out[label]={'rms':float(np.sqrt(z[:,0].mean())),'accuracy':float(z[:,3].sum()/max(1,z[:,2].sum())),'route_accuracy_all_three':float(z[:,4].mean())}
 out['lineage']={'linked':bool(last_pre==first_post),'before':last_pre,'after':first_post,'final_cursor':cursor,'packets':packet_count,'final_hash':digest.hex()}
 return out,a

def main():
 rows=[];traces=[]
 for seed in SEEDS:
  w=world(seed);rr={};tt={}
  for m in MODES:rr[m],tt[m]=run(w,m)
  rows.append(rr);traces.append(tt)
 def summary(rows):
  return {m:{**{ph:{k:float(np.mean([r[m][ph][k] for r in rows])) for k in ['rms','accuracy','route_accuracy_all_three']} for ph in ['before','wake_40','wake_100','pre_change','change_100','late']},'lineage_link_rate':float(np.mean([r[m]['lineage']['linked'] for r in rows]))} for m in MODES}
 results={'settings':{'steps':T,'seeds':SEEDS,'sleep':[SLEEP,WAKE],'change':CHANGE,'transport':'one tick each direction; stale control extra 12 ticks after waking; ideal bytes, no RF','remap':'newly trained Bank; known anchor patterns calibrate permutation','sleep':'no packets or actions, 12% ordinary load','lineage':'SHA256 previous digest + sequence + time + direction + payload; checkpoint retained except reset_cursor','limitations':'simulated body and coupled-mode memory routing; Bayesian decision state; no physical field or independent center'},'primary':summary(rows[:16]),'replication':summary(rows[16:]),'per_seed':rows}
 (P/'circumpunct_persistent_center_79_results.json').write_text(json.dumps(results,indent=2))
 for split in ['primary','replication']:
  print(split)
  for m,v in results[split].items():print(m,'wake40',round(v['wake_40']['rms'],3),'wake acc',round(v['wake_40']['accuracy'],3),'change',round(v['change_100']['rms'],3),'late',round(v['late']['accuracy'],3),'lineage',v['lineage_link_rate'])
 fig,ax=plt.subplots(1,2,figsize=(12,4.6));labels=['Intact','Aligned replacement','Unaligned replacement','Memory reset','Cursor reset','Stale input']
 for m,label in zip(MODES,labels):
  y=np.mean([tr[m][:,1] for tr in traces[:16]],axis=0);ax[0].plot(np.arange(T-14)+7,np.convolve(y,np.ones(15)/15,'valid'),label=label)
 ax[0].axvspan(SLEEP,WAKE,alpha=.13,color='gray');ax[0].axvline(CHANGE,ls=':',color='black');ax[0].set(xlabel='Time step',ylabel='Mean unmet need (15-step average)',title='Sleep, replacement and environmental change');ax[0].legend(fontsize=7)
 x=np.arange(len(MODES));r=results['primary'];ax[1].bar(x-.18,[r[m]['wake_40']['accuracy'] for m in MODES],.36,label='First 40 wake steps');ax[1].bar(x+.18,[r[m]['late']['accuracy'] for m in MODES],.36,label='Last 100 steps');ax[1].set_xticks(x,labels,rotation=30,ha='right');ax[1].set(ylim=(0,1),ylabel='Correct action fraction',title='Functional recovery');ax[1].legend(fontsize=8);fig.tight_layout();fig.savefig(P/'circumpunct_persistent_center_79.png',dpi=160)
if __name__=='__main__':main()
