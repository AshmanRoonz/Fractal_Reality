import json
from pathlib import Path
import numpy as np
from scipy.linalg import expm, solve
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import expm_multiply

# Each node is one whole; edges only between a whole and its parent.
# x is its field potential, m its internal recirculating storage.
# Unit capacities, conductance J=1, feedback conductance g=0.4.
J=1.; g=.4
rng=np.random.default_rng(49)
def tree(b,d):
    N=sum(b**k for k in range(d+1)); p=(np.arange(1,N)-1)//b
    B=np.zeros((N,N-1)); B[p,np.arange(N-1)]=-1; B[np.arange(1,N),np.arange(N-1)]=1
    L=J*B@B.T; I=np.eye(N)
    A=np.block([[L+g*I,-g*I],[-g*I,g*I]])
    return N,p,B,L,A
rows=[]
for b,d in [(2,2),(2,4),(2,6),(3,4)]:
    N,p,B,L,A=tree(b,d); x0=rng.normal(size=2*N)
    xs=expm_multiply(csr_matrix(-A),x0,start=0,stop=10,num=101)
    Q=xs.sum(axis=1); E=.5*np.sum(xs**2,axis=1)
    diss=np.einsum('ij,ij->i',xs,xs@A)
    # operator implementation using only parent/child flows and local storage
    errors=[]
    for y in xs[::10]:
        x,m=y[:N],y[N:]; j=J*(x[p]-x[1:]); net=np.zeros(N); np.add.at(net,p,-j); net[1:]+=j
        r=g*(m-x); dx=np.r_[net+r,-r]; errors.append(np.max(np.abs(dx+A@y)))
    rows.append(dict(branches=b,depth=d,wholes=N,conservation_error=float(np.max(abs(Q-Q[0]))),max_energy_increase=float(max(0,np.max(np.diff(E)))),energy_balance_identity_error=float(np.max(abs(diss-(np.sum((xs[:,:N]@B)**2,axis=1)*J+g*np.sum((xs[:,:N]-xs[:,N:])**2,axis=1))))),operator_error=float(max(errors)),initial_energy=float(E[0]),final_energy=float(E[-1])))
# external vs self feedback: pulse m of left child, or parent field.
N,p,B,L,A=tree(2,2); samples={}
for src,idx in [('parent_field',0),('self_storage',N+1),('sibling_field',2),('own_child_field',3)]:
    y=np.zeros(2*N); y[idx]=1.; deriv=-A@y
    samples[src]={'initial_target_rate':float(deriv[1]),'initial_target_external_flux':float(y[0]-y[1]),'initial_target_self_flux':float(g*(y[N+1]-y[1])),'target_values':{str(t):float((expm(-t*A)@y)[1]) for t in [.01,.1,1.,5.]}}
# exact elimination of recirculation variables in Laplace domain, arbitrary initial memory
N,p,B,L,A=tree(2,4); f=rng.normal(size=N); m0=rng.normal(size=N); freq=[]
for z in [.001,.01,.1,1.,10.]:
    exact=solve(z*np.eye(2*N)+A,np.r_[f,m0],assume_a='pos')[:N]
    C=1+g/(z+g); reduced=solve(L+z*C*np.eye(N),f+g/(z+g)*m0,assume_a='pos')
    naive=solve(L+z*np.eye(N),f,assume_a='pos')
    freq.append(dict(z=z,effective_capacity=C,relative_error=float(np.linalg.norm(reduced-exact)/np.linalg.norm(exact)),naive_relative_error=float(np.linalg.norm(naive-exact)/np.linalg.norm(exact))))
# sibling locality: graph distance sets first nonzero Taylor derivative, no strict finite speed.
y=np.zeros(2*N);y[1]=1; v=y.copy(); derivatives=[]
for k in range(5):
    derivatives.append(dict(order=k,sibling=float(v[2]),sibling_child=float(v[5]),own_child=float(v[3])));v=-A@v
res=dict(J=J,g=g,seed=49,networks=rows,input_tests=samples,frequency_reduction=freq,locality_taylor=derivatives)
Path(__file__).with_name('circumpunct_three_scale_results.json').write_text(json.dumps(res,indent=2));print(json.dumps(res,indent=2))
