"""Fractal Reality, Test 6: self-organized activity/rest through a shared field.

Seven private center states interact ONLY via one shared field H. No external
periodic stimulus, clock, imposed sleep state, or switches between wake/sleep.
A finite energy reservoir has continuous replenishment and consumption.
Activity suppresses future activity through a slower fatigue variable.

This is an illustrative nonlinear dynamical system, not a model of subjective
experience, neural sleep, physical consciousness, or an energy-conserving field.
The field is a dimensionless signal; E is a resource state with a tracked budget.

Run: python fractal_reality_test6.py
Requirements: numpy, matplotlib; produces graphics, CSV, and a short summary.
"""
from pathlib import Path
import csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=Path(__file__).resolve().parent
N=7
SEED=20261123
ARMS=['full','no_field_input','no_fatigue','no_replenishment','fixed_resource']
PARAM=dict(
    tau_activity=.65, tau_field=1.8, tau_fatigue=15.0,
    field_gain=.65, self_gain=1.55, fatigue_gain=2.05,
    energy_gain=.44, bias=.8, steepness=11.0,
    replenishment=.055, consumption=.13,
    energy_half_saturation=.045,
)
COLORS={'full':'#5FE3A1','no_field_input':'#EFA3A9',
        'no_fatigue':'#E7CA77','no_replenishment':'#A2BCF1',
        'fixed_resource':'#C8A1EF'}

def run_model(trials=48,T=620,dt=.1,seed=SEED):
    rng=np.random.default_rng(seed)
    B=len(ARMS)
    thresh=rng.normal(1.05,.035,(trials,N))[:,None,:]
    egain=rng.uniform(.9,1.1,(trials,N))[:,None,:]
    a=np.repeat(rng.uniform(.05,.15,(trials,1,N)),B,axis=1)
    fatigue=np.repeat(rng.uniform(.02,.1,(trials,1,N)),B,axis=1)
    fatigue[:,2,:]=0
    H=np.zeros((trials,B))
    E=np.full((trials,B),.9)
    budget_J=np.zeros_like(E)
    budget_P=np.zeros_like(E)
    stride=max(1,int(round(.5/dt)))
    steps=round(T/dt)
    num=(steps-1)//stride+1
    time=np.empty(num)
    mean_activity=np.empty((num,trials,B),dtype=np.float32)
    center_activity=np.empty((num,trials,B,N),dtype=np.float32)
    field=np.empty((num,trials,B),dtype=np.float32)
    energy=np.empty((num,trials,B),dtype=np.float32)
    avg_fatigue=np.empty((num,trials,B),dtype=np.float32)
    inflow=np.empty((num,trials,B),dtype=np.float32)
    output=np.empty((num,trials,B),dtype=np.float32)
    for step in range(steps):
        ab=a.mean(axis=2)
        q=egain*(.8*a+.2*a*a)  # private expression, other centers cannot read a_i
        qbar=q.mean(axis=2)    # contributions enter only the common field
        # Center receives H alone, never another a_i/f_i
        coupling=np.full((trials,B),PARAM['field_gain'])
        coupling[:,1]=0
        drive=(PARAM['bias']+PARAM['self_gain']*a+
               coupling[:,:,None]*H[:,:,None]-
               PARAM['fatigue_gain']*fatigue+
               PARAM['energy_gain']*E[:,:,None]-thresh)
        sigmoid=1/(1+np.exp(-np.clip(PARAM['steepness']*drive,-32,32)))
        max_activity=E/(E+PARAM['energy_half_saturation'])
        da=(-a+max_activity[:,:,None]*sigmoid)/PARAM['tau_activity']
        df=(a-fatigue)/PARAM['tau_fatigue']
        df[:,2,:]=-fatigue[:,2,:]/5.0  # fatigue-free control
        dh=(-H+qbar)/PARAM['tau_field']
        J=PARAM['replenishment']*(1-E)
        J[:,3]=0.0  # finite initial energy; no more resource arrives
        P=PARAM['consumption']*E*ab
        dE=J-P
        if step % stride==0:
            idx=step//stride
            time[idx]=step*dt
            mean_activity[idx]=ab
            center_activity[idx]=a
            field[idx]=H
            energy[idx]=E
            avg_fatigue[idx]=fatigue.mean(axis=2)
            inflow[idx]=J
            output[idx]=P
        a += dt*da
        fatigue += dt*df
        H += dt*dh
        E += dt*dE
        E[:,4]=.9  # fixed-resource control: effectively unlimited replenishment
        budget_J += dt*J
        budget_P += dt*P
    # Energy-conserving arms have identity E(t) - E(0) = integrated(J-P)
    residual=E-.9-budget_J+budget_P
    budget_error=float(np.max(np.abs(residual[:,:4])))
    if not np.isfinite(mean_activity).all() or not np.isfinite(E).all():
        raise RuntimeError('Nonfinite state in model')
    if np.min(E)<0 or np.max(E)>1.01 or np.min(a)<0 or np.max(a)>1.01:
        raise RuntimeError('State escaped the stipulated range')
    return dict(time=time, activity=mean_activity, centers=center_activity,
                field=field, energy=energy, fatigue=avg_fatigue,
                inflow=inflow, output=output, budget_error=budget_error,
                final_energy=E,budget_input=budget_J,budget_spent=budget_P)

