import numpy as np
# Extension of three_scale_experiment.py. Model units; no physical or moral inference.
N=8; K=100.; T=120; R=256; G=30
SEED=20261203
CAP=np.array([5.,5.]); TARGET=np.array([3.,3.5])
# 0 = restraint / truthful; 1 = local needs (voluntary) or inflated claim (quota); 2 = maximal extraction (voluntary only)
def episode(types, demand, rates, rule, penalty=0.):
    m=len(types); C=np.full(m,70.); B=np.broadcast_to(TARGET,(m,N,2)).copy()
    missed=np.zeros((m,N,2)); required=np.zeros_like(missed); total_gen=np.zeros(m); consumed=np.zeros(m); waste=np.zeros(m); fee=np.zeros(m); minC=C.copy(); path=[]
    init=C+B.sum((1,2)); claims=np.zeros((m,N)); delivered=np.zeros((m,N))
    for t,r in enumerate(rates):
        D=demand[:,t]; regen=r*C*(1-C/K); total_gen+=regen; available=C+regen
        need=np.maximum(0,D+.4*(TARGET-B)); s=need.sum(2); honest=np.minimum(1.5,s)
        if rule=='voluntary':
            request=np.where(types==0,np.minimum(honest,(.65*C/60)[:,None]),np.where(types==1,honest,1.5))
            budget=available; effective=request
        else:
            # A collective withdrawal ceiling is supplied. Both types can access it.
            budget=np.minimum(available,N*.65*C/60)
            request=np.where(types==0,honest,np.minimum(1.5,2*honest))
            effective=honest if rule in ('verified','verified_fee') else request
        total=effective.sum(1); actual=effective*np.minimum(1,budget/np.maximum(total,1e-12))[:,None]
        claims+=request; delivered+=actual
        # Verification fee is an explicit additional maintenance cost, only for inflated claims.
        extra=np.where((types==1)&(request>honest+1e-12),penalty,0.) if rule=='verified_fee' else np.zeros_like(actual)
        D=D.copy(); D[:,:,1]+=extra
        weights=np.divide(need,s[:,:,None],out=D/D.sum(2,keepdims=True),where=s[:,:,None]>1e-12)
        C=np.maximum(0,available-actual.sum(1)); minC=np.minimum(minC,C)
        pre=B+actual[:,:,None]*weights; met=np.minimum(pre,D); missed+=D-met; required+=D; consumed+=met.sum((1,2))
        post=pre-met; w=np.maximum(post-CAP,0); waste+=w.sum((1,2)); B=np.minimum(post,CAP)
        path.append(C.mean())
    err=np.max(np.abs(C+B.sum((1,2))-(init+total_gen-consumed-waste)))
    # Reproductive proxy: fulfillment of maintenance and terminal reserves, not strategy labels.
    loss=missed.sum(2)/required.sum(2); reserve=B.sum(2)/CAP.sum()
    score=1-loss+0.15*reserve
    return dict(score=score,miss=loss,C=C,minC=minC,err=err,path=np.array(path),delivered=delivered,claims=claims)
def environment(rng,m):
    d=np.maximum(.05,rng.normal([.24,.30],[.045,.055],size=(m,T,N,2)))
    for j in range(m):
        for t in (30,90):
            a=rng.integers(N); k=rng.integers(2); d[j,t:t+10,a,k]+=.18
    return d
rates=np.where((np.arange(T)>=35)&(np.arange(T)<75),.13,.24)

def invasion(rule,penalty=0.,m=R):
    rng=np.random.default_rng(SEED); d=environment(rng,m)
    results=[]
    for resident,invader in ([(0,1),(0,2),(1,0),(2,0)] if rule=='voluntary' else [(0,1),(1,0)]):
        types=np.full((m,N),resident); types[:,0]=invader
        z=episode(types,d,rates,rule,penalty)
        # Match each trial's invader to mean resident score. Positions exchangeable in expectation.
        delta=z['score'][:,0]-z['score'][:,1:].mean(1)
        results.append((resident,invader,delta.mean(),delta.std(ddof=1)/np.sqrt(m),z['C'].mean(),z['miss'][:,0].mean(),z['miss'][:,1:].mean(),z['err']))
    return results

def evolution(rule,penalty=0.,selection=10.,mutation=.01,group_selection=0.):
    rng=np.random.default_rng(SEED+1); k=3 if rule=='voluntary' else 2
    types=np.tile(np.arange(N)%k,(R,1)); freq=[np.bincount(types.ravel(),minlength=k)/types.size]; stocks=[]; misses=[]; maxerr=0.
    for gen in range(G):
        d=environment(rng,R); z=episode(types,d,rates,rule,penalty); maxerr=max(maxerr,z['err']); stocks.append(z['C'].mean()); misses.append(z['miss'].mean())
        # Within-population selection only; independent generations with renewed stock.
        w=np.exp(selection*(z['score']-z['score'].max(1,keepdims=True))); cum=np.cumsum(w/w.sum(1,keepdims=True),axis=1)
        ix=np.minimum(N-1,(rng.random((R,N,1))>cum[:,None,:]).sum(2)); types=np.take_along_axis(types,ix,axis=1)
        if group_selection:
            # Group fitness is mean individual score; select entire offspring groups.
            gs=z["score"].mean(1); gw=np.exp(group_selection*(gs-gs.max())); parents=rng.choice(R,R,p=gw/gw.sum()); types=types[parents]
        u=rng.random((R,N)); new=rng.integers(k,size=(R,N)); types=np.where(u<mutation,new,types)
        freq.append(np.bincount(types.ravel(),minlength=k)/types.size)
    return np.array(freq),np.array(stocks),np.array(misses),maxerr
if __name__=='__main__':
    for rule,p in [('voluntary',0.),('proportional',0.),('verified',0.),('verified_fee',.02)]:
        print('\n',rule,p,flush=True)
        for z in invasion(rule,p): print('invasion',np.round(z,6),flush=True)
        f,c,m,e=evolution(rule,p); print('frequency',[(i,np.round(f[i],4).tolist()) for i in (0,5,10,20,30)],flush=True); print('stock',np.round(c[[0,9,19,29]],3),'miss',np.round(m[[0,9,19,29]],4),'error',e,flush=True)
    f,c,m,e=evolution('proportional',selection=0.); print('\nneutral control',f[-1],flush=True)
    for p in (.005,.01,.05):
        print('fee sensitivity',p,invasion('verified_fee',p)[0],flush=True)

    for gs in (2.,10.,30.):
        f,c,m,e=evolution("voluntary",group_selection=gs); print("group selection",gs,"frequency",np.round(f[-1],4),"stock",round(c[-1],3),"miss",round(m[-1],4),flush=True)
