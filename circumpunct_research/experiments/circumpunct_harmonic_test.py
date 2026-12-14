"""Experiment 8: harmonic cross-scale coupling. Dimensionless, preassigned bands.
Run: python circumpunct_harmonic_test.py. Outputs JSON and PNG beside script."""
import numpy as np, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).parent
S=16; M=3; N=16; dt=.025; STEPS=7200; KIN=1.15; DOWN=.85; UP=.55; BASE=1.
n=np.arange(1,4); modes=['readout','harmonic','ordinary','shuffled','direct','detuned harmonic','detuned readout']
rngs=[np.random.default_rng(i+810) for i in range(S)]
# Distinct, deliberately near-commensurate natural frequency bands; groups not discovered.
om=np.array([n[:,None]+np.array([-.16,.23,-.24])[:,None]+r.uniform(-.12,.12,(M,N)) for r in rngs]);init=np.array([r.uniform(-np.pi,np.pi,(M,N)) for r in rngs]);reset=np.array([r.uniform(-np.pi,np.pi,(M,N)) for r in rngs]);mask=np.zeros((S,M,N),bool)
for s,r in enumerate(rngs):mask[s].flat[r.choice(M*N,M*N//4,replace=False)]=True
perms=np.array([r.choice([[2,3,1],[3,1,2],[3,2,1],[2,1,3],[1,3,2]]) for r in rngs]);

def run(mode):
 w=om.copy();h=np.broadcast_to(n,(S,M)).copy()
 if mode.startswith('detuned'):w+=np.array([0,1.25,-1.25])[None,:,None]
 if mode=='ordinary':h[:]=1
 if mode=='shuffled':h=perms.copy()
 th=init.copy();p=np.zeros(S);samples={'pre':[],'post':[]};trace=[]
 for k in range(STEPS):
  if k==STEPS//2:th[mask]=reset[mask]
  z=np.exp(1j*th);Z=z.mean(axis=2);ph=np.angle(Z);target=np.exp(1j*h*p[:,None]);
  dp=BASE+UP*np.imag(Z*target.conj()).mean(1)
  v=w+KIN*np.imag(Z[:,:,None]*z.conj())
  if mode in ('harmonic','ordinary','shuffled','detuned harmonic'):
   v+=DOWN*np.imag(target[:,:,None]*z.conj())
  elif mode=='direct':
   # Direct coupling between group phases, same maximum added torque per oscillator.
   torque=np.zeros((S,M))
   for i in range(M):
    for j in range(M):
     if i!=j:torque[:,i]+=np.abs(Z[:,j])*np.sin(n[i]*ph[:,j]-n[j]*ph[:,i])/(M-1)
   v+=DOWN*torque[:,:,None]
  th+=dt*v;p+=dt*dp
  if k%8==0:
   z=np.exp(1j*th);Z=z.mean(2)
   if 2400<=k<3600:samples['pre'].append((th.copy(),Z.copy(),p.copy()))
   if 6000<=k:samples['post'].append((th.copy(),Z.copy(),p.copy()))
   if k%40==0:trace.append([k*dt,np.abs(Z).mean(1).tolist()])
 def metrics(seq):
  ths,Z,ps=map(np.array,zip(*seq));phase=np.unwrap(np.angle(Z),axis=0);T=(len(seq)-1)*8*dt;freq=(phase[-1]-phase[0])/T
  pairC=[];pairL=[]
  for i,j in [(0,1),(0,2),(1,2)]:
   c=abs(np.exp(1j*(n[j]*phase[:,:,i]-n[i]*phase[:,:,j])).mean(0));err=abs(freq[:,i]/n[i]-freq[:,j]/n[j]);pairC.append(c);pairL.append((c>.9)&(err<.025))
  inner=abs(Z).mean((0,2));locked=np.array(pairL).mean(0);spread=np.ptp(freq,axis=1);alllock=np.array(pairL).all(0);well=(inner>.9)&alllock&(spread>1.5)
  return dict(inner=inner.tolist(),pair_coherence=np.array(pairC).mean(0).tolist(),pair_locked=locked.tolist(),all_locked=alllock.tolist(),frequency_spread=spread.tolist(),freq=freq.tolist(),joint=well.tolist(),parent_alignment=abs(np.exp(1j*(phase-n[None,None,:]*ps[:,:,None])).mean(0)).mean(1).tolist())
 return dict(mode=mode,pre=metrics(samples['pre']),post=metrics(samples['post']),trace=trace)

def main():
 results=[]
 for mode in modes:
  r=run(mode);results.append(r);print(mode, {k:round(np.mean(r['post'][k]),3) for k in ['inner','pair_coherence','pair_locked','all_locked','frequency_spread','joint']},'freq',np.mean(r['post']['freq'],axis=0),flush=True)
 (P/'circumpunct_harmonic_results.json').write_text(json.dumps(dict(parameters=dict(seeds=S,groups=M,parts=N,dt=dt,steps=STEPS,internal=KIN,up=UP,down=DOWN),results=results),indent=1))
 fig,ax=plt.subplots(1,2,figsize=(11,4.8),constrained_layout=True)
 labels=['Readout','Harmonic','Ordinary','Shuffled','Direct','Detuned H','Detuned R'];x=np.arange(len(modes));
 for j,key in enumerate(['pair_locked','joint']):ax[0].bar(x+(j-.5)*.36,[np.mean(r['post'][key])*100 for r in results],.36,label=['Locked pairs','All 3 + coherence + distinction'][j])
 ax[0].set(xticks=x,xticklabels=labels,ylabel='Post-reset success (%)',ylim=(0,105));ax[0].tick_params(axis='x',rotation=35);ax[0].legend(fontsize=8)
 for i,r in enumerate(results):
  f=np.array(r['post']['freq']);ax[1].errorbar(np.arange(1,4)+.035*(i-3),f.mean(0),yerr=f.std(0),fmt='o-',label=labels[i],alpha=.75)
 ax[1].set(xticks=[1,2,3],xlabel='Designated harmonic',ylabel='Measured frequency (rad/time)');ax[1].legend(fontsize=7);fig.suptitle('Experiment 8 | harmonic integration after a 25% phase reset');fig.savefig(P/'circumpunct_harmonic_test.png',dpi=170)
if __name__=='__main__':main()