def stats_for_run(r,tail_start=220):
    ix=r['time']>=tail_start
    data=r['activity'][ix].astype(float)
    centers=r['centers'][ix].astype(float)
    tm=r['time'][ix]
    trial_rows=[]
    for tr in range(data.shape[1]):
      for ar, name in enumerate(ARMS):
        y=data[:,tr,ar]
        up=np.where((y[:-1]<.65)&(y[1:]>=.65))[0]
        periods=np.diff(tm[up]) if len(up)>1 else np.array([])
        # pairwise temporal correlation of activity for 7 different centers
        raw=centers[:,tr,ar,:]
        z=raw-raw.mean(axis=0,keepdims=True)
        sd=np.sqrt(np.mean(z*z,axis=0))
        corr=(z.T@z)/(z.shape[0]*np.maximum(sd[:,None]*sd[None,:],1e-12))
        cval=np.mean(corr[np.triu_indices(N,1)])
        trial_rows.append(dict(
            trial=tr+1,condition=name,
            cycles=int(len(up)),
            median_period=float(np.median(periods)) if len(periods) else float('nan'),
            low_fraction=float(np.mean(y<.15)),
            high_fraction=float(np.mean(y>.65)),
            activity_mean=float(y.mean()),
            activity_temporal_sd=float(y.std()),
            between_center_temporal_correlation=float(cval),
            mean_spatial_center_sd=float(np.mean(raw.std(axis=1))),
            final_resource=float(r['final_energy'][tr,ar]),
            resource_supplied=float(r['budget_input'][tr,ar]),
            resource_consumed=float(r['budget_spent'][tr,ar]),
        ))
    return trial_rows

