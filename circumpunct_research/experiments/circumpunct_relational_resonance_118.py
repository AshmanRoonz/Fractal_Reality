import numpy as np, json, pathlib, itertools
P=pathlib.Path(__file__).parent
N=512; PREFIX=96; TRAIN=40; VALID=16; TEST=64; SEEDS=24
KINDS=['modulation','harmonic','independent','reversal','noise']
METHODS=['independent','frozen_relation','adaptive_relation','oracle_relation']

def generate(seed,kind):
 r=np.random.default_rng(seed); m=int(r.integers(19,33)); c=int(r.integers(88,111)); d=int(r.integers(161,184))
 if kind=='harmonic':
  m=int(r.integers(25,36)); c=int(r.integers(96,118)); bins=np.array([m,c,2*m,3*m,d]); edges=[(0,0,2),(0,2,3)]; amps=np.array([.35,.27,.15,.12,.08])
 else:
  bins=np.array([m,c,c-m,c+m,d]); edges=[(1,0,2),(1,0,3)]; amps=np.array([.30,.35,.13,.13,.08])
 t=np.arange(N); E=np.exp(2j*np.pi*t[:,None]*bins/N); Z=[]; Y=[]; LAT=[]
 for w in range(TRAIN+VALID+TEST):
  ph=r.uniform(-np.pi,np.pi,5); a=amps*r.uniform(.85,1.05,5)
  if kind in ['modulation','reversal','harmonic']:
   flip=np.pi if kind=='reversal' and w>=TRAIN+VALID+TEST//2 else 0
   if kind=='harmonic':ph[2]=2*ph[0]+.35;ph[3]=3*ph[0]-.45
   else:ph[2]=ph[1]-ph[0]+.35+flip;ph[3]=ph[1]+ph[0]-.45+flip
  z=a*np.exp(1j*ph); z*=0 if kind=='noise' else 1
  v=np.real(E@z); y=2*(r.random(N)<(1+v)/2)-1
  Z.append(z);Y.append(y);LAT.append(v)
 return bins,np.array(Y),np.array(Z),np.array(LAT),edges

def discover(y):
 power=np.mean(abs(np.fft.rfft(y,axis=1))**2,axis=0); floor=np.median(power[12:220]); ix=np.arange(12,220)
 ix=ix[(power[ix]>4*floor)&(power[ix]>power[ix-1])&(power[ix]>power[ix+1])]; ix=ix[np.argsort(power[ix])[::-1]][:8]
 return np.sort(ix),power

def coef(y,bins,t):
 E=np.exp(2j*np.pi*np.asarray(t)[:,None]*bins/N); A=np.column_stack([np.ones(len(t)),E.real,-E.imag]); b=np.asarray(y)@np.linalg.pinv(A).T; k=len(bins)
 return b[...,0],b[...,1:1+k]+1j*b[...,1+k:]

def unit(z):return z/np.maximum(abs(z),1e-9)
def candidates(bins,amp):
 out=[]
 for a in range(len(bins)):
  for b in range(a,len(bins)):
   for sign in [1,-1]:
    if sign==-1 and a==b:continue
    f=bins[a]+bins[b] if sign==1 else bins[b]-bins[a]
    for j in np.where(bins==f)[0]:
     if j not in [a,b] and (amp[j]<min(amp[a],amp[b])):
      out.append((a,b,int(j),sign))
 return out

def driver(z,e):
 a,b,j,s=e
 return unit(z[...,a])*unit(z[...,b]) if s==1 else unit(z[...,b])*np.conj(unit(z[...,a]))

def stats(z,e):
 u=driver(z,e); target=z[:,e[2]]; return np.mean(target*np.conj(u)),abs(np.mean(unit(target)*np.conj(u)))

def relations(train,val,edges):
 out={}
 for e in edges:
  beta,plv=stats(train,e); vbeta,vplv=stats(val,e)
  # independent phase agreement and strength gate
  agree=np.real(unit(beta)*np.conj(unit(vbeta)))
  if plv>.45 and vplv>.40 and agree>.65:
   j=e[2];score=plv*vplv*agree
   if j not in out or score>out[j][2]:out[j]=(e,beta,score)
 return out

def forecast(z,base,rel,mix=.70):
 out=base.copy()
 # weak targets can build on stronger targets, in order of increasing frequency for harmonic chain
 for j,(e,beta,_) in sorted(rel.items()):
  # use updated parents for recursive harmonic composition
  out[j]=(1-mix)*base[j]+mix*beta*driver(out,e)
 return out

def expand(y,bins):
 # Propose missing frequencies from established ones, without accessing latent frequencies.
 t=np.arange(N); current=set(map(int,bins)); accepted=[]
 for _ in range(2):
  old=sorted(current); proposals=[]
  for a,b in itertools.combinations_with_replacement(old,2):
   for j,s in [(a+b,1),(b-a,-1)]:
    if 12<=j<220 and j not in current:proposals.append((a,b,j,s))
  pool=np.array(sorted(current|{e[2] for e in proposals}),dtype=int)
  if not len(pool):break
  _,z=coef(y[:TRAIN+VALID],pool,t); am=np.mean(abs(z[:TRAIN]),axis=0)
  lookup={int(f):i for i,f in enumerate(pool)}; ee=[]
  for a,b,j,s in proposals:
   e=(lookup[a],lookup[b],lookup[j],s)
   if am[e[2]]<min(am[e[0]],am[e[1]]):ee.append(e)
  rel=relations(z[:TRAIN],z[TRAIN:],ee)
  added={int(pool[j]) for j in rel};current|=added;accepted+=sorted(added)
  if not added:break
 return np.array(sorted(current),dtype=int),accepted

