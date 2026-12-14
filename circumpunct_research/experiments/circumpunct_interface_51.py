import numpy as np, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT=Path(__file__).parent
# External reservoirs are prescribed; fluxes are signed, passive diffusion.
T=120.; dt0=.05

def environment(seed, n, dt, regime):
    rng=np.random.default_rng(seed); t=np.arange(0,T,dt); nt=len(t)
    # random smooth intermittent resource and toxin pulses; no shared events across trials
    N=np.full((nt,n),.22); Z=np.full((nt,n),.025)
    for j in range(n):
        for _ in range(15):
            c=rng.uniform(0,T); w=rng.uniform(.8,4.0); a=rng.uniform(.45,2.3)
            N[:,j]+=a*np.exp(-.5*((t-c)/w)**2)
            if regime=='correlated' and rng.random()<.75:
                Z[:,j]+=rng.uniform(.6,2.1)*np.exp(-.5*((t-c-rng.uniform(-1,1))/w)**2)
        for _ in range({'independent':13,'correlated':5,'harsh':24,'clean':2}[regime]):
            c=rng.uniform(0,T); w=rng.uniform(.6,3.5); a=rng.uniform(.45,2.1)
            Z[:,j]+=a*np.exp(-.5*((t-c)/w)**2)
    return N,Z

# Each model has max permeability p, toxin/resource permeability ratio q,
# and optional feedback on *internal* concentrations. Feedback incurs activity cost.
def run(N,Z,dt,params,keep=False):
    # vectorized over candidate policies and independent environments
    p=np.array([a[0] for a in params])[:,None]; q=np.array([a[1] for a in params])[:,None]; adapt=np.array([a[2] for a in params])[:,None]
    shape=(len(params),N.shape[1]); n=np.full(shape,.5); z=np.zeros(shape); h=np.ones(shape)*.85
    accum=np.zeros(shape); floor=np.ones(shape); intake=np.zeros(shape); toxin=np.zeros(shape); costacc=np.zeros(shape); below=np.zeros(shape); fluxout=np.zeros(shape); nbal=np.zeros(shape); zbal=np.zeros(shape)
    hist=[]; pnold=np.broadcast_to(p,shape).copy(); pzold=np.broadcast_to(p*q,shape).copy()
    for k in range(len(N)):
        # feedback opens nutrient channels under scarcity, closes toxin channels under stress.
        # when adapt=0 the gate is static. p_n never exceeds p, p_z never exceeds p*q.
        pn=p*((1-adapt)+adapt*(.12+.88/(1+(n/.45)**2)))
        pz=p*q*((1-adapt)+adapt*(.08+.92/(1+(z/.18)**2)))
        fn=pn*(N[k]-n); fz=pz*(Z[k]-z)
        # protection costs resources; static selectivity and gate motion both cost.
        gatecost=.035*np.abs(pn-pz)+.008*(np.abs(pn-pnold)+np.abs(pz-pzold))/dt
        avail=n/(.25+n)
        use=(.19+.12*h+gatecost)*avail
        clear=.32*z
        repair=.28*avail
        damage=.025+.65*z
        n+=dt*(fn-use); z+=dt*(fz-clear); h+=dt*(repair*(1-h)-damage*h)
        assert np.min(n)>-1e-10 and np.min(z)>-1e-10 and np.min(h)>=0 and np.max(h)<=1
        pnold=pn.copy(); pzold=pz.copy()
        if k>=int(20/dt):
            accum+=h*dt; floor=np.minimum(floor,h); below+=(h<.5)*dt
            intake+=np.maximum(fn,0)*dt; fluxout+=np.maximum(-fn,0)*dt; toxin+=np.maximum(fz,0)*dt; costacc+=gatecost*avail*dt
        nbal+=dt*(fn-use); zbal+=dt*(fz-clear)
        if keep and k%round(.25/dt)==0: hist.append(np.stack([h,n,z,pn,pz]))
    d=T-20
    result={'mean_integrity':accum/d,'min_integrity':floor,'fraction_below_half':below/d,'nutrient_influx':intake/d,'nutrient_efflux':fluxout/d,'toxin_influx':toxin/d,'gate_cost':costacc/d,'final_integrity':h,'balance_residual':max(float(np.max(np.abs(n-.5-nbal))),float(np.max(np.abs(z-zbal))))}
    if keep: result['history']=np.array(hist)
    return result

