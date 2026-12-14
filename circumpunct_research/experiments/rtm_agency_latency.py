"""Latency sensitivity of the agency model. Requires rtm_ternary_agency.py."""
import csv
from pathlib import Path
import numpy as np
import rtm_ternary_agency as m

def main():
    rng=np.random.default_rng(20261211)
    targets=rng.integers(-1,2,size=(m.T//m.EPOCH,m.K),dtype=np.int8)
    goal=np.repeat(targets,m.EPOCH,axis=0)[:,None,:]
    priority=rng.random((m.T//m.PERIOD,m.N,m.K))
    routes=rng.integers(m.K,size=(m.T//m.PERIOD,m.N))
    u=rng.random((m.T,m.N,m.K)); sign=rng.choice([-1,1],size=(m.T,m.N,m.K)).astype(np.int8)
    rows=[]
    for p in (0.,0.005,0.02):
        shocks=np.where(u<p,sign,0).astype(np.int8)
        for d in (1,2,3,4,5,6,8,12):
            m.D=d
            _,matched,full,a,_=m.run('feedback',goal,shocks,priority,routes)
            row=dict(noise=p,one_way_delay=d,round_trip=2*d,match=matched.mean(),full_match=full.mean(),late_match=matched.reshape(m.T//m.EPOCH,m.EPOCH,m.N)[:,m.EPOCH//2:].mean(),pulses=a.mean())
            rows.append(row)
            print(p,d,*(round(row[k],4) for k in ('match','full_match','late_match','pulses')))
    with Path(__file__).with_name('rtm_agency_latency_results.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':main()
