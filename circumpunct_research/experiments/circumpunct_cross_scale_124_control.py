import numpy as np,json
from circumpunct_cross_scale_124 import Graph, DICTS,run,P
rows=[]
for i,d in enumerate(DICTS):
 g=Graph(d['definitions'])
 for seed in range(12401,12413):
  for scenario in ['local','global','cancel','noise_only']:
   for noise in [0,.08]:
    for policy in ['flat_count','hierarchical_guard_audit']:
     r=run(g,seed,scenario,noise,policy);r['dictionary']=i;rows.append(r)
(P/'circumpunct_cross_scale_124_control_results.json').write_text(json.dumps(rows,indent=1))
print('runs',len(rows))
for noise in [0,.08]:
 for sc in ['local','global','cancel','noise_only']:
  for p in ['flat_count','hierarchical_guard_audit']:
   a=[r for r in rows if r['noise']==noise and r['scenario']==sc and r['policy']==p];print(noise,sc,p,{k:round(float(np.mean([r[k] for r in a])),5) for k in ['pre','post','latent','cancel_hidden','ops','probes','updates']})
