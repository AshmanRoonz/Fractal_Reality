"""Hidden-part control: effective causal graphs versus true direct edges."""
import json,numpy as np
from pathlib import Path
from circumpunct_causal_growth_131 import world,N,I,SEEDS
rows=[]
for seed in SEEDS:
 r=np.random.default_rng(seed+5000);B,_=world(r);h=r.choice(N,2,replace=False);o=np.setdiff1d(np.arange(N),h)
 T=np.linalg.inv(I-B);To=T[np.ix_(o,o)];E=np.eye(len(o))-np.linalg.inv(To);D=B[np.ix_(o,o)]
 schur=D+B[np.ix_(o,h)]@np.linalg.solve(np.eye(len(h))-B[np.ix_(h,h)],B[np.ix_(h,o)])
 extra=(abs(E)>1e-8)&(abs(D)<1e-8)
 rows.append({'extra_edges':int(extra.sum()),'has_extra':bool(extra.any()),'max_identity_error':float(abs(E-schur).max())})
# exact indistinguishable chain with unobserved H versus effective direct A->C
B=np.array([[0.,0,0],[.8,0,0],[0,.75,0]]);T=np.linalg.inv(np.eye(3)-B);o=[0,2]
chain=T[np.ix_(o,o)];direct=np.linalg.inv(np.eye(2)-np.array([[0.,0.],[.6,0.]]))
result={'seeds':SEEDS,'worlds_with_extra_edges':sum(r['has_extra'] for r in rows),'mean_extra_edges':float(np.mean([r['extra_edges'] for r in rows])),'max_identity_error':max(r['max_identity_error'] for r in rows),'chain_response':chain.tolist(),'direct_response':direct.tolist(),'max_chain_difference':float(abs(chain-direct).max()),'runs':rows}
Path(__file__).with_name('circumpunct_causal_growth_131_hidden_results.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='runs'},indent=2))
