"""Experiment 116: classical damped vibrating string, attached resonators and learned surface springs.
Standalone reduced mechanical analog; frequency queries are supplied, not learned from semantic content.
Run: OPENBLAS_NUM_THREADS=1 python circumpunct_harmonic_116.py
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np, json
from pathlib import Path
from scipy.linalg import solve
from scipy.integrate import solve_ivp
O=Path(__file__).parent
N=36; M=12; K=N+M
POL=['isolated','uniform','shuffled','learned']

def spring(A,i,j,k):
 A[i,i]+=k;A[j,j]+=k;A[i,j]-=k;A[j,i]-=k

def model(freq,attach,weights,stiffness):
 A=np.zeros((K,K)); gamma=np.r_[np.full(N,.055),np.full(M,.025)]
 for i,k in enumerate(stiffness[1:-1]):spring(A,i,i+1,k)
 A[0,0]+=stiffness[0];A[N-1,N-1]+=stiffness[-1]
 for j in range(M):
  A[N+j,N+j]+=freq[j]**2
  spring(A,int(attach[j]),N+j,.045)
 for i in range(M):
  for j in range(i+1,M):
   if weights[i,j]>0:spring(A,N+i,N+j,weights[i,j])
 return A,gamma

def response(A,gamma,w):
 # unit sinusoidal force at present end, physical reciprocity from symmetric stiffness
 force=np.zeros(K);force[0]=1
 return solve(A-np.eye(K)*w*w+1j*w*np.diag(gamma),force,assume_a='gen')

def energies(A,gamma,w):return w*w*abs(response(A,gamma,w)[N:])**2/4

def metrics(A,gamma,freq,partner,queries,pairs):
 r=[];p=[]; assoc=[];fra=[];leak=[];base=[];spectrum=[]
 for j,w in queries:
  e=energies(A,gamma,w);rank=np.argsort(e);r.append(rank[-1]==j);assoc.append(rank[-2]==partner[j] if rank[-1]==j else False)
  fra.append(e[partner[j]]/max(e.sum()-e[j],1e-30));leak.append(e[partner[j]]/max(e.sum(),1e-30));base.append(e[j]/e.sum());spectrum.append(e.tolist())
 for i,j,w,v in pairs:
  # same total time-averaged force power as one tone; distinct frequencies
  e=(energies(A,gamma,w)+energies(A,gamma,v))/2
  p.append(set(np.argsort(e)[-2:])=={i,j})
 return dict(single=float(np.mean(r)),pair=float(np.mean(p)),joint_association=float(np.mean(assoc)),partner_share_offtarget=float(np.mean(fra)),partner_share_total=float(np.mean(leak)),target_share=float(np.mean(base)))

def seed_run(seed,kind):
 rng=np.random.default_rng(seed);freq=rng.permutation(np.linspace(.72,2.9,M));order=np.argsort(freq)
 attach=np.repeat([5,17,29],4);rng.shuffle(attach);stiffness=25*rng.uniform(.97,1.03,N+1)
 if kind=='near':pairs0=order.reshape(-1,2)
 else:pairs0=rng.permutation(M).reshape(-1,2)
 partner=np.zeros(M,int)
 for i,j in pairs0:partner[i]=j;partner[j]=i
 counts=np.zeros((M,M));correct=0
 for _ in range(120):
  if rng.random()<.85:i,j=pairs0[rng.integers(6)];correct+=1
  else:i,j=rng.choice(M,2,replace=False)
  counts[i,j]+=1;counts[j,i]+=1
 # Greedy disjoint matching from co-occurrence only, no labels used
 learned=np.zeros((M,M));used=set();learn_pairs=[]
 for _,i,j in sorted([(counts[i,j],i,j) for i in range(M) for j in range(i+1,M)],reverse=True):
  if i in used or j in used:continue
  used.update((i,j));learn_pairs.append((i,j));learned[i,j]=learned[j,i]=.10
 perm=rng.permutation(M);shuffled=learned[np.ix_(perm,perm)];uniform=(np.ones((M,M))-np.eye(M))*.10/(M-1)
 # All surface controls have the same sum of spring strengths, except absent surface.
 weights={'isolated':np.zeros((M,M)),'uniform':uniform,'shuffled':shuffled,'learned':learned}
 result={}; example={}
 # pre-generated identical queries for all architectures; no calibration from test data
 for mode in ('exact','jitter'):
  sd=0 if mode=='exact' else .045
  queries=[(j,float(freq[j]+rng.normal(0,sd))) for j in range(M) for _ in range(5)]
  qp=[]
  for _ in range(60):
   i,j=rng.choice(M,2,replace=False);w=freq[i]+rng.normal(0,sd);v=freq[j]+rng.normal(0,sd)
   qp.append((int(i),int(j),float(w),float(v)))
  for pol in POL:
   A,gamma=model(freq,attach,weights[pol],stiffness)
   result.setdefault(pol,{})[mode]=metrics(A,gamma,freq,partner,queries,qp)
   if mode=='exact':example[pol]=[ (energies(A,gamma,w)/energies(A,gamma,w).sum()).tolist() for w in freq ]
 return result,dict(freq=freq.tolist(),attach=attach.tolist(),partners=partner.tolist(),learned_pairs=learn_pairs,learned_edge_accuracy=sum(partner[i]==j for i,j in learn_pairs)/6,stiffness=stiffness.tolist(),response=example), (freq,attach,weights,stiffness)

def transient(config):
 freq,attach,weights,stiffness=config; A,g=model(freq,attach,weights['learned'],stiffness);w=freq[0];force=np.zeros(K);force[0]=1
 # independent time integration, starting at rest, including input and damping ledgers
 def fun(t,y):
  x=y[:K];v=y[K:2*K];f=force*np.cos(w*t);return np.r_[v,f-A@x-g*v,np.dot(v,f),np.dot(g*v,v)]
 periods=220;end=periods*2*np.pi/w;times=np.linspace(end-12*2*np.pi/w,end,1201)
 s=solve_ivp(fun,(0,end),np.zeros(2*K+2),t_eval=times,rtol=2e-7,atol=1e-9,method='DOP853')
 assert s.success
 x=s.y[:K,-1];v=s.y[K:2*K,-1];energy=(v@v+x@A@x)/2; inp=s.y[-2,-1];loss=s.y[-1,-1]
 v=s.y[K+N:2*K];measured=np.trapz(v*v/2,times,axis=1)/(times[-1]-times[0]);pred=energies(A,g,w)
 return dict(target=0,frequency=float(w),relative_branch_kinetic_error=float(np.linalg.norm(measured-pred)/np.linalg.norm(pred)),energy_balance_relative_error=float(abs(inp-loss-energy)/max(abs(inp),1e-12)),input_work=float(inp),damping_loss=float(loss),stored_energy=float(energy),time=float(end),reciprocity_error=float(np.max(abs(A-A.T))))

def main():
 seeds=list(range(11600,11624));allr={};ex={};cfg=None
 for kind in ('near','random'):
  allr[kind]=[]
  for seed in seeds:
   r,e,c=seed_run(seed,kind);allr[kind].append(dict(seed=seed,metrics=r,learned_edge_accuracy=e['learned_edge_accuracy']))
   if seed==seeds[0]:ex[kind]=e;cfg=c if kind=='near' else cfg
  print('done',kind,flush=True)
 def agg(rows):return {p:{m:{k:float(np.mean([r['metrics'][p][m][k] for r in rows])) for k in rows[0]['metrics'][p][m]} for m in ('exact','jitter')} for p in POL}
 out={'primary_seeds':seeds[:16],'replication_seeds':seeds[16:],'conditions':{k:{'primary':agg(v[:16]),'replication':agg(v[16:]),'learned_edge_accuracy':float(np.mean([r['learned_edge_accuracy'] for r in v])),'per_seed':v} for k,v in allr.items()},'time_domain_check':transient(cfg),'queries_per_configuration':{'single':120,'two_tone':120}}
 (O/'circumpunct_harmonic_116_results.json').write_text(json.dumps(out,indent=2));(O/'circumpunct_harmonic_116_example.json').write_text(json.dumps(ex,indent=2))
 for k,d in out['conditions'].items():
  print(k,'edge accuracy',d['learned_edge_accuracy'])
  for p in POL:
   print(p, {m:{k:round(v,4) for k,v in d['primary'][p][m].items()} for m in ('exact','jitter')}, 'rep exact', {k:round(v,4) for k,v in d['replication'][p]['exact'].items()})
 print('time check',out['time_domain_check'])
if __name__=='__main__':main()
