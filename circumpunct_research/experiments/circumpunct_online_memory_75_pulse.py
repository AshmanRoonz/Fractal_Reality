import numpy as np,json
from circumpunct_online_memory_75 import patterns,learn,cues,N,GAMMA,OUT

def run(seed):
    rng=np.random.default_rng(seed);P=patterns(rng,False)[:4];J,a,_=learn(P,rng);omega=-np.linalg.eigvalsh(J)[-4:].mean();C,ids,masks=cues(P,rng);target=P[ids];hidden=~masks
    out={}
    for name,M in [('untrained',np.zeros_like(J)),('learned',J)]:
        eig,V=np.linalg.eigh(M);z=-GAMMA+1j*(eig+omega);# exact driven pulse for 12 time units in the drive rotating frame
        modal=(C@V)*np.expm1(z*12)/z
        vals=[]
        for t in [0,1,3,6,10,20]:
            A=(modal*np.exp(z*t))@V.T
            # same cue reference phase as in primary experiment
            A*=np.exp(-1j*np.angle(np.sum(A*C,axis=1)))[:,None]
            pred=np.where(A.real>=0,1,-1)
            vals.append([float(np.mean(pred[hidden]==target[hidden])),float(np.mean(np.sum(abs(A)**2,axis=1))),float(np.sqrt(np.mean(abs(A[hidden])**2)))])
        vals=np.array(vals);vals[:,1]/=vals[0,1];out[name]=vals.tolist()
    return out
runs=[run(s) for s in range(24)]
R={k:np.mean([r[k] for r in runs],axis=0).tolist() for k in runs[0]}
(OUT/'circumpunct_online_memory_75_pulse_results.json').write_text(json.dumps({'times_after_drive_removed':[0,1,3,6,10,20],'columns':['hidden_accuracy','relative_energy','hidden_rms_amplitude'],'mean':R,'per_seed':runs},indent=2));print(R)
