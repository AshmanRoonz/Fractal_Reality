"""Experiment 17: exact finite-horizon costs and Monte Carlo cross-check.
Python 3 + NumPy. All costs are arbitrary model units, not empirical estimates.
Known repairable error at t=0. Admit repairs immediately. Conceal incurs harm
for each period until detected (audit at end of period), or until horizon T.
No terminal repair obligation for undetected errors in base model.
"""
import numpy as np

N = 200_000
T = 6
C = 2.0
H = 1.5
SEED = 17017
# name, disclosure cost, detection cost beyond repair, per-step detection, private harm share
REGIMES = [
    ('Punitive admission', 3., 1., .15, .1),
    ('Protected admission', 0., 1., .15, .1),
    ('Protection alone', 0., 0., .15, .1),
    ('Shared consequences', 0., 0., .15, .4),
    ('Weak oversight', 0., 1., .03, .1),
]

def exact(s, f, d, share, terminal=False):
    P = 1 - (1-d)**T
    delay = P/d if d else T
    hide = (C+f)*P + share*H*delay + (C*(1-P) if terminal else 0)
    return C+s, hide, H*delay, P


def simulate(u, s, f, d, share, terminal=False):
    hits = u < d
    caught = hits.any(axis=1)
    delay = np.where(caught, hits.argmax(axis=1)+1, T)
    hide = (C+f)*caught + share*H*delay + (C*(~caught) if terminal else 0)
    return C+s, hide.mean(), H*delay.mean(), caught.mean()


def main():
    rng = np.random.default_rng(SEED)
    u = rng.random((N,T))
    print('regime | admit | conceal exact | conceal MC | harm exact | harm MC | detection exact | detection MC')
    for name,s,f,d,share in REGIMES:
        a,b,h,p = exact(s,f,d,share)
        _,bm,hm,pm = simulate(u,s,f,d,share)
        print(f'{name:20s} | {a:.4f} | {b:.4f} | {bm:.4f} | {h:.4f} | {hm:.4f} | {p:.5f} | {pm:.5f}')
    print('\nTerminal repair required:')
    for name,s,f,d,share in REGIMES:
        print(name, exact(s,f,d,share,True)[:2])
    print('\nDetection sensitivity: protected reporting, f=1, share=.1')
    for d in [0,.03,.05,.075,.1,.15,.25,.5,1]:
        print(d, exact(0,1,d,.1)[:2])
    lo,hi=0.,1.
    for _ in range(60):
        mid=(lo+hi)/2
        if exact(0,1,mid,.1)[1]>C: hi=mid
        else: lo=mid
    print('critical detection probability', (lo+hi)/2)
    # Illustrative selection, not a model of spontaneous learning or human behaviour.
    # Each strategy's reproductive weight is exp(-eta * expected private cost).
    eta=.3
    print('\nReplicator demonstration: initial honest share .5; eta=.3; no mutation')
    for name,s,f,d,share in REGIMES:
        a,b,_,_=exact(s,f,d,share)
        vals=[1/(1+np.exp(-eta*(b-a)*g)) for g in [0,5,10,20]]
        print(name, [round(float(v),6) for v in vals])

if __name__ == '__main__': main()
