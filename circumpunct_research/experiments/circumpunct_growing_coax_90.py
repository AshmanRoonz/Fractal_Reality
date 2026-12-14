"""Experiment 90: growing event axis and learned branch index (not EM simulation)."""
import hashlib, json, argparse
from pathlib import Path
import numpy as np

N=64; K=8; TRAIN=240; TEST=240
class Cable:
    def __init__(self, threshold=.43):
        self.axis=[]; self.branches=[]; self.links={}; self.tip='0'*64; self.threshold=threshold
    def scores(self,x):
        if not self.branches: return np.array([])
        p=np.array([np.sign(b['sum']) for b in self.branches]); mask=x!=0
        return (p[:,mask]*x[mask]).mean(axis=1)
    def locate(self,x):
        s=self.scores(x); return int(s.argmax()) if len(s) else None
    def append(self,x,y,connect=True):
        s=self.scores(x); k=int(s.argmax()) if len(s) else None
        if k is None or s[k]<self.threshold:
            k=len(self.branches); self.branches.append({'sum':np.zeros(N,dtype=int),'positions':[]})
        prev=self.axis[-1]['branch'] if self.axis else None
        record={'i':len(self.axis),'cue':x.tolist(),'outcome':int(y),'branch':k,'prev':self.tip}
        self.tip=hashlib.sha256(json.dumps(record,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        record['hash']=self.tip; self.axis.append(record)
        b=self.branches[k]; b['sum']+=x; b['positions'].append(record['i'])
        if connect and prev is not None: self.links[prev,k]=self.links.get((prev,k),0)+1
        return k
    def predict(self,k,window=None):
        ids=self.branches[k]['positions']; ids=ids if window is None else ids[-window:]
        return int(sum(self.axis[i]['outcome'] for i in ids)*2>=len(ids))
    def verify(self):
        prev='0'*64
        for i,r in enumerate(self.axis):
            bare={k:v for k,v in r.items() if k!='hash'}
            if r['i']!=i or r['prev']!=prev or hashlib.sha256(json.dumps(bare,sort_keys=True,separators=(',',':')).encode()).hexdigest()!=r['hash']: return False
            prev=r['hash']
        return prev==self.tip

def run(seed,noise,threshold=.43):
    rng=np.random.default_rng(seed); proto=rng.choice([-1,1],(K,N)); y=rng.integers(0,2,K); perm=rng.permutation(K); nxt=np.empty(K,int); nxt[perm]=np.roll(perm,-1)
    def cue(k,n):
        x=np.zeros(N,int); ids=rng.choice(N,n,replace=False); x[ids]=proto[k,ids]*np.where(rng.random(n)<noise,-1,1); return x
    def nextk(k): return int(nxt[k] if rng.random()<.8 else rng.integers(K))
    cable=Cable(threshold); labels=[]; k=int(rng.integers(K))
    for _ in range(TRAIN):
        labels.append(k); cable.append(cue(k,32),y[k]); k=nextk(k)
    # Ground-truth labels used only for evaluation, not learning.
    majority=[np.bincount(np.array(labels)[b['positions']],minlength=K).argmax() for b in cable.branches]
    purity=sum(sum(labels[i]==majority[j] for i in b['positions']) for j,b in enumerate(cable.branches))/TRAIN
    trainx=np.array([r['cue'] for r in cable.axis]); trainy=np.array([r['outcome'] for r in cable.axis]); frozen=[cable.predict(j) for j in range(len(cable.branches))]
    rows=[]; queries=[]; shuffle=rng.permutation(len(cable.branches)); k=int(rng.integers(K))
    for _ in range(TEST):
        x=cue(k,16); j=cable.locate(x); following=nextk(k)
        # Nearest historical event compares only commonly observed features.
        overlap=(trainx!=0)&(x!=0); sc=(trainx*x).sum(axis=1)/np.maximum(1,overlap.sum(axis=1)); near=int(sc.argmax())
        links=np.array([cable.links.get((j,l),0) for l in range(len(cable.branches))]); dest=int(links.argmax());
        rows.append([majority[j]==k,labels[near]==k,frozen[j]==y[k],trainy[near]==y[k],int(trainy.mean()>=.5)==y[k],majority[dest]==following,majority[shuffle[dest]]==following])
        queries.append((k,x)); k=following
    # Append new evidence for two changed properties; all other relationships unchanged.
    changed=rng.choice(K,2,replace=False); updated=y.copy(); updated[changed]=1-updated[changed]
    prefix=[r['hash'] for r in cable.axis]; originaltip=cable.tip
    for _ in range(7):
        for k in changed: cable.append(cue(k,32),updated[k],connect=False)
    corr=[]
    for k,x in queries:
        j=cable.locate(x); old=frozen[j] if j<len(frozen) else 0
        corr.append([k in changed,old==updated[k],cable.predict(j)==updated[k],cable.predict(j,5)==updated[k],cable.predict(j,5)==old])
    arr=np.array(rows,float); c=np.array(corr,float); mask=c[:,0].astype(bool)
    result=dict(zip(['branch_family','nearest_family','branch_outcome','nearest_outcome','flat_outcome','next_family','shuffled_next'],arr.mean(0).tolist()))
    result.update(branches=len(cable.branches),purity=purity,changed_frozen=float(c[mask,1].mean()),changed_lifetime=float(c[mask,2].mean()),changed_recent=float(c[mask,3].mean()),unchanged_recent=float(c[~mask,3].mean()),unchanged_frozen=float(c[~mask,1].mean()),unchanged_prediction_retained=float(c[~mask,4].mean()),history_preserved=prefix==[r['hash'] for r in cable.axis[:TRAIN]],chain_valid=cable.verify(),comparisons_ratio=len(majority)/TRAIN)
    artifact={'axis':cable.axis,'branches':[{'positions':b['positions'],'prototype':np.sign(b['sum']).tolist()} for b in cable.branches],'links':[{'from':a,'to':b,'count':v} for (a,b),v in cable.links.items()],'tip':cable.tip,'pre_correction_tip':originaltip}
    return result,artifact

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--output',default=str(Path(__file__).parent)); args=parser.parse_args(); out=Path(args.output); out.mkdir(exist_ok=True,parents=True)
    results={}; example=None
    for noise in [.08,.20]:
        trials=[]
        for s in range(32):
            r,a=run(9000+s,noise); trials.append(r)
            if noise==.08 and s==0: example=a
        def summary(ts): return {k:float(np.mean([r[k] for r in ts])) for k in ts[0]}
        results[str(noise)]={'primary':summary(trials[:24]),'replication':summary(trials[24:]),'trials':trials}
    results['threshold_sensitivity']={}
    for threshold in [.15,.30,.43,.55]:
        subset=[run(9100+s,.20,threshold)[0] for s in range(8)]
        results['threshold_sensitivity'][str(threshold)]=summary(subset)
    (out/'circumpunct_growing_coax_90_results.json').write_text(json.dumps(results,indent=2)); (out/'circumpunct_growing_coax_90_example.json').write_text(json.dumps(example,indent=2))
    print(json.dumps({n:({k:v[k] for k in ['primary','replication']} if 'primary' in v else v) for n,v in results.items()},indent=2))
if __name__=='__main__': main()
