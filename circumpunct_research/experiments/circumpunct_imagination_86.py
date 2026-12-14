"""Experiment 86: model predictive control with resonant context and delayed rebound."""
import itertools,json
from pathlib import Path
import numpy as np
from circumpunct_fractal_memory_76 import Bank,make_patterns
O=Path(__file__).resolve().parent; T=500; C=250; TRAIN=140
A=np.array([[.88,.65],[0,.75]]); cost=np.array([0,.025,.13]); limit=.8
modes={'H1':(1,True,False),'H3':(3,True,False),'H5':(5,True,False),'H5 frozen':(5,False,False),'H5 oracle':(5,True,True)}
seq={h:np.array(list(itertools.product(range(3),repeat=h))) for h in [1,3,5]}
periods={'before':(175,250),'early':(250,310),'late':(400,500)}
def loss(x,a):return x*x+4*np.maximum(abs(x)-limit,0)**2+cost[a]
def world(seed):
 r=np.random.default_rng(seed);p=make_patterns(r,8);b=Bank(4)
 for _ in range(5):
  for j in r.permutation(8):b.learn(p[j])
 # First 140 training steps cover all contexts; later contexts change every 25 steps.
 f=np.r_[np.repeat(r.permutation(4),35),np.repeat(r.integers(0,4,15),25)][:T];ids=2*f+r.integers(0,2,T)
 mask=np.zeros((T,64),bool)
 for m in mask:m[r.choice(64,16,False)]=1
 cue=p[ids]*mask;cue[r.random(cue.shape)<.1]*=-1
 _,s=b.recall(cue);full=b.choose(p);mapping=np.array([np.bincount((np.arange(8)//2)[full==j],minlength=4).argmax() if np.any(full==j) else -1 for j in range(4)])
 e=np.zeros((4,3,2));e[:,:,0]=r.uniform(.24,.38,4)[:,None];e[:,1,0]-=r.uniform(.64,.76,4);e[:,1,1]=r.uniform(.36,.44,4);e[:,2,0]-=r.uniform(.36,.46,4);e[:,2,1]=-r.uniform(.035,.065,4)
 ch=e[:,[0,2,1],:].copy();ch[:,:,0]+=.025
 return f,s,e,ch,r.normal(0,[.045,.015],(T,2)),r.integers(0,3,T),r.random(T),float(np.mean(mapping[s]==f))
def choose(x,e,h):
 a=seq[h];y=np.broadcast_to(x,(len(a),2)).copy();v=np.zeros(len(a))
 for i in range(h):
  u=a[:,i];y=y@A.T+e[u];v+=loss(y[:,0],u)
 return int(a[np.argmin(v),0])
def run(w,m):
 f,s,e,ch,n,ra,expl,_=w;h,adapt,oracle=modes[m];est=np.zeros((4,3,2));cnt=np.zeros((4,3));x=np.zeros(2);rows=[]
 for t in range(T):
  true=(e if t<C else ch)[f[t]];k=s[t];off=true if oracle else est[k].copy();a=int(ra[t]) if t<TRAIN or (not oracle and expl[t]<.06) else choose(x,off,h)
  pred=A@x+off[a];y=A@x+true[a]+n[t]
  if t<C or adapt:
   cnt[k,a]+=1;est[k,a]+=max(.16,1/cnt[k,a])*(y-A@x-est[k,a])
  rows.append([t,*y,a,float(loss(y[0],a)),float((y[0]-pred[0])**2)]);x=y
 ar=np.array(rows);out={}
 for key,(lo,hi) in periods.items():
  q=ar[lo:hi];out[key]={'rms':float(np.sqrt(np.mean(q[:,1]**2))),'harm':float(np.mean(abs(q[:,1])>limit)),'cost':float(q[:,4].mean()),'prediction_rmse':float(np.sqrt(q[:,5].mean())),'action1':float(np.mean(q[:,3]==1)),'action2':float(np.mean(q[:,3]==2))}
 return out,ar

def avg(v):return {k:avg([r[k] for r in v]) for k in v[0]} if isinstance(v[0],dict) else float(np.mean(v))
def main():
 out={};tr={}
 for split,seeds in [('primary',range(20)),('replication',range(1000,1010))]:
  ws=[world(s) for s in seeds];d={}
  for m in modes:
   rr=[run(w,m) for w in ws];d[m]=[r[0] for r in rr]
   if split=='primary':tr[m]=rr[0][1].tolist()
  out[split]={'recognition':float(np.mean([w[-1] for w in ws])),'mean':{m:avg(v) for m,v in d.items()},'per_seed':d}
  print(split,'recognition',out[split]['recognition'])
  for m,v in out[split]['mean'].items():print(m,[(p,{k:round(z,4) for k,z in v[p].items()}) for p in periods])
 out['settings']={'steps':T,'training':TRAIN,'change':C,'primary_seeds':20,'replication_seeds':10,'exploration':.06,'threshold':limit,'A':A.tolist(),'cost':cost.tolist(),'notes':'Same initial random training, noise and exploration for learned policies, online models diverge from different actions. Exact state sensing, known passive dynamics, current inferred context held fixed over planning horizon. Oracle knows true current parameters, not future noise/context. Frozen learns until 250. Harm means synthetic threshold crossing, not actual injury. Per-seed RMS averaged.'}
 (O/'circumpunct_imagination_86_results.json').write_text(json.dumps(out,indent=2));(O/'circumpunct_imagination_86_trace.json').write_text(json.dumps({'columns':['t','body','rebound','action','loss','squared_prediction_error'],'traces':tr}))
 import matplotlib.pyplot as plt
 d=out['primary']['mean'];fig,ax=plt.subplots(2,2,figsize=(11,8),layout='constrained');x=np.arange(len(modes))
 for a,k,title in [(ax[0,0],'rms','Bodily RMS deviation'),(ax[0,1],'harm','Fraction outside operating range'),(ax[1,0],'cost','Realized stage cost')]:
  for j,p in enumerate(periods):a.bar(x+(j-1)*.24,[d[m][p][k] for m in modes],.24,label=p)
  a.set_xticks(x,list(modes),rotation=20,ha='right');a.set_title(title);a.legend();a.grid(axis='y',alpha=.2)
 for m in ['H1','H5','H5 frozen']:
  q=np.array(tr[m]);ax[1,1].plot(q[:,0],q[:,1],label=m,alpha=.85)
 ax[1,1].axhline(limit,ls=':',color='gray');ax[1,1].axhline(-limit,ls=':',color='gray');ax[1,1].axvline(C,ls='--',color='gray');ax[1,1].set_xlim(175,500);ax[1,1].set_title('Example trajectory');ax[1,1].legend();fig.suptitle('Experiment 86 | Internal simulation and delayed effects');fig.savefig(O/'circumpunct_imagination_86.png',dpi=150);plt.close(fig)
if __name__=='__main__':main()
