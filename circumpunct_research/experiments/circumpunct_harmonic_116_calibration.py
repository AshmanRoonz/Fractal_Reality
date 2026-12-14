"""Follow-up: recalibrate frequency codes after surface springs change the normal modes.
Uses an independent jitter sequence, with calibration restricted to a local frequency band.
"""
from circumpunct_harmonic_116 import *

def main():
 seeds=list(range(11600,11624));rows={}
 for kind in ('near','random'):
  rr=[]
  for seed in seeds:
   _,_,cfg=seed_run(seed,kind);freq,attach,weights,stiffness=cfg
   rng=np.random.default_rng(seed+999);noise=rng.normal(0,.045,(M,5));ij=np.array([rng.choice(M,2,replace=False) for _ in range(60)]);pn=rng.normal(0,.045,(60,2));r={}
   # No access to future queries or association labels during calibration.
   for p in POL:
    A,g=model(freq,attach,weights[p],stiffness);cal=[]
    for j,w in enumerate(freq):
     grid=w+np.linspace(-.095,.095,17);scores=[]
     for f in grid:
      e=energies(A,g,f);scores.append(e[j]/e.sum())
     cal.append(float(grid[np.argmax(scores)]))
    cal=np.array(cal)
    for mode in ('bare','calibrated'):
     f=freq if mode=='bare' else cal
     qs=[(j,float(f[j]+n)) for j in range(M) for n in noise[j]]
     ps=[(int(i),int(j),float(f[i]+n),float(f[j]+v)) for (i,j),(n,v) in zip(ij,pn)]
     # target and pair metrics do not depend on the dummy association map
     result=metrics(A,g,freq,np.roll(np.arange(M),1),qs,ps)
     r.setdefault(p,{})[mode]={k:result[k] for k in ('single','pair','target_share')}
    r[p]['mean_abs_retuning']=float(abs(cal-freq).mean())
   # explicit digital frequency address baseline, same bare jitter queries
   r['nearest_frequency']={'single':float(np.mean([np.argmin(abs(freq-(freq[j]+n)))==j for j in range(M) for n in noise[j]])),'pair':float(np.mean([{int(np.argmin(abs(freq-(freq[i]+n)))),int(np.argmin(abs(freq-(freq[j]+v))))}=={i,j} for (i,j),(n,v) in zip(ij,pn)]))}
   rr.append(r)
  def agg(rr):return {p:{m:{k:float(np.mean([r[p][m][k] for r in rr])) for k in ('single','pair','target_share')} for m in ('bare','calibrated')} for p in POL}|{'nearest_frequency':{k:float(np.mean([r['nearest_frequency'][k] for r in rr])) for k in ('single','pair')}}
  rows[kind]={'primary':agg(rr[:16]),'replication':agg(rr[16:]),'per_seed':rr}
  print(kind,rows[kind]['primary'],flush=True)
 (O/'circumpunct_harmonic_116_calibration.json').write_text(json.dumps(rows,indent=2))
if __name__=='__main__':main()
