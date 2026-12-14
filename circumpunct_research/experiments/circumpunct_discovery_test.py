"""Experiment 9: blind frequency clustering and harmonic fitting, then intervention.
Synthetic benchmark. Run with numpy and matplotlib. Not a test of spontaneous origin of frequency bands.
"""
import itertools,json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).parent
N=48; S=32; DT=.04; STEPS=3600; GAP=.16; FIT=.045; KIN=1.15; DOWN=.85; UP=.55
RATIOS=np.array(list(itertools.combinations(range(1,5),3)))
MODES=['readout','discovered','ordinary','shuffled','direct']
KINDS=['harmonic','band_null','uniform_null']

def generate(seed,kind):
 r=np.random.default_rng(seed+9000); truth=RATIOS[seed%len(RATIOS)] if kind=='harmonic' else None
 if kind=='harmonic': mu=r.uniform(.8,1.2)*truth*(1+r.uniform(-.035,.035,3))
 elif kind=='band_null':
  while True:
   mu=np.sort(r.uniform(.7,4.8,3))
   if min(np.diff(mu))>.48:break
 else:mu=None
 sizes=r.multinomial(N-24,[1/3]*3)+8
 w=r.uniform(.7,4.8,N) if mu is None else np.concatenate([m+r.uniform(-.055,.055,n) for m,n in zip(mu,sizes)])
 w=w[r.permutation(N)]; th=r.uniform(-np.pi,np.pi,N);reset=r.uniform(-np.pi,np.pi,N);mask=np.zeros(N,bool);mask[r.choice(N,N//4,replace=False)]=True
 obs=w+(r.normal(0,.03,N)-r.normal(0,.03,N))/12
 return w,th,reset,mask,obs,truth

def discover(obs):
 order=np.argsort(obs);groups=np.split(order,np.where(np.diff(obs[order])>GAP)[0]+1)
 if len(groups)!=3 or min(map(len,groups))<5:return None
 f=np.array([obs[g].mean() for g in groups]);a=RATIOS/f;bs=a.sum(1)/(a*a).sum(1);errors=np.sqrt(((1-bs[:,None]*a)**2).mean(1));i=errors.argmin();idx=np.empty(N,int)
 for j,g in enumerate(groups):idx[g]=j
 return idx,f,RATIOS[i],float(bs[i]),float(errors[i])

def evolve(inputs,mode):
 w,th,reset,mask,idx,n,base=map(np.array,zip(*inputs));th=th.copy();p=np.zeros(len(w));h=n.copy()
 if mode=='ordinary':h[:]=1
 if mode=='shuffled':h=np.roll(h,1,axis=1)
 group=np.eye(3)[idx]; weights=group/group.sum(1)[:,None,:]; b=np.arange(len(w))[:,None]; samples=[]
 for k in range(STEPS):
  if k==STEPS//2:th[mask]=reset[mask]
  z=np.exp(1j*th);Z=np.einsum('bi,bij->bj',z,weights);target=np.exp(1j*h*p[:,None]);dp=base+UP*np.imag(Z*target.conj()).mean(1)
  v=w+KIN*np.imag(Z[b,idx]*z.conj())
  if mode in ('discovered','ordinary','shuffled'):v+=DOWN*np.imag(target[b,idx]*z.conj())
  elif mode=='direct':
   ph=np.angle(Z);torque=(np.abs(Z)[:,None,:]*np.sin(n[:,:,None]*ph[:,None,:]-n[:,None,:]*ph[:,:,None])).sum(2)/2;v+=DOWN*torque[b,idx]
  th+=DT*v;p+=DT*dp
  if k>=STEPS-800 and k%10==0:samples.append(np.einsum('bi,bij->bj',np.exp(1j*th),weights))
 Z=np.array(samples);ph=np.unwrap(np.angle(Z),axis=0);freq=(ph[-1]-ph[0])/((len(Z)-1)*10*DT)
 c=[];err=[]
 for i,j in [(0,1),(0,2),(1,2)]:
  c.append(abs(np.exp(1j*(n[None,:,j]*ph[:,:,i]-n[None,:,i]*ph[:,:,j])).mean(0)));err.append(abs(freq[:,i]/n[:,i]-freq[:,j]/n[:,j]))
 c=np.array(c).T;err=np.array(err).T;inner=np.abs(Z).mean((0,2));success=(inner>.9)&(c.min(1)>.9)&(err.max(1)<.025)&(np.diff(freq,axis=1).min(1)>.3)
 return [dict(success=bool(success[i]),inner=float(inner[i]),pair_coherence=c[i].tolist(),errors=err[i].tolist(),frequencies=freq[i].tolist()) for i in range(len(w))]

def main():
 records=[]
 for kind in KINDS:
  inputs=[];accepted=[];rows=[]
  for seed in range(S):
   w,th,reset,mask,obs,truth=generate(seed,kind);d=discover(obs);r=dict(kind=kind,seed=seed,truth=None if truth is None else truth.tolist(),found=d is not None,accepted=False);rows.append(r)
   if d is None:continue
   idx,f,n,b,err=d;r.update(estimated=n.tolist(),means=f.tolist(),base=b,fit_error=err,sizes=np.bincount(idx).tolist(),accepted=bool(err<FIT))
   if r['accepted']:accepted.append(r);inputs.append((w,th,reset,mask,idx,n,b));r['runs']={}
  if inputs:
   for mode in MODES:
    for r,out in zip(accepted,evolve(inputs,mode)):r['runs'][mode]=out
  records+=rows
  print(kind,'groups',sum(r['found'] for r in rows),'accepted',len(accepted),'exact',sum(r['estimated']==r['truth'] for r in accepted),'modes',{m:sum(r['runs'][m]['success'] for r in accepted) for m in MODES},flush=True)
 (P/'circumpunct_discovery_results.json').write_text(json.dumps(dict(parameters=dict(seeds=S,N=N,dt=DT,steps=STEPS,gap=GAP,max_harm=4,fit_max=FIT,internal=KIN,down=DOWN,up=UP),records=records),indent=1))
 fig,ax=plt.subplots(1,2,figsize=(11,4.6),layout='constrained');x=np.arange(3)
 ax[0].bar(x-.18,[sum(r['kind']==k and r['found'] for r in records) for k in KINDS],.36,label='3 groups found');ax[0].bar(x+.18,[sum(r['kind']==k and r['accepted'] for r in records) for k in KINDS],.36,label='Harmonic fit accepted');ax[0].set(xticks=x,xticklabels=['Harmonic bands','Random bands','Uniform random'],ylim=(0,34),ylabel='Trials out of 32',title='Discovery before feedback');ax[0].legend(fontsize=8)
 x=np.arange(len(MODES));
 for j,(k,label) in enumerate(zip(KINDS[:2],['Planted harmonic bands','Accepted random bands'])):
  rows=[r for r in records if r['kind']==k and r['accepted']];ax[1].bar(x+(j-.5)*.36,[100*np.mean([r['runs'][m]['success'] for r in rows]) if rows else 0 for m in MODES],.36,label=f'{label} (n={len(rows)})')
 ax[1].set(xticks=x,xticklabels=MODES,ylim=(0,105),ylabel='Post-reset success (%)',title='Intervention after discovery');ax[1].tick_params(axis='x',rotation=25);ax[1].legend(fontsize=8);fig.suptitle('Experiment 9 | Blind harmonic discovery and controlled feedback');fig.savefig(P/'circumpunct_discovery_test.png',dpi=170)
if __name__=='__main__':main()
