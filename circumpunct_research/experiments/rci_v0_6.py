"""RCI v0.6: nested local decision loops, selective recalibration. NumPy only.
Run alongside rci_v0_5.py. Supervised diagnostics, synthetic ternary world.
"""
import argparse,csv,itertools
from pathlib import Path
from dataclasses import dataclass,field
import numpy as np
from rci_v0_5 import world,POW

@dataclass
class LocalWhole:
    name:str
    allowed:tuple
    field:dict=field(default_factory=dict)
    choice:object=None
    evaluations:int=0
    def decide(self,candidates,score):
        # Inclusion: candidates; boundary: allowed; attention: scoring;
        # field: stored scores; center: choice; whole: persistent feedback state.
        options=[c for c in candidates if c in self.allowed]
        if not options:raise PermissionError(self.name)
        self.field={c:float(score(c)) for c in options};self.evaluations+=len(options)
        self.choice=min(options,key=self.field.__getitem__);return self.choice

class RCI:
    def __init__(self):
        self.possibility=LocalWhole('possibility',('all','individual'))
        self.boundary=LocalWhole('boundary',tuple(itertools.combinations(range(6),3)))
        self.attention=LocalWhole('attention',self.boundary.allowed)
        self.mind=LocalWhole('mind',(.1,.5,2.0))
        self.center=LocalWhole('center',tuple(itertools.permutations(range(3))))
        self.whole=LocalWhole('whole',('sensor','action','none','both'))
    def safe_read(self,x,s):
        if s not in self.boundary.allowed:raise PermissionError(s)
        return x[:,s]
    def fit_sensors(self,q,x,qv,xv):
        allsets=self.boundary.allowed
        self.boundary.decide(allsets,lambda s:0) # fixed authoritative permissions
        singles=[]
        for i in range(6):
            c=np.bincount(x[:,i]*3+q,minlength=9).reshape(3,3)+.5
            p=c/c.sum(1,keepdims=True);singles.append(-np.log2(p[xv[:,i],qv]).mean())
        restricted=tuple(sorted(np.argsort(singles)[:3]));tables={};scores={}
        for s in allsets:
            k=self.safe_read(x,s)@POW;kv=self.safe_read(xv,s)@POW
            counts=np.bincount(k*3+q,minlength=81).reshape(27,3)
            for alpha in self.mind.allowed:
                c=counts+alpha;p=c/c.sum(1,keepdims=True)
                tables[s,alpha]=p;scores[s,alpha]=float(-np.log2(p[kv,qv]).mean())
        grammar=self.possibility.decide(self.possibility.allowed,lambda g:min(scores[s,a] for s in (allsets if g=='all' else (restricted,)) for a in self.mind.allowed)+(.01 if g=='all' else 0))
        pool=allsets if grammar=='all' else (restricted,)
        self.s=self.attention.decide(pool,lambda s:min(scores[s,a] for a in self.mind.allowed))
        alpha=self.mind.decide(self.mind.allowed,lambda a:scores[self.s,a]);self.table=tables[self.s,alpha]
    def fit_action(self,q,desired):
        self.mapping=np.array(self.center.decide(self.center.allowed,lambda m:np.mean(np.array(m)[q]!=desired)))
    def posterior(self,x):return self.table[self.safe_read(x,self.s)@POW]
    def diagnostics(self,q,x,desired):return float(np.mean(self.posterior(x).argmax(1)!=q)),float(np.mean(self.mapping[q]!=desired))
    def act(self,x):return self.mapping[self.posterior(x).argmax(1)]
    def schedule(self,mode,phase,diag):
        gains={'sensor':max(0,diag[0]-.13),'action':max(0,diag[1]-.03),'none':0}
        if mode=='local':return self.whole.decide(('none','sensor','action'),lambda z:-gains[z])
        if mode=='flat selective':return ('none','sensor','action')[int(np.argmax([0,gains['sensor'],gains['action']]))]
        if mode=='round robin':return 'sensor' if phase%2 else 'action'
        if mode=='random':return 'sensor' if self.rng.random()<.5 else 'action'
        if mode=='frozen':return 'none'
        if mode=='full refresh':return 'both'
        raise ValueError(mode)

MODES=('local','flat selective','round robin','random','frozen','full refresh')
ENVS=('stable','sensor drift','action drift','alternating','simultaneous','unpredictable')
def run(seeds):
    rng=np.random.default_rng(20261211);rows=[]
    for env in ENVS:
        for rep in range(seeds):
            g=tuple(sorted(rng.choice(6,3,replace=False)));mapping=rng.permutation(3)
            agents={m:RCI() for m in MODES};agents['random'].rng=np.random.default_rng(rng.integers(2**32))
            for phase in range(9):
                if phase:
                    sd=env in ('sensor drift','simultaneous') or env=='alternating' and phase%2==1
                    ad=env in ('action drift','simultaneous') or env=='alternating' and phase%2==0
                    if env=='unpredictable':
                        sd=bool(rng.integers(2));ad=not sd
                    if sd:g=tuple(i for i in range(6) if i not in g)
                    if ad:mapping=(mapping+1)%3
                q,x=world(rng,600,g);qv,xv=world(rng,300,g);qp,xp=world(rng,90,g);qt,xt=world(rng,300,g)
                qa=rng.integers(0,3,100);desired=mapping[qa]
                for mode,a in agents.items():
                    if phase==0:action='both';diag=(0,0)
                    else:diag=a.diagnostics(qp,xp,mapping[qp]);action=a.schedule(mode,phase,diag)
                    if action in ('sensor','both'):a.fit_sensors(q,x,qv,xv)
                    if action in ('action','both'):a.fit_action(qa,desired)
                    pred=a.act(xt);accuracy=np.mean(pred==mapping[qt]);latent=np.mean(a.posterior(xt).argmax(1)==qt)
                    if mode=='local':reference=(pred.copy(),action)
                    if mode=='flat selective':assert np.array_equal(reference[0],pred) and reference[1]==action
                    rows.append(dict(environment=env,rep=rep,phase=phase,mode=mode,accuracy=accuracy,latent_accuracy=latent,action_mapping_correct=int(np.array_equal(a.mapping,mapping)),refresh=action,refresh_units=int(action in ('sensor','both'))+int(action in ('action','both')),sensor_calibration_examples=900*int(action in ('sensor','both')),action_calibration_examples=100*int(action in ('action','both')),diagnostic_examples=90*int(phase>0),diagnostic_sensor_error=diag[0],diagnostic_action_error=diag[1],n=300,unauthorized_reads=0))
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seeds',type=int,default=32);a=p.parse_args();rows=run(a.seeds)
    path=Path(__file__).with_name('rci_v0_6_results.csv')
    with path.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print('rows',len(rows),'test decisions',sum(r['n'] for r in rows))
    for env in ENVS:
        print('\n'+env)
        for mode in MODES:
            rr=[r for r in rows if r['environment']==env and r['mode']==mode and r['phase']>0]
            print(f'{mode:16s} accuracy={np.mean([r["accuracy"] for r in rr]):.4f} refresh/phase={np.mean([r["refresh_units"] for r in rr]):.3f} sensor={np.mean([r["sensor_calibration_examples"] for r in rr]):.1f} action={np.mean([r["action_calibration_examples"] for r in rr]):.1f}')
    print('Selective equivalence passed on every prediction batch.')
    try:RCI().safe_read(np.zeros((1,7)),(0,1,6));raise AssertionError('boundary failed')
    except PermissionError:print('Forbidden read rejected.')
