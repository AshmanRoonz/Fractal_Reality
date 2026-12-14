#!/usr/bin/env python3
"""Circumpunct Physics Experiment 12: dynamic coupling, dissipation, and delay.

A test of *standard nonlinear oscillator physics*, not a new force or law.
Requires numpy scipy pandas matplotlib numba. Deterministic except for seeded holdouts.
Run: python circumpunct_experiment_12.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import brentq
from scipy.integrate import solve_ivp
from numba import njit

OUT=Path(__file__).resolve().parent
M=1.0; GAMMA=0.32; K=4.0; ALPHA=0.8; BETA=1.2
CA=0.8; CB=1.05; CC=0.9; TAU=0.8
DT=0.01


def equilibrium(bias):
    return brentq(lambda y: K*y + ALPHA*y*y + BETA*y**3 - CC*bias, -8, 8)

def curvature(bias):
    y=equilibrium(bias)
    return K+2*ALPHA*y+3*BETA*y*y

def predictions(omega, bias, feedback):
    ke=curvature(bias)
    factor=CA*CB
    stat=factor/ke
    markov=factor/(ke - M*omega**2 +1j*GAMMA*omega)
    full=factor/(ke - M*omega**2 +1j*GAMMA*omega + feedback*(1-np.exp(-1j*omega*TAU)))
    return stat,markov,full

@njit(cache=True)
def deriv(t, yp, vp, delayed, omega, bias, feedback, drive):
    return (CA*drive*np.cos(omega*t)+CC*bias-GAMMA*vp-K*yp-ALPHA*yp**2-BETA*yp**3-feedback*(yp-delayed))/M

@njit(cache=True)
def simulate_jit(omega, bias, feedback, drive, y0, dt, n_steps, n_delay, save_stride, last_start):
    # Delay interpolation at RK4 half-step; tau is an exact multiple of dt.
    y=np.empty(n_steps+1,dtype=np.float64)
    y[0]=y0
    v=0.0
    for n in range(n_steps):
        t=n*dt
        j=n-n_delay
        d0=y[j] if j>=0 else y0
        dhalf=0.5*((y[j] if j>=0 else y0)+(y[j+1] if j+1>=0 else y0))
        d1=y[j+1] if j+1>=0 else y0
        ycurr=y[n]
        ay1=deriv(t,ycurr,v,d0,omega,bias,feedback,drive)
        ky1=v
        ky2=v+dt*ay1/2
        ay2=deriv(t+dt/2,ycurr+dt*ky1/2,v+dt*ay1/2,dhalf,omega,bias,feedback,drive)
        ky3=v+dt*ay2/2
        ay3=deriv(t+dt/2,ycurr+dt*ky2/2,v+dt*ay2/2,dhalf,omega,bias,feedback,drive)
        ky4=v+dt*ay3
        ay4=deriv(t+dt,ycurr+dt*ky3,v+dt*ay3,d1,omega,bias,feedback,drive)
        y[n+1]=ycurr+dt*(ky1+2*ky2+2*ky3+ky4)/6
        v=v+dt*(ay1+2*ay2+2*ay3+ay4)/6
    save_indices=np.arange(last_start,n_steps+1,save_stride)
    return save_indices*dt,y[save_indices]


def measure(omega,bias,feedback,drive=0.012,dt=DT):
    y0=equilibrium(bias)
    n_delay=round(TAU/dt)
    if abs(n_delay*dt-TAU)>1e-10:raise ValueError('dt must divide delay')
    duration=max(190., 24*(2*np.pi/omega))
    n_steps=int(np.ceil(duration/dt))
    last_start=int(n_steps-(8*2*np.pi/omega)/dt)
    t,y=simulate_jit(omega,bias,feedback,drive,y0,dt,n_steps,n_delay,4,max(0,last_start))
    X=np.column_stack((np.ones(len(t)),np.cos(omega*t),np.sin(omega*t),np.cos(2*omega*t),np.sin(2*omega*t),np.cos(3*omega*t),np.sin(3*omega*t)))
    coef=np.linalg.lstsq(X,y,rcond=None)[0]
    response=(coef[1]-1j*coef[2])*CB/drive
    second_harmonic=np.hypot(coef[3],coef[4])/max(np.hypot(coef[1],coef[2]),1e-30)
    third_harmonic=np.hypot(coef[5],coef[6])/max(np.hypot(coef[1],coef[2]),1e-30)
    return response,float(second_harmonic),float(third_harmonic),float(coef[0]-y0)


def err(a,b):
    return abs(a-b)/max(abs(a),1e-12)


def add_trial(rows, split, omega,bias,feedback,drive):
    observed,harm2,harm3,shift=measure(omega,bias,feedback,drive)
    stat,markov,full=predictions(omega,bias,feedback)
    rows.append(dict(split=split,omega=omega,bias=bias,delay_feedback=feedback,drive=drive,
     observed_real=observed.real,observed_imag=observed.imag,observed_abs=abs(observed),observed_phase_deg=np.angle(observed,deg=True),
     static_real=stat.real,static_imag=0.0,markov_real=markov.real,markov_imag=markov.imag,full_real=full.real,full_imag=full.imag,
     static_relative_error=err(observed,stat),markov_relative_error=err(observed,markov),full_relative_error=err(observed,full),
     harmonic_2_over_1=harm2,harmonic_3_over_1=harm3,mean_shift=shift,k_eff=curvature(bias)))


def report():
    rows=[]
    freqs=[0.35,0.8,1.3,1.75,2.0,2.25,2.75,3.2]
    for feedback in [0.,0.9]:
        for bias in [-0.9,0.,0.9]:
            for omega in freqs:
                add_trial(rows,'frequency_sweep',omega,bias,feedback,0.012)
    # Deliberate finite-amplitude challenge: same *unfitted* linear-response formula.
    for feedback in [0.,0.9]:
        for drive in [0.15,0.45,0.9]:
            for omega in [1.75,2.0,2.25]:
                add_trial(rows,'amplitude_challenge',omega,0.,feedback,drive)
    rng=np.random.default_rng(120112)
    for j in range(24):
        add_trial(rows,'heldout_weak',float(rng.uniform(.45,3.1)),float(rng.uniform(-1.2,1.2)),float(rng.choice([0.,0.9])),0.012)
    df=pd.DataFrame(rows)
    df.to_csv(OUT/'circumpunct_experiment_12_trials.csv',index=False,float_format='%.11g')
    # Analytic third-party bias susceptibility d T_AB / d b_C (holds in weak-probe regime).
    deriv=[]
    h=.025
    for feedback in [0.,0.9]:
        for omega in [0.8,1.4,1.95,2.25,2.8]:
            atplus=measure(omega,h,feedback,0.012)[0]
            atminus=measure(omega,-h,feedback,0.012)[0]
            empirical=(atplus-atminus)/(2*h)
            ke=curvature(0)
            ke_prime=(2*ALPHA)*CC/ke
            denominator=ke-M*omega**2+1j*GAMMA*omega+feedback*(1-np.exp(-1j*omega*TAU))
            predicted=-CA*CB*ke_prime/(denominator**2)
            deriv.append(dict(feedback=feedback,omega=omega,predicted_real=predicted.real,predicted_imag=predicted.imag,measured_real=empirical.real,measured_imag=empirical.imag,relative_error=err(empirical,predicted)))
    ddf=pd.DataFrame(deriv)
    ddf.to_csv(OUT/'circumpunct_experiment_12_threeway.csv',index=False,float_format='%.11g')
    # Numerical convergence: refine dt for delayed model and cross-check no-delay with solve_ivp.
    settings=(2.25,0.8,0.9,0.012)
    coarse=measure(*settings,dt=0.02)[0]
    medium=measure(*settings,dt=0.01)[0]
    fine=measure(*settings,dt=0.005)[0]
    conv=pd.DataFrame([{'dt':0.02,'real':coarse.real,'imag':coarse.imag,'abs_diff_to_finest':abs(coarse-fine)},
     {'dt':0.01,'real':medium.real,'imag':medium.imag,'abs_diff_to_finest':abs(medium-fine)},
     {'dt':0.005,'real':fine.real,'imag':fine.imag,'abs_diff_to_finest':0}])
    conv.to_csv(OUT/'circumpunct_experiment_12_convergence.csv',index=False,float_format='%.12g')
    # solve_ivp truly independent integration for the no-delay equation.
    om=1.95; bias=0.7; amp=0.012
    y0=equilibrium(bias); t_final=max(190.,24*2*np.pi/om)
    def f(t,z):
        y,v=z
        return [v,(CA*amp*np.cos(om*t)+CC*bias-GAMMA*v-K*y-ALPHA*y*y-BETA*y**3)/M]
    sol=solve_ivp(f,(0,t_final),[y0,0],method='DOP853',rtol=2e-10,atol=1e-12,dense_output=True)
    t=np.linspace(t_final-8*2*np.pi/om,t_final,5001)
    Y=sol.sol(t)[0]
    X=np.column_stack([np.ones(len(t)),np.cos(om*t),np.sin(om*t)])
    c=np.linalg.lstsq(X,Y,rcond=None)[0]
    independent=CB/amp*(c[1]-1j*c[2])
    ordinary=measure(om,bias,0.,amp)[0]
    # Summaries.
    def subinfo(group):
        return {label:float(group[label].median()) for label in ['static_relative_error','markov_relative_error','full_relative_error']}
    print('\n=== FREQUENCY SWEEP ===')
    for feedback in [0.,0.9]:
        g=df[(df.split=='frequency_sweep') & (df.delay_feedback==feedback)]
        print('feedback',feedback,'n',len(g),'median errs',subinfo(g),'max full',g.full_relative_error.max())
    print('\n=== HELD OUT ===',subinfo(df[df.split=='heldout_weak']))
    for drive in [0.15,0.45,0.9]:
        g=df[(df.split=='amplitude_challenge')&(df.drive==drive)]
        print('drive',drive,'median full err',g.full_relative_error.median(),'max',g.full_relative_error.max(),'2nd median',g.harmonic_2_over_1.median(),'3rd median',g.harmonic_3_over_1.median())
    print('\nTHREE-WAY BIAS DERIVATIVE median relative err',ddf.relative_error.median(),'max',ddf.relative_error.max())
    print('delay convergence',conv.to_string(index=False))
    print('independent IVP comparison absolute',abs(independent-ordinary))
    # Representative selected cases with actual errors.
    show=df[(df.split=='frequency_sweep')&(df.bias==0.)&(df.omega.isin([.35,1.75,2.,2.25,3.2]))]
    print('\nRepresentative data:\n',show[['omega','delay_feedback','observed_abs','observed_phase_deg','static_relative_error','markov_relative_error','full_relative_error']].round(5).to_string(index=False))
    # Plots.
    plt.figure(figsize=(9.6,5.8))
    for fb in [0.,0.9]:
        g=df[(df.split=='frequency_sweep')&(df.bias==0.)&(df.delay_feedback==fb)].sort_values('omega')
        plt.plot(g.omega,g.observed_abs,'o-',label=f'Observed simulation, delay gain={fb}')
        pred=np.array([predictions(r.omega,0.,fb)[2] for r in g.itertuples()])
        plt.plot(g.omega,abs(pred),'--',label=f'Dynamic theory, delay gain={fb}')
    plt.axhline(abs(predictions(.1,0,0)[0]),linestyle=':',label='Static interaction prediction')
    plt.xlabel('Drive angular frequency (model units)');plt.ylabel('|A → B force response per unit A drive|')
    plt.title('Experiment 12: inertia and delayed feedback reshape coupling')
    plt.legend(fontsize=8);plt.grid(alpha=.24);plt.tight_layout()
    plt.savefig(OUT/'circumpunct_experiment_12_frequency.png',dpi=170);plt.close()

    fig,axes=plt.subplots(1,2,figsize=(11,4.4))
    for ix,fb in enumerate([0.,0.9]):
        g=df[(df.split=='frequency_sweep')&(df.bias==0.)&(df.delay_feedback==fb)].sort_values('omega')
        ax=axes[ix]
        ax.plot(g.omega,100*g.static_relative_error,'o-',label='Static')
        ax.plot(g.omega,100*g.markov_relative_error,'s-',label='Dynamic, no memory')
        ax.plot(g.omega,100*g.full_relative_error,'^-',label='Dynamic + delay')
        ax.set_yscale('log');ax.set_xlabel('Angular frequency');ax.set_ylabel('Relative complex-response error (%)');ax.set_title(f'Delay feedback = {fb}')
        ax.grid(alpha=.25);ax.legend(fontsize=8)
    fig.suptitle('The static model fails near resonance; delayed feedback matters')
    fig.tight_layout();fig.savefig(OUT/'circumpunct_experiment_12_model_errors.png',dpi=170);plt.close(fig)

    fig,ax=plt.subplots(figsize=(8,5))
    for fb in [0.,0.9]:
        for amp in [0.15,0.45,0.9]:
            g=df[(df.split=='amplitude_challenge')&(df.delay_feedback==fb)&(df.drive==amp)]
            ax.scatter([amp]*len(g),100*g.full_relative_error,marker='o' if fb==0 else 'x',label=f'Feedback={fb}, drive={amp}')
    ax.set_yscale('log');ax.set_xlabel('Actuator driving amplitude');ax.set_ylabel('Error of weak-response prediction (%)')
    ax.set_title('When nonlinear forcing invalidates linear response')
    ax.grid(alpha=.25)
    # compact legend, no duplicate axes labels
    ax.legend(fontsize=7,ncol=2)
    fig.tight_layout();fig.savefig(OUT/'circumpunct_experiment_12_nonlinear_limit.png',dpi=170);plt.close(fig)

    plt.figure(figsize=(7.8,5.6))
    for fb in [0.,0.9]:
        g=ddf[ddf.feedback==fb]
        plt.plot(g.omega,g.measured_real,'o-',label=f'Measured Re[dT/dC], fb={fb}')
        plt.plot(g.omega,g.predicted_real,'--',label=f'Predicted Re[dT/dC], fb={fb}')
    plt.axhline(0,color='gray',lw=.7)
    plt.xlabel('Drive angular frequency');plt.ylabel('Real part of bias-dependent A–B transfer derivative')
    plt.title('A frequency-dependent three-part interaction')
    plt.grid(alpha=.24);plt.legend(fontsize=8);plt.tight_layout()
    plt.savefig(OUT/'circumpunct_experiment_12_threeway.png',dpi=170);plt.close()

    return df,ddf,conv,abs(independent-ordinary)

if __name__=='__main__':
    report()
