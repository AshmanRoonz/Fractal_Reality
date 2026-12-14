import numpy as np, json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
OUT=Path(__file__).parent
# Each port launches a source wave plus reflection of the arriving wave.
# Ideal directional receiver reads the arriving wave; no direct local transmitter leakage.
def digital(seed, gamma, delay=4, n=4096, trials=32, att=.96, sigma=.22):
    rng=np.random.default_rng(seed)
    a,b=rng.choice([-1.,1.],(2,n,trials)); noise=rng.normal(0,sigma,(2,n,trials))
    p=np.zeros_like(a); m=np.zeros_like(b); ra=np.zeros_like(a); rb=np.zeros_like(b)
    for t in range(n):
        if t>=delay: ra[t]=att*m[t-delay]; rb[t]=att*p[t-delay]
        p[t]=a[t]+gamma*ra[t]; m[t]=b[t]+gamma*rb[t]
    sl=slice(100,None); target_a=b[100-delay:n-delay]; target_b=a[100-delay:n-delay]
    errors=np.concatenate([(np.sign(ra[sl]+noise[0,sl])!=target_a).ravel(),(np.sign(rb[sl]+noise[1,sl])!=target_b).ravel()])
    return dict(ber=float(errors.mean()),bits=int(errors.size),errors=int(errors.sum()),echo_rms=float(np.sqrt(np.mean((ra[sl]-att*target_a)**2))))
# Bidirectional analog sensing and control over same wave channel.
# Body b -> sensor source at right; controller reads arriving left wave -> launches command.
# Body actuator receives arriving right wave. Source reflections occur at both ends.
def feedback(seed, gamma, delay, gain, n=1800,trials=64,att=.96):
    rng=np.random.default_rng(seed)
    d=rng.normal(0,.12,(n,trials)); d[300:325]+=.15; d[850:875]-=.15
    p=np.zeros((n,trials)); m=p.copy(); body=p.copy(); a=p.copy()
    for t in range(n-1):
        incoming_left=att*m[t-delay] if t>=delay else 0.
        incoming_right=att*p[t-delay] if t>=delay else 0.
        p[t]=np.clip(-gain*incoming_left,-1,1)+gamma*incoming_left
        m[t]=body[t]+gamma*incoming_right
        a[t]=np.clip(incoming_right,-1,1) if gain else 0.
        body[t+1]=.94*body[t]+a[t]+d[t]
    q=body[100:]; return dict(rms=float(np.sqrt(np.mean(q*q))),outside=float(np.mean(np.abs(q)>.75)),trace=body[:,0].tolist())

def main():
    # Matched impedance=50 ohms, symmetric terminations with positive reflection coefficient.
    gammas=[0,.2,.5,.8]; ds={str(g):digital(73,g) for g in gammas}; rep={str(g):digital(173,g) for g in gammas}
    cases=[('No control',0,1,0),('Matched, 1 step',0,1,.18),('Matched, 4 steps',0,4,.18),('Matched, 8 steps',0,8,.18),('Mismatch 0.5, 1 step',.5,1,.18),('Mismatch 0.8, 1 step',.8,1,.18)]
    fs={name:feedback(74,g,d,k) for name,g,d,k in cases}; fr={name:feedback(174,g,d,k) for name,g,d,k in cases}
    # Analytic impulse echo ratio and arrival timing for symmetric matched/reflecting ports.
    delay=4; gamma=.5; att=.96; p=np.zeros(40); m=p.copy(); rb=p.copy(); ra=p.copy()
    for t in range(40):
        if t>=delay: ra[t]=att*m[t-delay];rb[t]=att*p[t-delay]
        p[t]=(1. if t==0 else 0.)+gamma*ra[t];m[t]=gamma*rb[t]
    assert np.allclose(rb[[4,12,20]], [att,att*(att*gamma)**2,att*(att*gamma)**4])
    data={'digital':ds,'digital_replication':rep,'feedback':{k:{i:v for i,v in z.items() if i!='trace'} for k,z in fs.items()},'feedback_replication':{k:{i:v for i,v in z.items() if i!='trace'} for k,z in fr.items()},'impulse_arrival_steps':[4,12,20],'impulse_amplitudes':rb[[4,12,20]].tolist(),'settings':{'digital_trials_per_case':32,'digital_symbols':4096,'feedback_trials_per_case':64,'feedback_steps':1800,'attenuation_one_way':.96,'receiver_noise_sd':.22,'gain':.18,'body_disturbance_sd':.12}}
    (OUT/'circumpunct_coax_73_results.json').write_text(json.dumps(data,indent=2)); print(json.dumps(data,indent=2))
    fig,ax=plt.subplots(1,2,figsize=(11,4.4)); ax[0].plot(gammas,[100*ds[str(g)]['ber'] for g in gammas],marker='o',label='Primary');ax[0].plot(gammas,[100*rep[str(g)]['ber'] for g in gammas],marker='s',label='Replication');ax[0].set(xlabel='Reflection coefficient (both ports)',ylabel='Bit error rate (%)',title='Bidirectional digital transmission');ax[0].legend(); labels=list(fs); ax[1].barh(labels,[fs[k]['rms'] for k in labels]);ax[1].invert_yaxis();ax[1].set(xlabel='RMS deviation',title='Feedback regulation (lower is better)');fig.tight_layout();fig.savefig(OUT/'circumpunct_coax_73.png',dpi=170)
if __name__=='__main__':main()
