import circumpunct_architecture_57 as e
from scipy.stats import binom
import numpy as np,json
from pathlib import Path
p=Path(__file__).parent/'circumpunct_architecture_57_results.json'
r=json.loads(p.read_text()); r['sparse_checks']={}
for n in [16,32]:
    e.N=n; e.pvals=np.ones((n+1,n+1))
    for w in range(n+1):
        for l in range(n+1-w):
            e.pvals[w,l]=binom.sf(w-1,w+l,.5) if w+l else 1
    e.SCENARIOS=['stable','changed','discovery_corrupt']
    out=e.run(5700+n,128); r['sparse_checks'][str(n)]={'trials_per_scenario':128,'results':out}
    for s,v in out.items(): print(n,s,v['post_accuracy'],v['any_revision'],v['post_flag'])
p.write_text(json.dumps(r,indent=2))
