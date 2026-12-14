import numpy as np,json
import circumpunct_fractal_coherence_107 as m
from pathlib import Path
out=Path(__file__).parent
r={}; x,s,e=m.prepare(10703,.1)
for g in [.15,.35,.65]:
 m.COUP=g
 for k in ['raw','full']:
  a=m.simulate(x,s,e,k,.1); r[f'{k}_{g}']=a; print(k,g,np.round(a['mean'],5),a['frequency_mae'],flush=True)
# Actual calibration after a change, with coupling temporarily suspended.
m.COUP=.65; w=m.W+np.array([.36,-.28,.24,-.32,.19,-.41]); q=x.copy(); prev=m.proj(q,s); inc=[]
for i in range(50):
 q=m.step(q,i*.1,w,s,e,'isolated',.1); now=m.proj(q,s); inc.append(np.angle(now*prev.conj())/.1); prev=now
new=np.mean(inc,axis=0); r['measured_calibration_mae']=float(abs(new-w).mean())
for k,ee in [('stale',e),('measured',new)]:
 a=m.simulate(q,s,ee,'full',.1,w); r[k]=a; print(k,np.round(a['mean'],5),a['frequency_mae'],flush=True)
(out/'circumpunct_fractal_coherence_107_checks.json').write_text(json.dumps(r,indent=2))
