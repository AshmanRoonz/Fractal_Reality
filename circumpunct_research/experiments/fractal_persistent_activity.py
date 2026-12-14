"""Test the role of persistent externally supplied activity patterns; same local rules as fractal_activity_geometry.py."""
import numpy as np, pandas as pd
from numba import njit
from fractal_activity_geometry import contains,replace,grad,red_change,metrics,initial,OUT
@njit
def run(a,seed,alpha,beta,persistent,epochs=500,proposals=24,channels=24):
    np.random.seed(seed); n,d=a.shape
    labels=np.random.permutation(np.arange(n)%4)
    signatures=np.random.random((4,channels))-.5
    accepted=0; valid=0; error=0.
    for ep in range(epochs):
        working=labels.copy() if persistent else np.random.permutation(labels)
        u=.1*(np.random.random((n,channels))-.5)
        for i in range(n):u[i]+=signatures[working[i]]
        for k in range(channels):u[:,k]-=np.mean(u[:,k])
        for t in range(3):
            v=.5*u
            for i in range(n):
                for j in a[i]:
                    for k in range(channels):v[i,k]+=.5/d*u[j,k]
            u=v
        for k in range(channels):error=max(error,abs(np.sum(u[:,k])))
        for _ in range(proposals):
            i=np.random.randint(n); j=a[i,np.random.randint(d)]; k=a[j,np.random.randint(d)]; l=a[k,np.random.randint(d)]
            if i==k or i==l or j==l or contains(a,i,k) or contains(a,j,l):continue
            valid+=1
            dg=(grad(u,i,k)+grad(u,j,l)-grad(u,i,j)-grad(u,k,l))/2
            dr=(red_change(a,u,i,j,k)+red_change(a,u,j,i,l)+red_change(a,u,k,l,i)+red_change(a,u,l,k,j))/4
            score=alpha*dg-beta*dr
            if score>=0 or np.random.random()<np.exp(8*score):
                replace(a,i,j,k);replace(a,j,i,l);replace(a,k,l,i);replace(a,l,k,j);accepted+=1
    return a,labels,accepted,valid,error

def main():
    rows=[]
    rules={'neutral':(0,0),'transport':(1,0),'transport_novelty':(1,1),'coherence':(-1,0)}
    for rep in range(6):
        a=initial(8,'random',600+rep)
        for fixed in [False,True]:
            for name,(alpha,beta) in rules.items():
                b,labels,acc,val,err=run(a.copy(),900+rep,alpha,beta,fixed)
                before=np.mean(labels[:,None]==labels[a]); after=np.mean(labels[:,None]==labels[b]);
                rows.append(dict(rep=rep,persistent=fixed,rule=name,initial_same_type=before,final_same_type=after,accepted=acc,valid=val,proposals=12000,mass_error=err,**metrics(b)))
    df=pd.DataFrame(rows);df.to_csv(OUT/'fractal_persistent_activity.csv',index=False)
    print(df.groupby(['persistent','rule'])[['initial_same_type','final_same_type','mean_distance','components','squares_per_node','gap','accepted']].mean().round(4).to_string()); print('max error',df.mass_error.max())
if __name__=='__main__':main()