families={'sealed':[(0.,1.,0.)], 'open':[(1.,1.,0.)], 'static nonselective':[(p,1.,0.) for p in [.025,.05,.1,.2,.4,.7,1]], 'static selective':[(p,q,0.) for p in [.05,.1,.2,.4,.7,1] for q in [.05,.15,.4,.7,1]], 'adaptive selective':[(p,q,1.) for p in [.05,.1,.2,.4,.7,1] for q in [.05,.15,.4,.7,1]], 'adaptive nonselective':[]}
# A truly nonselective adaptive gate is added separately below by using same feedback for both species.
# instead omit it, as selective feedback on independent gates is not nonselective.
families.pop('adaptive nonselective')
params=sum(families.values(),[]); names=list(families)
trainN,trainZ=environment(1234,48,dt0,'independent'); tr=run(trainN,trainZ,dt0,params)
chosen=[]; offset=0
for name,opts in families.items():
    i=offset+int(np.argmax(tr['mean_integrity'][offset:offset+len(opts)].mean(axis=1))); chosen.append(params[i]); offset+=len(opts)
# Replay same adaptive permeability schedule in a different environment/trial, preserving marginal cost/gate profile, but removing feedback matching.
# This extra control is omitted; comparison is with best trained static selective policy.
summary={'model':{'T':T,'dt':dt0,'training_trials':48,'test_trials_per_regime':64,'training_seed':1234,'scoring_start':20,'policies':dict(zip(names,chosen))},'results':{},'resolution':{}}
all_data={}; keys=['mean_integrity','min_integrity','fraction_below_half','nutrient_influx','nutrient_efflux','toxin_influx','gate_cost','final_integrity']
for j,reg in enumerate(['independent','correlated','harsh','clean']):
    N,Z=environment(2000+j,64,dt0,reg); res=run(N,Z,dt0,chosen,keep=(j==1)); all_data[reg]=res
    summary['results'][reg]={name:{k:float(res[k][i].mean()) for k in keys} for i,name in enumerate(names)}
    summary['results'][reg]['balance_residual']=res['balance_residual']
    delta=res['mean_integrity'][-1]-res['mean_integrity'][-2]
    rng=np.random.default_rng(50+j); boot=delta[rng.integers(0,len(delta),(4000,len(delta)))].mean(axis=1)
    summary['results'][reg]['adaptive_minus_static']={'mean':float(delta.mean()),'paired_bootstrap_95':np.quantile(boot,[.025,.975]).tolist(),'wins':int((delta>0).sum())}
    N2,Z2=environment(2000+j,64,dt0/2,reg); res2=run(N2,Z2,dt0/2,chosen)
    summary['resolution'][reg]={'max_mean_integrity_change':float(np.max(np.abs(res2['mean_integrity'].mean(axis=1)-res['mean_integrity'].mean(axis=1)))),'max_trial_integrity_change':float(np.max(np.abs(res2['mean_integrity']-res['mean_integrity'])))}
    print(reg,[(name,round(res['mean_integrity'][i].mean(),4)) for i,name in enumerate(names)],summary['results'][reg]['adaptive_minus_static'],flush=True)
print('chosen',chosen,flush=True)
(OUT/'circumpunct_interface_51_results.json').write_text(json.dumps(summary,indent=2))
fig,axs=plt.subplots(2,2,figsize=(12,8),layout='constrained'); x=np.arange(len(names)); width=.19
for j,(reg,res) in enumerate(all_data.items()):
    axs[0,0].bar(x+(j-1.5)*width,res['mean_integrity'].mean(axis=1),width,label=reg)
    axs[0,1].bar(x+(j-1.5)*width,res['fraction_below_half'].mean(axis=1),width,label=reg)
for ax,title in zip(axs[0],['Mean integrity (higher is better)','Time below half integrity (lower is better)']):
    ax.set_xticks(x,names,rotation=25,ha='right'); ax.set_ylim(0,1); ax.set_title(title); ax.legend(fontsize=8)
r=all_data['correlated']; hist=r['history']; t=np.arange(len(hist))*.25
for i,name in enumerate(names): axs[1,0].plot(t,hist[:,0,i,:].mean(axis=1),label=name)
axs[1,0].set(xlabel='Time',ylabel='Mean integrity',title='Correlated disturbance test'); axs[1,0].legend(fontsize=8)
for j,(reg,res) in enumerate(all_data.items()):
    axs[1,1].scatter(res['nutrient_influx'].mean(axis=1),res['toxin_influx'].mean(axis=1),label=reg)
    for i in range(len(names)): axs[1,1].annotate(str(i+1),(res['nutrient_influx'][i].mean(),res['toxin_influx'][i].mean()),fontsize=8)
axs[1,1].set(xlabel='Nutrient influx',ylabel='Toxin influx',title='Exchange tradeoff (policy numbers 1–5)'); axs[1,1].legend(fontsize=8)
fig.suptitle('Experiment 51 | Boundaries as selective interfaces')
fig.savefig(OUT/'circumpunct_interface_51.png',dpi=160)
