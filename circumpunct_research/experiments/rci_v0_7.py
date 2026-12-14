"""RCI v0.7: local metacognitive reports and triggered verification.
Synthetic ternary inference/control benchmark. Requires NumPy and v0.5/v0.6.
Reports concern measured local diagnostic error, not subjective experience.
"""
import argparse,csv,copy,math
from dataclasses import dataclass
from pathlib import Path
import numpy as np
from rci_v0_6 import RCI,LocalWhole
from rci_v0_5 import world

@dataclass(frozen=True)
class Report:
    lo:float
    hi:float
    kind:str='exact'
    @property
    def midpoint(self):return (self.lo+self.hi)/2

def report(error,kind):
    if kind=='private':return None
    if kind=='false':return Report(0.,0.,'false')
    if kind=='coarse':
        k=min(4,int(error*5));return Report(k/5,(k+1)/5,'interval')
    return Report(error,error)

class MetacognitiveRCI(RCI):
    def __init__(self):
        super().__init__();self.audit_count=0;self.report_count=0
    def local_reports(self,q,x,desired,kind,concealed,withhold):
        # Each subsystem sees its own supervised probe, not the other's report.
        e=(float(np.mean(self.posterior(x).argmax(1)!=q)),float(np.mean(self.mapping[q]!=desired)))
        self.mind.field['local_error']=e[0];self.center.field['local_error']=e[1]
        kinds=[kind,kind] if kind=='coarse' else ['exact','exact']
        if kind=='false':kinds[concealed]='false'
        if kind=='private' and withhold:kinds[concealed]='private'
        if kind=='swap':return (report(e[1],'exact'),report(e[0],'exact')),e
        return tuple(report(v,k) for v,k in zip(e,kinds)),e
    def allocate(self,reports,outcome_error,audit,verify=False,spot=False):
        # Given uniform ternary errors and cyclic action permutations, this
        # is the expected composite error. Interval endpoints bound it.
        def composite(s,a):return s+a-1.5*s*a
        missing=any(r is None for r in reports)
        if not missing:
            low,high=minmax([composite(s,a) for s in (reports[0].lo,reports[0].hi) for a in (reports[1].lo,reports[1].hi)])
            inconsistent=outcome_error<low-.16 or outcome_error>high+.16
        else:inconsistent=True
        used=bool(verify and (inconsistent or spot))
        if used: estimates=audit();self.audit_count+=1
        else:estimates=tuple(r.midpoint if r is not None else .33 for r in reports)
        self.report_count+=2
        # Prioritize larger excess error, same thresholds as v0.6.
        gains={'none':0.,'sensor':max(0,estimates[0]-.13),'action':max(0,estimates[1]-.03)}
        return self.whole.decide(('none','sensor','action'),lambda z:-gains[z]),used,inconsistent

def minmax(x):return min(x),max(x)

POLICIES={'frozen':('exact',False),'outcome only':('exact',False),'truthful':('exact',False),'coarse truthful':('coarse',False),'privacy + verification':('private',True),'misleading':('false',False),'misleading + verification':('false',True),'truthful + verification':('exact',True),'full refresh':('exact',False),'swapped reports':('swap',False),'swapped + verification':('swap',True),'swapped + spot checks':('swap',True)}
ENVS=('stable','single changes','mixed changes')

def copy_refresh(agent,ref,action):
    # Cache equivalent deterministic calibrations; copy only purchased subsystem.
    if action in ('sensor','both'):
        for k in ('possibility','boundary','attention','mind','s','table'):setattr(agent,k,copy.deepcopy(getattr(ref,k)))
    if action in ('action','both'):
        for k in ('center','mapping'):setattr(agent,k,copy.deepcopy(getattr(ref,k)))

