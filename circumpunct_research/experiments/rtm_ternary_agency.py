"""RTM agency toy model: delayed sensory and motor fields, ternary boundary.
Requires numpy. Run: python rtm_ternary_agency.py
No metaphysical or physical claims; all goals, routing and policies are supplied.
"""
import numpy as np
import csv
from pathlib import Path

N=512; K=4; D=3; PERIOD=8; T=384; EPOCH=64
RATES=(0.0,0.005,0.02,0.05)
MODES=('feedback','yoked_replay','shuffled_attention','motor_cut','blind_prediction')

def wrap(x): return (x+1)%3-1

def run(mode, goal, shocks, priority, routes, replay=None):
    b=np.zeros((N,K),dtype=np.int8)
    # field queues, nearest center at index 0; sensory travels inward,
    # motor travels outward. Initial boundary and sensory channels are zero.
    sense=np.zeros((D,N,K),dtype=np.int8)
    motor=np.zeros_like(sense)
    est=np.zeros_like(b)
    commands=np.zeros((T,N,K),dtype=np.int8)
    matched=np.zeros((T,N)); full=np.zeros_like(matched)
    attempted=np.zeros(N,int); delivered=np.zeros(N,int)
    for t in range(T):
        observation=sense[0].copy()
        arrival=motor[-1].copy()
        delivered+=np.count_nonzero(arrival,axis=1)
        b=wrap(b+arrival+shocks[t]).astype(np.int8)
        cmd=np.zeros_like(b)
        if t%PERIOD==0:
            if mode in ('yoked_replay','shuffled_attention','motor_cut'):
                cmd=replay[t].copy()
                if mode=='shuffled_attention':
                    # Same signs, pulse timing and count; random target sector.
                    cmd[:]=0
                    cmd[np.arange(N),routes[t//PERIOD]]=replay[t].sum(axis=1)
            else:
                seen=est if mode=='blind_prediction' else observation
                diff=wrap(goal[t]-seen)
                score=np.where(diff!=0,priority[t//PERIOD],-1)
                ix=score.argmax(axis=1)
                cmd[np.arange(N),ix]=diff[np.arange(N),ix]
                if mode=='blind_prediction': est=wrap(est+cmd).astype(np.int8)
        commands[t]=cmd
        attempted+=np.count_nonzero(cmd,axis=1)
        # Shift the sensory and motor signals in opposite directions.
        sense[:-1]=sense[1:].copy(); sense[-1]=b
        motor[1:]=motor[:-1].copy(); motor[0]=0 if mode=='motor_cut' else cmd
        matched[t]=(b==goal[t]).mean(axis=1); full[t]=(b==goal[t]).all(axis=1)
    return commands, matched, full, attempted, delivered

def main():
    rng=np.random.default_rng(20261211)
    # The center knows these desired states, not the disturbances.
    targets=rng.integers(-1,2,size=(T//EPOCH,K),dtype=np.int8)
    goal=np.repeat(targets,EPOCH,axis=0)[:,None,:]
    priority=rng.random((T//PERIOD,N,K))
    routes=rng.integers(K,size=(T//PERIOD,N))
    u=rng.random((T,N,K)); sign=rng.choice([-1,1],size=(T,N,K)).astype(np.int8)
    rows=[]
    print('Targets:',targets.tolist())
    for p in RATES:
        shocks=np.where(u<p,sign,0).astype(np.int8)
        base=run('feedback',goal,shocks,priority,routes)
        for mode in MODES:
            # Replay commands of another trial exposed to independent noise;
            # population pulse budget is exactly identical to feedback.
            rep=np.roll(base[0],1,axis=1) if mode=='yoked_replay' else base[0]
            out=base if mode=='feedback' else run(mode,goal,shocks,priority,routes,rep)
            _,m,f,a,d=out
            trial=m.mean(axis=0)
            paired=(base[1]-m).mean(axis=0)
            row=dict(noise=p,mode=mode,sector_match=trial.mean(),full_match=f.mean(),late_epoch_match=m.reshape(T//EPOCH,EPOCH,N)[:,EPOCH//2:].mean(),attempted_pulses=a.mean(),delivered_pulses=d.mean(),match_se=trial.std(ddof=1)/np.sqrt(N),feedback_advantage=paired.mean(),paired_se=paired.std(ddof=1)/np.sqrt(N))
            rows.append(row)
            print(f'{p:5.3f} {mode:19s} sector={row["sector_match"]:.4f} all={row["full_match"]:.4f} late={row["late_epoch_match"]:.4f} pulses={a.mean():.2f} delivered={d.mean():.2f} adv={paired.mean():.4f} se={row["paired_se"]:.4f}')
    dest=Path(__file__).with_name('rtm_ternary_agency_results.csv')
    with dest.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__': main()