def export_results(rows):
    with open(OUT/'fractal_test6_results.csv','w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)

def setup(figsize=(12,6)):
    fig,ax=plt.subplots(figsize=figsize,facecolor='#07110d')
    ax.set_facecolor('#07110d')
    for sp in ax.spines.values():sp.set_color('#476651')
    ax.tick_params(colors='#d8f4e3')
    ax.grid(color='#8ebba0',alpha=.18)
    ax.xaxis.label.set_color('#d8f4e3')
    ax.yaxis.label.set_color('#d8f4e3')
    return fig,ax

def plot_cycles(r):
    fig,ax=setup((12.6,5.8))
    t=r['time']; ts=(t>=240)&(t<=490)
    ax.plot(t[ts],r['activity'][ts,0,0],color=COLORS['full'],label='Mean center activity',lw=2.3)
    ax.plot(t[ts],r['field'][ts,0,0],color='#F5D18E',label='Shared field amplitude',lw=1.7,alpha=.9)
    ax.plot(t[ts],r['energy'][ts,0,0],color='#9CACFC',label='Energy reservoir',lw=1.7)
    ax.plot(t[ts],r['fatigue'][ts,0,0],color='#D5A2D9',label='Mean center fatigue',lw=1.5)
    ax.axhline(.65,color='#DBF1E3',lw=.8,alpha=.4,ls='--')
    ax.axhline(.15,color='#DBF1E3',lw=.8,alpha=.4,ls='--')
    ax.set(title='Test 6: Autonomous high-activity / low-activity cycles (example trial)',xlabel='Simulated time (no programmed sleep schedule)',ylabel='Model state, normalized units',ylim=(0,1.05))
    ax.title.set_color('#d0ffe5');ax.legend(facecolor='#10251a',labelcolor='#eefff3',loc='upper right',fontsize=9,ncol=2)
    fig.tight_layout();fig.savefig(OUT/'fractal_test6_spontaneous_cycles.png',dpi=175,facecolor=fig.get_facecolor());plt.close(fig)

def plot_controls(r):
    fig,ax=setup((12.6,5.8))
    t=r['time']; ix=(t>=275)&(t<=520)
    for i,name in enumerate(ARMS):
        if name=='fixed_resource':continue
        ax.plot(t[ix],r['activity'][ix,0,i],label=name.replace('_',' '),color=COLORS[name],lw=2 if i==0 else 1.5,alpha=.95)
    ax.set(title='Ablation controls: field coupling, fatigue, and replenishment',xlabel='Simulated time',ylabel='Mean activity across seven centers',ylim=(0,1.1))
    ax.title.set_color('#d0ffe5')
    ax.legend(facecolor='#10251a',labelcolor='#eefff3')
    fig.tight_layout();fig.savefig(OUT/'fractal_test6_controls.png',dpi=175,facecolor=fig.get_facecolor());plt.close(fig)

def plot_synchrony(r):
    fig,ax=setup((12.6,5.9))
    t=r['time']; ix=(t>=280)&(t<=440)
    for j in range(N):
        ax.plot(t[ix],r['centers'][ix,0,0,j],alpha=.63,lw=1.3)
    ax.set(title='Private centers: synchronized activity mediated by the common field',xlabel='Simulated time',ylabel='Individual center activity',ylim=(0,1.05))
    ax.title.set_color('#d0ffe5')
    fig.tight_layout();fig.savefig(OUT/'fractal_test6_private_centers.png',dpi=175,facecolor=fig.get_facecolor());plt.close(fig)

def main():
    r=run_model()
    rows=stats_for_run(r)
    export_results(rows)
    plot_cycles(r);plot_controls(r);plot_synchrony(r)
    def sub(arm):return [x for x in rows if x['condition']==arm]
    full=sub('full')
    unc=sub('no_field_input')
    fatigueless=sub('no_fatigue')
    nofeed=sub('no_replenishment')
    fixed=sub('fixed_resource')
    def med(rows,k):return np.median([x[k] for x in rows])
    fmt=lambda v:f'{v:.3f}'
    fullperiods=np.array([x['median_period'] for x in full],dtype=float)
    regular=np.sum([(x['cycles']>=5 and x['high_fraction']>.10 and x['low_fraction']>.10) for x in full])
    # Integration resolution robustness on identical initial parameters.
    rfast=run_model(trials=12,T=520,dt=.05)
    rcoarse=run_model(trials=12,T=520,dt=.2)
    rf=stats_for_run(rfast,220)
    rc=stats_for_run(rcoarse,220)
    periods_res=[(dt, np.median([z['median_period'] for z in rr if z['condition']=='full'])) for dt,rr in ((.05,rf),(.1,rows),(.2,rc))]
    summary=f'''FRACTAL REALITY TEST 6, NUMERICAL SUMMARY
Seven private centers interact through one shared scalar field; NO scheduled wake/sleep, time-dependent stimulus, or imposed switch.
Trials: 48. Simulated time: 620. Step: 0.1. Random seed: {SEED}.
Spontaneous cycling in full model (>=5 low-to-high events and significant high+low occupancy): {regular}/48.
Median full-model low-to-high cycles: {med(full,'cycles'):.0f}.
Median full-model cycle period: {np.nanmedian(fullperiods):.2f} time units (across trials).
Median full-model fraction of time low (<0.15): {med(full,'low_fraction'):.3f}.
Median full-model fraction of time high (>0.65): {med(full,'high_fraction'):.3f}.
Median mean pairwise correlation, full: {med(full,'between_center_temporal_correlation'):.3f}; with shared-field input removed: {med(unc,'between_center_temporal_correlation'):.3f}.
Median between-center standard deviation, full: {med(full,'mean_spatial_center_sd'):.4f}, without field input: {med(unc,'mean_spatial_center_sd'):.4f}.
Median late activity SD, no fatigue: {med(fatigueless,'activity_temporal_sd'):.5f}; no replenishment: {med(nofeed,'activity_temporal_sd'):.5f}.
Median late activity mean, no fatigue: {med(fatigueless,'activity_mean'):.4f}; no replenishment: {med(nofeed,'activity_mean'):.4f}.
Median low-to-high cycles with fixed resource: {med(fixed,'cycles'):.0f}.
Maximum energy accounting residual across finite-resource control arms: {r['budget_error']:.2e}.
Time-step test full median periods: {periods_res}.

INTERPRETATION: This parameterized nonlinear dynamical system exhibits a relaxation oscillation in resource-supported feedback + slow fatigue. The replenishment is an ongoing ENERGY INPUT, not a time-varying sensory stimulus. The shared field promotes synchronization; cycles can arise with local nonlinear feedback even if field coupling is absent. Fatigue is necessary for this selected attractor. Energy accounting is for the reservoir only: the field does not have a separately conserved physical energy. Fixed resource control can continue to cycle, showing reservoir depletion is NOT necessary for oscillations (fatigue is sufficient here). A rule for activity-dependent fatigue and energetic input has been built into the equations; emergence of oscillations is not equivalent to emergence of consciousness or real sleep.
'''
    (OUT/'fractal_test6_summary.txt').write_text(summary)
    print(summary)

if __name__=='__main__':main()
