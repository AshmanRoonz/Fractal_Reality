from circumpunct_growing_surface_98 import *
rows=[]
for seed in range(9800,9808):
 for noise in (.15,.35,.55):
  rng=np.random.default_rng(seed+40000);data=[]
  for z,views,eps in world(seed):
   new=[]
   for d,s,x in views:
    ss=s+noise*rng.normal(size=len(s));ss/=np.linalg.norm(ss);new.append((d,ss,x))
   data.append((z,new,eps))
  for mode in ('growing_wave','direct'):
   v,_=run(seed,mode,data);rows.append(dict(seed=seed,noise=noise,mode=mode,branches=v['branch_count'],purity=v['purity'],stable=v['stages']['2']['late'],reversal=v['stages']['3']['late']))
summary={}
for noise in (.15,.35,.55):
 summary[str(noise)]={}
 for mode in ('growing_wave','direct'):
  group=[r for r in rows if r['noise']==noise and r['mode']==mode];summary[str(noise)][mode]={k:float(np.mean([r[k] for r in group])) for k in ('branches','purity','stable','reversal')}
(P/'circumpunct_growing_surface_98_stress.json').write_text(json.dumps(dict(summary=summary,per_seed=rows),indent=2));print(json.dumps(summary,indent=2))
