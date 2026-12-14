import copy,json
import numpy as np
import torch
from circumpunct_inheritance_67 import new,fit,prob,acc,merged,a,b,Y,OUT,X
rows=[]
for seed in list(range(100,108))+list(range(400,408)):
    torch.manual_seed(seed); ix=np.random.default_rng(seed).permutation(len(X)); train=ix[:640];cal=ix[640:768];test=ix[768:];base=new();A=fit(copy.deepcopy(base),train,a,seed+1000);B=fit(copy.deepcopy(base),train,b,seed+2000)
    row={'seed':seed,'finetuned_merge':{}}
    for n in [16,64,128]:
        ps=[prob(fit(merged(A,B,m),cal[:n],Y[:,j],seed+20000+n*10+j)) for j,m in enumerate([A,B])];row['finetuned_merge'][str(n)]=float(np.mean([acc(p,Y[:,j],test) for j,p in enumerate(ps)]))
    m=fit(new(),train,Y[:,2],seed+30000);row['scratch_composition_640']=acc(prob(m),Y[:,2],test);rows.append(row)
result={'finetuned_merge':{str(n):float(np.mean([r['finetuned_merge'][str(n)] for r in rows])) for n in [16,64,128]},'scratch_composition_640':float(np.mean([r['scratch_composition_640'] for r in rows])),'trials':rows}
(OUT/'circumpunct_inheritance_67_controls.json').write_text(json.dumps(result,indent=2));print({k:v for k,v in result.items() if k!='trials'})
