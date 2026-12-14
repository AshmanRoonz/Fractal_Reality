import numpy as np, json
from pathlib import Path
from scipy.sparse.csgraph import connected_components
from scipy.sparse import csr_matrix
from circumpunct_local_resonance import step,M,N,dt
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).parent
n=36; steps=4800; period=200; shocktime=2400

def partition(e,active):
 a=e[active]; adj=np.zeros((n,n));adj[a[:,0],a[:,1]]=1;adj+=adj.T
 _,lab=connected_components(csr_matrix(adj));return [tuple(np.flatnonzero(lab==i)) for i in np.unique(lab) if sum(lab==i)>=3]
def topology(g,e):
 mp=np.full(n,-1)
 for j,a in enumerate(g):mp[list(a)]=j
 ge=np.array(sorted({tuple(sorted((mp[i],mp[j]))) for i,j in e if mp[i]>=0 and mp[j]>=0 and mp[i]!=mp[j]}),dtype=np.int64).reshape(-1,2)
 return ge,np.bincount(ge.ravel(),minlength=len(g)).astype(float)
def run(x0,om0,e,shock,change,mode,yoke=None):
 x=x0.copy();om=om0.copy();deg=np.bincount(e.ravel(),minlength=n).astype(float);r=np.zeros((len(e),9));s=r.copy();g=[];ge,gd=topology(g,e);gp=np.empty(0);gr=np.zeros((0,9));gs=gr.copy();hist=[x.copy()];recs=[];budget=np.zeros(steps);active=np.zeros(len(e),bool);ev=np.zeros(len(e),int);frozen=False
 for t in range(steps):
  if t==shocktime:
   x+=shock;om+=change
   for j,a in enumerate(g):gp[j]+=np.mean(shock[list(a)])
  f=step(x,e,deg,r,s,2,3.2 if t>=200 else 0.);extra=np.zeros(n)
  if mode in ('dynamic','frozen') and len(ge):
   gf=step(gp,ge,gd,gr,gs,2,3.2)
   for j,a in enumerate(g):extra[list(a)]=gf[j]
  if mode=='flat_yoked' and yoke[t]>0:
   rms=np.sqrt(np.mean(f*f))
   if rms>1e-12:extra=f*yoke[t]/rms
  budget[t]=np.sqrt(np.mean(extra**2));d=om+f+extra;x+=dt*d
  for j,a in enumerate(g):gp[j]+=dt*np.mean(d[list(a)])
  if (t+1)%10==0:hist.append(x.copy())
  if (t+1)%period==0:
   h=np.array(hist[-21:]);p=h[:,e[:,0]]-h[:,e[:,1]];c=abs(np.exp(1j*p).mean(0));slip=abs(p[-1]-p[0])/10
   good=(c>.95)&(slip<.065);ev=np.where(good,ev+1,0);active=(active&(c>.85)&(slip<.13))|(ev>=2);new=partition(e,active)
   if mode=='frozen':
    if not frozen and t+1>=1600:frozen=True
    else:new=g
   births=len(set(new)-set(g));deaths=len(set(g)-set(new))
   if new!=g:
    prev={a:j for j,a in enumerate(g)};oe={(g[i],g[j]):k for k,(i,j) in enumerate(ge)};nge,ngd=topology(new,e)
    ngp=np.array([gp[prev[a]] if a in prev else np.angle(np.exp(1j*x[list(a)]).mean()) for a in new]);nr=np.zeros((len(nge),9));ns=nr.copy()
    for k,(i,j) in enumerate(nge):
     key=(new[i],new[j])
     if key in oe:nr[k]=gr[oe[key]];ns[k]=gs[oe[key]]
    g,ge,gd,gp,gr,gs=new,nge,ngd,ngp,nr,ns
   # Evaluate current group organization using constituent histories, not controller state.
   phase=[];valid=[]
   for a in g:
    v=h[:,list(a)];z=np.exp(1j*v).mean(1);phase.append(np.unwrap(np.angle(z)));valid.append(abs(z).mean()>.9 and np.ptp((v[-1]-v[0])/10)<.13)
   # Require nontrivial frequency ratio and coherent phase relationship over this window.
   upper=eligible=0
   for i,j in ge:
    if not(valid[i] and valid[j]):continue
    eligible+=1
    for m,k in zip(M[1:],N[1:]):
     p=m*phase[i]-k*phase[j]
     if abs(np.exp(1j*p).mean())>.95 and abs(p[-1]-p[0])/10<.10:upper+=1;break
   recs.append(dict(time=(t+1)*dt,groups=[list(a) for a in g],births=births,deaths=deaths,coverage=sum(len(a) for a,v in zip(g,valid) if v)/n,valid_groups=sum(valid),upper=upper,eligible=eligible))
 h=np.array(hist); masks=[]
 for v in [h[-121:-61],h[-60:]]:
  p=v[:,e[:,0],None]*M-v[:,e[:,1],None]*N;masks.append((abs(np.exp(1j*p).mean(0))>.95)&(abs(p[-1]-p[0])/((len(v)-1)*.5)<.035))
 det=abs(om[e[:,0]]-om[e[:,1]])>.08;lock=masks[0]&masks[1];late=recs[-6:]
 return dict(records=recs,coverage=np.mean([a['coverage'] for a in late]),groups=np.mean([a['valid_groups'] for a in late]),upper=sum(a['upper'] for a in late),eligible=sum(a['eligible'] for a in late),harmonic=float((lock[:,1:].any(1)&det).sum()/det.sum()),births=sum(a['births'] for a in recs if a['time']>120),deaths=sum(a['deaths'] for a in recs if a['time']>120),budget=float(np.sqrt(np.mean(budget**2)))),budget

