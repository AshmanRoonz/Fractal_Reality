"""Experiment 24: simplified spatial commons, not wave dynamics. numpy + matplotlib."""
import numpy as np,json
from pathlib import Path
OUT=Path(__file__).parent
N=8;T=80;H=6;SEEDS=list(range(2400,2416));S=len(SEEDS)
A=np.array([0.,.04,.08,.12,.18,.26,.36]);EPS=.03;W=.65
MODES=['selfish','collective_only','arithmetic','mutual','fixed_0.08','fixed_0.12']
SCENARIOS=['normal','scarcity','local_damage']
P=.5*np.eye(N)+.25*np.roll(np.eye(N),1,axis=1)+.25*np.roll(np.eye(N),-1,axis=1)
def step(x,r,a,g):
    flow=a[..., :,None]*P*r[...,None,:]
    h=flow.sum(-1);after=r-flow.sum(-2)
    renew=g*after*(1-after)+.012*(1-after)
    diff=.08*(np.roll(after,1,axis=-1)+np.roll(after,-1,axis=-1)-2*after)
    return np.clip(x+.95*h-.022-.035*x-.04*a*a,0,1),np.clip(after+renew+diff,0,1),h

def score(x,r,mode,i):
    if mode=='selfish':return x[...,i]
    rr=r.mean(-1)
    if mode=='collective_only':return rr
    if mode=='arithmetic':return W*x.mean(-1)+(1-W)*rr
    return W*np.log(x+EPS).mean(-1)+(1-W)*np.log(rr+EPS)

def plan(x,r,a,g,mode,order,horizon):
    for i in order:
        cand=np.repeat(a[:,None,:],len(A),axis=1);cand[:,:,i]=A
        xx=np.repeat(x[:,None,:],len(A),axis=1);rr=np.repeat(r[:,None,:],len(A),axis=1)
        val=np.zeros(xx.shape[:-1]);gg=g[:,None,:]
        for k in range(horizon):
            xx,rr,_=step(xx,rr,cand,gg);val+=score(xx,rr,mode,i)
        a[:,i]=A[np.argmax(val,axis=1)]
    return a

def run(scenario,mode,horizon=H):
    rngs=[np.random.default_rng(i) for i in SEEDS];x=np.array([q.uniform(.42,.88,N) for q in rngs]);r=np.array([q.uniform(.6,.95,N) for q in rngs]);g=np.array([q.uniform(.29,.40,N) for q in rngs]);victim=np.array([q.integers(N) for q in rngs]);a=np.full_like(x,.08);rows=[]
    for t in range(T):
        gg=g.copy()
        if scenario=='scarcity' and 20<=t<52:gg*=.45
        if scenario=='scarcity' and t==20:r*=.65
        if scenario=='local_damage' and t in (20,44):
            x[np.arange(S),victim]*=.20;r[np.arange(S),victim]*=.35
        if mode.startswith('fixed'):a.fill(float(mode.split('_')[1]))
        else:a=plan(x,r,a,gg,mode,np.random.default_rng(9000+t).permutation(N),horizon)
        x,r,h=step(x,r,a,gg);rows.append(dict(integrity=x.copy(),resource=r.copy(),actions=a.copy(),harvest=h.copy()))
    return {k:np.stack([row[k] for row in rows],axis=1) for k in rows[0]}

def metrics(d):
    x=d['integrity'];r=d['resource'];a=d['actions'];rr=r.mean(-1);avg=x.mean(-1);mn=x.min(-1);geom=np.exp(W*np.log(x+EPS).mean(-1)+(1-W)*np.log(rr+EPS))-EPS
    return dict(mean_integrity=avg.mean(1),mean_resource=rr.mean(1),minimum_integrity=mn.mean(1),joint_geom=geom.mean(1),final_integrity=avg[:,-1],final_resource=rr[:,-1],low_integrity_fraction=(x<.25).mean((1,2)),mean_harvest_action=a.mean((1,2)),final_min=mn[:,-1])
def main():
    summary={};runs={}
    for scenario in SCENARIOS:
        summary[scenario]={};runs[scenario]={}
        for mode in MODES:
            d=run(scenario,mode);m=metrics(d);runs[scenario][mode]={k:v.tolist() for k,v in d.items()};summary[scenario][mode]={k:float(v.mean()) for k,v in m.items()};summary[scenario][mode]['per_seed']={k:v.tolist() for k,v in m.items()};print(scenario,mode,{k:round(v,3) for k,v in summary[scenario][mode].items() if k!='per_seed'},flush=True)
    (OUT/'circumpunct_mutual_flourishing_results.json').write_text(json.dumps(dict(parameters=dict(N=N,T=T,H=H,seeds=SEEDS,actions=A.tolist(),weight=W,eps=EPS,access_matrix=P.tolist()),summary=summary,runs=runs),separators=(',',':')))
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    for key,label in [('integrity','Mean individual integrity'),('resource','Mean shared resource')]:
        plt.figure(figsize=(9,4.8))
        for mode in MODES:
            y=np.array(runs['scarcity'][mode][key]).mean((0,2));plt.plot(np.arange(1,T+1),y,label=mode.replace('_',' '))
        plt.axvspan(21,52,alpha=.10,label='Scarcity period');plt.ylim(0,1.03);plt.xlabel('Simulation step');plt.ylabel(label);plt.title('Experiment 24: '+label+' during scarcity');plt.legend(ncol=2,fontsize=8);plt.tight_layout();plt.savefig(OUT/f'circumpunct_mutual_{key}.png',dpi=150);plt.close()
if __name__=='__main__':main()