def run(seeds=32,phases=13,seed=7407):
    rng=np.random.default_rng(seed);spot_rng=np.random.default_rng(seed+1);rows=[]
    for env in ENVS:
        for rep in range(seeds):
            group=tuple(sorted(rng.choice(6,3,replace=False)));mapping=rng.permutation(3);concealed=int(rng.integers(2))
            agents={p:MetacognitiveRCI() for p in POLICIES}
            for phase in range(phases):
                change='initial' if phase==0 else 'none'
                if phase and env!='stable':
                    change=rng.choice(['none','sensor','action','both'],p=[.15,.425,.425,0] if env=='single changes' else [.15,.30,.30,.25])
                    if change in ('sensor','both'):group=tuple(i for i in range(6) if i not in group)
                    if change in ('action','both'):mapping=(mapping+1)%3
                q,x=world(rng,600,group);qv,xv=world(rng,300,group);qa=rng.integers(0,3,100)
                ref=RCI();ref.fit_sensors(q,x,qv,xv);ref.fit_action(qa,mapping[qa])
                ql,xl=world(rng,60,group);qo,xo=world(rng,60,group);qu,xu=world(rng,60,group);qt,xt=world(rng,300,group)
                withhold=bool(rng.random()<.5); coin=bool(rng.integers(2));spot=bool(spot_rng.random()<.2)
                for policy,(kind,verify) in POLICIES.items():
                    a=agents[policy];used=False;inconsistent=False;local_errors=(0.,0.);reports=(None,None);outcome_error=0.
                    if not phase:action='both'
                    else:
                        reports,local_errors=a.local_reports(ql,xl,mapping[ql],kind,concealed,withhold)
                        outcome_error=float(np.mean(a.act(xo)!=mapping[qo]))
                        if policy=='frozen':action='none'
                        elif policy=='full refresh':action='both'
                        elif policy=='outcome only':action=('sensor' if coin else 'action') if outcome_error>.19 else 'none'
                        else:action,used,inconsistent=a.allocate(reports,outcome_error,lambda:a.diagnostics(qu,xu,mapping[qu]),verify,spot and policy=='swapped + spot checks')
                    copy_refresh(a,ref,action)
                    pred=a.act(xt);accuracy=float(np.mean(pred==mapping[qt]))
                    rows.append(dict(environment=env,rep=rep,phase=phase,policy=policy,change=change,concealed_module=('sensor','action')[concealed],accuracy=accuracy,refresh=action,refresh_units=int(action in ('sensor','both'))+int(action in ('action','both')),calibration_examples=900*int(action in ('sensor','both'))+100*int(action in ('action','both')),local_probe_examples=60*int(phase>0),outcome_probe_examples=60*int(phase>0),audit_examples=60*int(used),audit=int(used),inconsistent=int(inconsistent),sensor_error=local_errors[0],action_error=local_errors[1],outcome_error=outcome_error,report_sensor='withheld' if reports[0] is None else str((reports[0].lo,reports[0].hi)),report_action='withheld' if reports[1] is None else str((reports[1].lo,reports[1].hi)),n=len(qt)))
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seeds',type=int,default=32);p.add_argument('--phases',type=int,default=13);args=p.parse_args();rows=run(args.seeds,args.phases)
    out=Path(__file__).with_name('rci_v0_7_results.csv')
    with out.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print('rows',len(rows),'held-out decisions',sum(r['n'] for r in rows))
    for env in ENVS:
        print('\n'+env)
        for p in POLICIES:
            r=[z for z in rows if z['environment']==env and z['policy']==p and z['phase']>0]
            print(f'{p:27} accuracy={np.mean([z["accuracy"] for z in r]):.5f} recalibration={np.mean([z["calibration_examples"] for z in r]):.2f} audits={np.mean([z["audit"] for z in r]):.4f} refreshes={np.mean([z["refresh_units"] for z in r]):.4f}')
    # Boundary invariant in inherited RCI.
    try:RCI().safe_read(np.zeros((1,7)),(0,1,6));raise AssertionError('boundary failed')
    except PermissionError:print('Forbidden read rejected.')
