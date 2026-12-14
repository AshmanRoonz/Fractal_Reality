import numpy as np
N=8; K=100.; T=240; trials=200
rng=np.random.default_rng(20261202)
# All strategies see the same demand and start with identical stocks.
demand=np.maximum(.05, rng.normal([.24,.30],[.045,.055],size=(trials,T,N,2)))
# random extra internal demands for an individual, lasting 10 steps
for j in range(trials):
 for t in (30,110,180):
  a=rng.integers(N); d=rng.integers(2); demand[j,t:t+10,a,d]+=.18
scenarios={'Stable':np.full(T,.24),'Temporary shock':np.where((np.arange(T)>=70)&(np.arange(T)<110),.13,.24),'Persistent scarcity':np.where(np.arange(T)>=70,.13,.24)}
def sim(rates,policy,quota=.60):
 C=np.full(trials,70.); B=np.broadcast_to([3.,3.5],(trials,N,2)).copy(); caps=np.array([5.,5.]); target=np.array([3.,3.5]); misses=np.zeros((trials,2)); reqtotal=np.zeros((trials,2)); lows=np.full(trials,70.); path=[]; wasted=np.zeros(trials); initial=C+B.sum((1,2)); gen=np.zeros(trials); consumed=np.zeros(trials)
 for t,r in enumerate(rates):
  D=demand[:,t]; regen=r*C*(1-C/K); gen+=regen; available=C+regen
  need=np.maximum(0,D+.4*(target-B)); s=need.sum(2)
  if policy=='max': budget=np.full_like(s,1.5)
  elif policy=='fixed': budget=np.full_like(s,quota)
  elif policy=='local': budget=np.minimum(1.5,s)
  elif policy=='cross': budget=np.minimum(np.minimum(1.5,s),(.65*C/60)[:,None])
  else: raise ValueError(policy)
  # fixed and max can fill stocks even if target reached; fallback split on demand
  weights=np.divide(need,s[:,:,None],out=D/D.sum(2,keepdims=True),where=s[:,:,None]>1e-12)
  total=budget.sum(1); actual=budget*np.minimum(1,available/np.maximum(total,1e-12))[:,None]
  harvest=actual[:,:,None]*weights
  C=available-actual.sum(1); lows=np.minimum(lows,C)
  pre=B+harvest; met=np.minimum(pre,D); miss=D-met; misses+=miss.sum(1); reqtotal+=D.sum(1); consumed+=met.sum((1,2)); post=pre-met; waste=np.maximum(post-caps,0); wasted+=waste.sum((1,2)); B=np.minimum(post,caps)
  path.append([C.mean(),B[:,:,0].mean(),B[:,:,1].mean()])
 err=np.max(abs(C+B.sum((1,2))-(initial+gen-consumed-wasted)))
 return {'partmiss':100*np.mean(misses[:,0]/reqtotal[:,0]),'selfmiss':100*np.mean(misses[:,1]/reqtotal[:,1]),'Cmin':lows.mean(),'Cend':C.mean(),'Bend':B.mean((0,1)),'waste':wasted.mean(),'err':err,'path':np.array(path)}
for name,rates in scenarios.items():
 print(name)
 for policy in ('max','fixed','local','cross'):
  z=sim(rates,policy); print(policy,{k:np.round(v,4) for k,v in z.items() if k!='path'})
  if name=='Temporary shock': print('path',[(t,np.round(z['path'][t],2).tolist()) for t in (0,69,89,109,139,179,239)])
print('fixed sweep temporary shock')
for q in [.45,.50,.54,.56,.58,.60,.62,.65,.70,.75,.8]:
 z=sim(scenarios['Temporary shock'],'fixed',q); print(q,round(z['partmiss'],3),round(z['selfmiss'],3),round(z['Cmin'],3),round(z['Cend'],3))
print('finer fixed quota sweep, temporary shock')
for q in np.arange(.48,.541,.005):
 z=sim(scenarios['Temporary shock'],'fixed',float(q)); print(round(q,3),round(z['partmiss'],3),round(z['selfmiss'],3),round(z['Cend'],2))
print('mean total maintenance demand per step:',demand.sum((2,3)).mean())