def evaluate(seed,kind):
 true,y,Z,latent,edges0=generate(seed,kind); bins,power=discover(y[:TRAIN]); original=bins.copy(); bins,added=expand(y,bins); K=len(bins)
 _,full=coef(y,bins,np.arange(N)); _,short=coef(y[:,:PREFIX],bins,np.arange(PREFIX)); _,tail=coef(y[:,PREFIX:],bins,np.arange(PREFIX,N)); amps=np.mean(abs(full[:TRAIN]),axis=0)
 edges=candidates(bins,amps); tr=full[:TRAIN]; va=full[TRAIN:TRAIN+VALID]; learned=relations(tr,va,edges)
 # empirical shrinkage baseline: tune each frequency on separate validation windows, against held-out tail coefficients
 p=short[TRAIN:TRAIN+VALID]; t=tail[TRAIN:TRAIN+VALID]; shrink=np.clip(np.real(np.sum(t*np.conj(p),axis=0))/np.maximum(np.sum(abs(p)**2,axis=0),1e-9),0,1)
 E=np.exp(2j*np.pi*np.arange(PREFIX,N)[:,None]*bins/N); rows=[]; traces=[]
 # oracle relation uses real latent coefficients for phase associations only, same noisy short input and learned frequencies
 oracle={}
 if kind in ['modulation','harmonic','reversal']:
  for e in edges:
   a,b,j,s=e; ids=[np.where(true==bins[k])[0] for k in [a,b,j]]
   if all(len(q) for q in ids):
    orig=tuple(int(q[0]) for q in ids)+(s,); beta,plv=stats(Z[:TRAIN, [np.where(true==v)[0][0] if v in true else 0 for v in bins]],e)
    if plv>.95:oracle[j]=(e,beta,plv)
 for w in range(TRAIN+VALID,len(y)):
  k=w-TRAIN-VALID; base=short[w]*shrink
  # adapt using only completed windows, with disjoint recent evidence halves
  past=full[max(0,w-32):w]; adapt=relations(past[:16],past[16:],edges)
  oracle_now={j:(e,beta*(-1 if kind=='reversal' and k>=TEST//2 else 1),s) for j,(e,beta,s) in oracle.items()}
  preds={'independent':base,'frozen_relation':forecast(short[w],base,learned),'adaptive_relation':forecast(short[w],base,adapt),'oracle_relation':forecast(short[w],base,oracle_now)}
  for method,z in preds.items():
   v=np.clip(np.real(E@z),-1,1); target=y[w,PREFIX:]; pr=(v+1)/2
   rows.append(dict(seed=seed,kind=kind,block=k,method=method,brier=float(np.mean((pr-(target+1)/2)**2)),accuracy=float(np.mean((v>=0)==(target>0))),latent_mse=float(np.mean((v-latent[w,PREFIX:])**2))))
  traces.append(dict(block=k,adaptive=[dict(target=int(bins[j]),parents=[int(bins[e[0]]),int(bins[e[1]])],sign=e[3],phase=float(np.angle(beta))) for j,(e,beta,s) in adapt.items()]))
 def describe(rel):return [dict(target=int(bins[j]),parents=[int(bins[e[0]]),int(bins[e[1]])],sign=e[3],phase=float(np.angle(beta)),score=float(s)) for j,(e,beta,s) in rel.items()]
 info=dict(seed=seed,kind=kind,true_bins=true.tolist() if kind!='noise' else [],spectral_only=original.tolist(),proposed_and_verified=added,discovered=bins.tolist(),matches=len(set(bins)&set(true)) if kind!='noise' else 0,relations=describe(learned),oracle_relations=describe(oracle),shrink=shrink.tolist())
 return rows,info,traces

def main():
 rows=[];infos=[];trace=[]
 for seed in range(SEEDS):
  for kind in KINDS:
   r,i,t=evaluate(118000+seed,kind);rows+=r;infos.append(i)
   if seed==0:trace.append(dict(kind=kind,info=i,history=t))
  print('seed',seed+1,flush=True)
 def aggregate(rr):return {a:float(np.mean([r[a] for r in rr])) for a in ['brier','accuracy','latent_mse']}
 summary={}
 for split,lo,hi in [('all',0,24),('primary',0,16),('replication',16,24)]:
  summary[split]={}
  for kind in KINDS:
   subset=[r for r in rows if r['kind']==kind and lo<=r['seed']-118000<hi]; ii=[i for i in infos if i['kind']==kind and lo<=i['seed']-118000<hi]
   summary[split][kind]={'methods':{m:aggregate([r for r in subset if r['method']==m]) for m in METHODS},'mean_modes':float(np.mean([len(i['discovered']) for i in ii])),'mean_matches':float(np.mean([i['matches'] for i in ii])),'mean_relations':float(np.mean([len(i['relations']) for i in ii])),'any_relation':float(np.mean([bool(i['relations']) for i in ii])),'mean_oracle_relations':float(np.mean([len(i['oracle_relations']) for i in ii]))}
 summary['reversal_periods']={f'{a}-{b-1}':{m:aggregate([r for r in rows if r['kind']=='reversal' and a<=r['block']<b and r['method']==m]) for m in METHODS} for a,b in [(0,32),(32,40),(40,48),(48,56),(56,64)]}
 result=dict(parameters=dict(seeds=SEEDS,train=TRAIN,validation=VALID,test=TEST,window=N,prefix=PREFIX),summary=summary,discovery=infos,rows=rows)
 (P/'circumpunct_relational_resonance_118_results.json').write_text(json.dumps(result,indent=2));(P/'circumpunct_relational_resonance_118_trace.json').write_text(json.dumps(trace,indent=2))
 print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
