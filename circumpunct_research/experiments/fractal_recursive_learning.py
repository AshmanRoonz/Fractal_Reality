import numpy as np
import csv
from pathlib import Path

THETA=.8; G=.12; ETA=.2; Q=.2; SIGMA=.1; STEPS=600; TRIALS=16
SCENARIOS=['consensus_only','greedy_only','one_sided_unbiased','one_sided_biased','paired_biased','paired_gain_error']
TIMES={0,10,25,50,100,200,400,600}

def tree(depth):
    # ball around an arbitrary vertex in the infinite 3-regular tree
    # root is a focal vertex, not an ontological first node
    adj=[[0,0,0]]; shell=[0]
    for d in range(depth):
        new=[]
        for i in shell:
            for slot in range(3) if i==0 else range(1,3):
                j=len(adj); adj[i][slot]=j; adj.append([i,j,j]); new.append(j)
        shell=new
    return np.array(adj)

def run(depth, scenario, seed):
    rng=np.random.default_rng(seed); adj=tree(depth); n=len(adj)
    x=np.full((TRIALS,n),.2); rows=[]
    for t in range(STEPS+1):
        if t in TIMES:
            rows.append(dict(depth=depth,nodes=n,scenario=scenario,time=t,mean=x.mean(),rmse=np.sqrt(np.mean((x-THETA)**2)),root_mean=x[:,0].mean(),root_rmse=np.sqrt(np.mean((x[:,0]-THETA)**2)),spread=np.sqrt(np.mean((x-x.mean(axis=1,keepdims=True))**2))))
        if t==STEPS: break
        diff=sum(x[:,adj[:,i]]-x for i in range(3))
        if scenario=='consensus_only':
            x+=G*diff; continue
        active=(x>.6) if scenario=='greedy_only' else rng.random(x.shape)<Q
        b=.3 if scenario in ['one_sided_biased','paired_biased','paired_gain_error'] else 0
        gain=.25 if scenario=='paired_gain_error' else 0
        noise1=rng.normal(0,SIGMA,x.shape); noise2=rng.normal(0,SIGMA,x.shape)
        yp=(1+gain)*THETA+b+noise1
        if scenario.startswith('paired'):
            ym=-(1+gain)*THETA+b+noise2
            estimate=(yp-ym)/2
        else:
            y2=(1+gain)*THETA+b+noise2
            estimate=(yp+y2)/2
        x+=G*diff+ETA*active*(estimate-x)
    return rows

if __name__=='__main__':
    rows=[]
    for depth in (3,6,9):
        for i,scenario in enumerate(SCENARIOS):
            rows.extend(run(depth,scenario,20261212+100*depth+i))
    path=Path(__file__).with_name('fractal_recursive_learning_results.csv')
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for r in rows:
        if r['time']==600 or (r['depth']==9 and r['scenario']=='paired_biased'):
            print(r['depth'],r['nodes'],r['scenario'],r['time'],*(round(r[k],5) for k in ['mean','rmse','root_mean','root_rmse','spread']))