def main():
 rows=[];modes=['dynamic','readout','frozen','flat_yoked']
 for pop in ['near','uniform']:
  for seed in range(6):
   rng=np.random.default_rng(seed+100*(pop=='uniform'));om=np.repeat([.93,1.91,2.96],12)+rng.normal(0,.065,n) if pop=='near' else rng.uniform(.65,3.25,n);rng.shuffle(om);x=rng.uniform(-np.pi,np.pi,n);e=np.argwhere(np.triu(rng.random((n,n))<.28,1));shock=np.zeros(n);ids=rng.choice(n,n//4,False);shock[ids]=rng.uniform(-np.pi,np.pi,len(ids));change=np.zeros(n);change[ids]=rng.choice([-1,1],len(ids))*rng.uniform(.2,.6,len(ids));yoke=None
   for mode in modes:
    q,b=run(x,om,e,shock,change,mode,yoke)
    if mode=='dynamic':yoke=b
    rows.append(dict(pop=pop,seed=seed,mode=mode,**q))
   print(pop,seed,[(a['mode'],round(a['coverage'],2),a['upper'],a['eligible']) for a in rows[-4:]],flush=True)
 (P/'circumpunct_dynamic_results.json').write_text(json.dumps(dict(parameters=dict(n=n,steps=steps,dt=dt,period=period,shocktime=shocktime,seeds=6),rows=rows),indent=2,default=lambda x:x.item()))
 for pop in ['near','uniform']:
  for mode in modes:
   rr=[a for a in rows if a['pop']==pop and a['mode']==mode];print('SUMMARY',pop,mode,*[round(np.mean([a[k] for a in rr]),4) for k in ['coverage','groups','harmonic','births','deaths','budget']],sum(a['upper'] for a in rr),sum(a['eligible'] for a in rr),flush=True)
 fig,ax=plt.subplots(figsize=(9,5))
 for mode in modes:
  rr=[a for a in rows if a['pop']=='uniform' and a['mode']==mode];ax.plot([a['time'] for a in rr[0]['records']],np.mean([[b['coverage'] for b in a['records']] for a in rr],axis=0),label=mode)
 ax.axvline(120,ls='--',label='phase + frequency shock');ax.set(xlabel='Model time',ylabel='Fraction of nodes in validated groups',ylim=(0,1),title='Experiment 11: dynamic membership (random frequencies, 6 seeds)');ax.legend();fig.tight_layout();fig.savefig(P/'circumpunct_dynamic_test.png',dpi=160)
if __name__=='__main__':main()
