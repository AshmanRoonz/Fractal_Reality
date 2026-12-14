"""Experiment 31: classical relational oscillator vs explicitly quantized controls.
Dimensionless units. No quantization or detector rule inferred from the graph.
"""
import itertools,json
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
out=Path(__file__).resolve().parent
rng=np.random.default_rng(3100)
N=24
runs=[]
for seed in range(16):
    r=np.random.default_rng(seed+3100)
    W=np.zeros((N,N))
    for i in range(N):
        for j in [(i+1)%N,(i+3)%N]:
            W[i,j]=W[j,i]=r.uniform(.3,1.7)
    L=np.diag(W.sum(1))-W
    D=L+.7**2*np.eye(N)
    eig,U=np.linalg.eigh(D); omega=np.sqrt(eig)
    q,p=r.normal(size=(2,N)); Q=U.T@q; P=U.T@p
    z=(np.sqrt(omega)*Q+1j*P/np.sqrt(omega))/np.sqrt(2)
    times=np.linspace(0,100,401)
    zt=z[None,:]*np.exp(-1j*times[:,None]*omega)
    qt=(np.sqrt(2)*zt.real/np.sqrt(omega))@U.T
    pt=(np.sqrt(2)*zt.imag*np.sqrt(omega))@U.T
    H=.5*(np.sum(pt*pt,axis=1)+np.einsum('ti,ij,tj->t',qt,D,qt))
    I=np.sum(abs(zt)**2,axis=1)
    # compare to real phase-space exact solution, independently expressed
    qt_ref=(np.cos(times[:,None]*omega)*Q+np.sin(times[:,None]*omega)*P/omega)@U.T
    runs.append(dict(seed=seed+3100,relative_energy_drift=float(np.max(abs(H/H[0]-1))),relative_norm_drift=float(np.max(abs(I/I[0]-1))),coordinate_error=float(np.max(abs(qt-qt_ref)))))
# Continuous classical oscillator energies and independent Fock control.
# omega=hbar=1 for comparison only; no physical hbar derived.
E=np.linspace(0,8,1001); q=np.sqrt(2*E); p=np.zeros_like(q)
classical_E=(q*q+p*p)/2
n=12
ann=np.diag(np.sqrt(np.arange(1,n,dtype=float)),1)
Qop=(ann+ann.T)/np.sqrt(2); Pop=(ann-ann.T)/(1j*np.sqrt(2))
comm=Qop@Pop-Pop@Qop
Hq=(Qop@Qop+Pop@Pop)/2
# Truncated oscillator has a spurious last level: report low-lying subspace only.
q_levels=np.diag(Hq).real[:-1]
comm_low=float(np.max(abs(comm[:-1,:-1]-1j*np.eye(n-1))))
# Classical multiplication operators commute, even on the same phase samples.
qc=rng.normal(size=64); pc=rng.normal(size=64)
Mq=np.diag(qc); Mp=np.diag(pc)
classical_comm=float(np.max(abs(Mq@Mp-Mp@Mq)))
# Orthogonal split: probability assignment proportional to |z|^p.
# Keep competitor amplitude 1. Split amplitude 1 into 2 equal orthogonal components.
exponents=np.array([.5,1,1.5,2,2.5,3,4]); after=2**(1-exponents/2)/(1+2**(1-exponents/2))
refinement=[dict(exponent=float(p),before=.5,after=float(a),difference=float(a-.5)) for p,a in zip(exponents,after)]
# Bell: enumerate all deterministic local response tables, no sampling/postselection.
strategies=np.array(list(itertools.product([-1,1],repeat=4)))
C=np.array([[a0*b0,a0*b1,a1*b0,a1*b1] for a0,a1,b0,b1 in strategies]).T
sign=np.array([1,1,1,-1]); local=sign@C
Z=np.diag([1,-1]); X=np.array([[0,1],[1,0]])
psi=np.array([0,1,-1,0])/np.sqrt(2)
A=[Z,X]; B=[(Z+X)/np.sqrt(2),(Z-X)/np.sqrt(2)]
quant=np.array([psi@np.kron(a,b)@psi for a in A for b in B]); S=float(sign@quant)
# nearest local correlators to quantum target in maximum absolute error
res=linprog(np.r_[np.zeros(16),1.], A_ub=np.vstack([np.c_[C,-np.ones(4)],np.c_[-C,-np.ones(4)]]),b_ub=np.r_[quant,-quant],A_eq=[np.r_[np.ones(16),0]],b_eq=[1],bounds=[(0,None)]*17,method='highs')
assert res.success
closest=C@res.x[:16]
results=dict(graph_trials=runs,max_energy_drift=max(r['relative_energy_drift'] for r in runs),max_complex_norm_drift=max(r['relative_norm_drift'] for r in runs),max_coordinate_error=max(r['coordinate_error'] for r in runs),classical_energy_count=len(np.unique(np.round(classical_E,12))),classical_energy_range=[float(classical_E.min()),float(classical_E.max())],quantum_levels=q_levels.tolist(),classical_multiplication_commutator=classical_comm,quantum_commutator_error_low_subspace=comm_low,quantum_truncation_top_commutator_imag=float(comm[-1,-1].imag),refinement=refinement,bell=dict(deterministic_strategies=len(local),classical_CHSH_values=local.tolist(),max_local=float(max(abs(local))),quantum_correlations=quant.tolist(),quantum_CHSH=S,closest_local_correlations=closest.tolist(),closest_local_CHSH=float(sign@closest),minimum_max_error=float(res.fun)))
(out/'circumpunct_quantum_results.json').write_text(json.dumps(results,indent=2))
fig,axs=plt.subplots(1,3,figsize=(13,4),layout='constrained')
axs[0].plot(classical_E,np.zeros_like(E),'b.',ms=2,label='Classical continuous')
levels=q_levels[q_levels<=8]
axs[0].scatter(levels,np.ones(len(levels)),color='darkorange',label='Quantum control')
axs[0].set(yticks=[0,1],yticklabels=['Classical','Quantum'],xlabel='Energy (dimensionless)',title='Energy spectrum',ylim=(-.5,1.5));axs[0].grid(alpha=.2)
axs[1].plot(exponents,after,'o-');axs[1].axhline(.5,ls='--',color='gray');axs[1].set(xlabel='Amplitude exponent p',ylabel='Probability after split',title='Orthogonal refinement test');axs[1].grid(alpha=.2)
axs[2].bar(['Local bound','Quantum control'],[max(abs(local)),abs(S)]);axs[2].axhline(2,ls='--',color='gray');axs[2].set(ylabel='|CHSH|',ylim=(0,3.1),title='Bell correlation test');axs[2].grid(axis='y',alpha=.2)
fig.suptitle('Experiment 31 • Classical relational dynamics vs quantum assumptions')
fig.savefig(out/'circumpunct_quantum_test.png',dpi=180)
print(json.dumps({k:v for k,v in results.items() if k!='graph_trials'},indent=2))
