import numpy as np, csv
from pathlib import Path
N,R,T=81,128,240
E=.1
SEED=20261213

def run(budget, seed):
    rng=np.random.default_rng(seed)
    # Three equally numerous importance classes; heterogeneous but stationary flip rates.
    w=np.tile(np.repeat([1.,3.,12.],27),(R,1))
    rates=rng.uniform(.005,.07,(R,N))
    true=np.empty((T,R,N),dtype=bool); true[0]=rng.random((R,N))<.5
    for t in range(1,T): true[t]=true[t-1]^(rng.random((R,N))<rates)
    obs=true^(rng.random((T,R,N))<E)
    tie=rng.random((T,R,N))*1e-10
    random=rng.random((T,R,N))
    rows=[]
    for policy in ['random','round_robin','uncertainty','weighted','weighted_coverage']:
        p=np.full((R,N),.5); age=np.zeros((R,N),int)
        acc=np.zeros((R,9)); count=0; maxage=np.zeros(R,int)
        for t in range(T):
            if t: p=rates+(1-2*rates)*p
            age+=1
            z=E+(1-2*E)*p
            # Expected decrease in posterior variance, via total variance.
            gain=(1-2*E)**2*p**2*(1-p)**2/(z*(1-z))
            if policy=='random': score=random[t]
            elif policy=='round_robin': score=age+tie[t]
            elif policy=='uncertainty': score=gain+tie[t]
            else: score=w*gain+tie[t]
            if policy=='weighted_coverage':
                reserve=max(1,budget//4)
                oldest=np.argsort(age+tie[t],axis=1)[:,-reserve:]
                np.put_along_axis(score,oldest,np.inf,axis=1)
            chosen=np.argsort(score,axis=1)[:,-budget:]
            pp=np.take_along_axis(p,chosen,axis=1); yy=np.take_along_axis(obs[t],chosen,axis=1)
            posterior=np.where(yy,(1-E)*pp/(E+(1-2*E)*pp),E*pp/(1-E-(1-2*E)*pp))
            np.put_along_axis(p,chosen,posterior,axis=1); np.put_along_axis(age,chosen,0,axis=1)
            if t>=40:
                err=(p-true[t])**2
                acc[:,0]+=err.mean(1); acc[:,1]+=(err*w).sum(1)/w.sum(1)
                for j in range(3): acc[:,2+j]+=err[:,j*27:(j+1)*27].mean(1)
                acc[:,5]+=age.mean(1); acc[:,6]+=(age>30).mean(1)
                acc[:,7]+=(chosen<27).sum(1)/budget
                acc[:,8]+=((p>=.5)==true[t]).mean(1)
                maxage=np.maximum(maxage,age.max(1)); count+=1
        for r in range(R): rows.append([budget,policy,r,*list(acc[r]/count),maxage[r]])
    return rows
if __name__=='__main__':
    rows=sum([run(b,SEED) for b in [4,8,16]],[])
    head=['budget','policy','trial','brier','weighted_brier','low_brier','mid_brier','high_brier','mean_age','fraction_age_over_30','low_query_fraction','accuracy','max_age']
    out=Path(__file__).with_suffix('.csv')
    with out.open('w') as f: wr=csv.writer(f);wr.writerow(head);wr.writerows(rows)
    for b in [4,8,16]:
        print('BUDGET',b)
        for pol in ['random','round_robin','uncertainty','weighted','weighted_coverage']:
            a=np.array([r[3:] for r in rows if r[0]==b and r[1]==pol]); print(pol, np.round(a.mean(0),4), 'max',a[:,-1].max())
