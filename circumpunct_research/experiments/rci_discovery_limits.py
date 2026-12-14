"""Stress test R7 birth rule under missing support and out-of-grammar relationships."""
import numpy as np, json, argparse, csv
from pathlib import Path

def run(n):
    rng=np.random.default_rng(72105); b=(np.arange(256)[:,None]>>np.arange(8))&1
    lib=np.column_stack([np.zeros(256,dtype=int)]+[op(b[:,i],b[:,j]) for i in range(4,8) for j in range(i+1,8) for op in [np.bitwise_xor,np.bitwise_and,np.bitwise_or]])
    out=[]
    for condition in ['single_context','two_contexts','three_contexts','outside_grammar','no_change_20pct_noise']:
        for trial in range(n):
            h=int(rng.integers(1,19)); x=rng.integers(0,256,(4,48)); y=np.zeros((4,48),dtype=int)
            count={'single_context':1,'two_contexts':2,'three_contexts':3,'outside_grammar':3,'no_change_20pct_noise':0}[condition]
            if condition=='outside_grammar':y[:count]=b[x[:count],4]^b[x[:count],5]^b[x[:count],6]
            else:y[:count]=lib[x[:count],h]
            obs=y^(rng.random(y.shape)<(.20 if count==0 else .08))
            select=obs[:,:24].mean(1)>.16
            proposed=1+int(np.argmin((lib[x[select,:24],:]!=obs[select,:24,None]).sum((0,1))[1:])) if select.any() else 0
            v=obs[:,24:];err=(lib[x[:,24:],proposed]!=v).sum(1);good=(v.sum(1)-err>=4)&(err<=6)
            accept=proposed!=0 and good.sum()>=2
            out.append(dict(condition=condition,trial=trial,accepted=int(accept),correct=int(accept and count>0 and condition!='outside_grammar' and proposed==h)))
    return out
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=Path('results'));ap.add_argument('--worlds',type=int,default=400);a=ap.parse_args();a.out.mkdir(exist_ok=True,parents=True);rows=run(a.worlds)
    with (a.out/'rci_r7_limits.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    s={c:{k:float(np.mean([r[k] for r in rows if r['condition']==c])) for k in ['accepted','correct']} for c in dict.fromkeys(r['condition'] for r in rows)}
    (a.out/'rci_r7_limits.json').write_text(json.dumps(s,indent=2));print(json.dumps(s,indent=2))
