import circumpunct_recursive_perception_120 as e
import json, numpy as np
# Only change: constrain the first vocabulary to length 4. No motif positions supplied.
old=e.learn
def constrained(seqs,maxdict=6,lo=3,hi=6):
 if (lo,hi)==(3,6):lo=hi=4
 return old(seqs,maxdict,lo,hi)
e.learn=constrained
rows=[]
for seed in range(12001,12013):
 a=e.run(seed);rows.append(a);print(seed,a['mapping'],a['phrases'],np.round(a['conditions']['unseen'][:4],3),flush=True)
 (e.P/'circumpunct_recursive_perception_120_control_results.json').write_text(json.dumps({'primary':e.agg(rows[:8]),'replication':e.agg(rows[8:]) if len(rows)>8 else None,'all':e.agg(rows),'seeds':rows},indent=2))
print(json.dumps(e.agg(rows),indent=2))
