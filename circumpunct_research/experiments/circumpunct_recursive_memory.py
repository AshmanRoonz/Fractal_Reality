import numpy as np,json
from pathlib import Path
from scipy.linalg import solve as lin, null_space, expm, block_diag
from circumpunct_mediated_partitions import solve
P=Path(__file__).parent
rng=np.random.default_rng(560)
def rel(a,b):return float(np.linalg.norm(a-b)/max(np.linalg.norm(b),1e-30))
def avg(n,k):return np.kron(np.eye(n//k),np.ones((k,1))/np.sqrt(k))
def schur(H,k):return H[:k,:k]-H[:k,k:]@lin(H[k:,k:],H[k:,:k])
n,L=192,48.;h=L/n
r,(x,a,k2,ker)=solve(n,L,1.,1.,4.,8.,True)
assert r['residual']<1e-7
I=np.eye(n);Z=0*I;K=np.fft.ifft(k2[:,None]*np.fft.fft(I,axis=0),axis=0).real
conv=lambda v:np.fft.ifft(ker*np.fft.fft(v)).real
A=np.diag(a);D=I+16*K;Lm=K-np.diag(a*a+conv(a*a)+r['mu']);Lp=Lm-2*A@A
Q0=avg(n,16);Q1=avg(n,4);Qm=Q1@null_space(Q0.T@Q1);Qf=null_space(Q1.T)
T=np.concatenate([block_diag(*([Q]*4)) for Q in [Q0,Qm,Qf]],axis=1)
k=4*Q0.shape[1];mid=4*Q1.shape[1]
rows=[]
for tau in [1.,4.]:
 M=np.block([[Z,Lm,Z,Z],[-Lp,Z,A,Z],[Z,Z,Z,I],[2*A/tau**2,Z,-D/tau**2,Z]])
 W=np.block([[2*Lp,Z,-2*A,Z],[Z,2*Lm,Z,Z],[-2*A,Z,D,Z],[Z,Z,Z,tau*tau*I]])
 G=T.T@M@T; Id=np.eye(4*n);res=[]
 static=schur(.1*Id-G,k)-.1*np.eye(k)
 for z in [.02,.1,.4,1.6,6.4,.15+1j*.4,.15+1j*1.6]:
  H=z*Id-G;E=schur(H,k);two=schur(schur(H,mid),k);truth=T[:,:k].T@lin(z*Id-M,T[:,:k]);exact=lin(E,np.eye(k));naive=lin(H[:k,:k],np.eye(k));approx=lin(z*np.eye(k)+static,np.eye(k));res.append(dict(z=str(z),transfer_error=rel(exact,truth),recursive_error=rel(two,E),no_memory_error=rel(naive,truth),frozen_kernel_error=rel(approx,truth)))
 dt=.05; S=expm(dt*G); aa,bb,cc,dd=S[:k,:k],S[:k,k:],S[k:,:k],S[k:,k:];steps=60
 y=np.r_[rng.normal(size=k),.3*rng.normal(size=4*n-k)];y/=np.linalg.norm(y);y0=y.copy();xx=[y[:k].copy()];truth=[xx[0]];approx=[xx[0]];nohidden=[xx[0]];hist=[];free=[];z0=y[k:].copy();pc=cc.copy()
 for j in range(steps):
  free.append(bb@z0);z0=dd@z0;hist.append(bb@pc);pc=dd@pc
 for j in range(steps):
  nxt=aa@xx[-1]+free[j];nh=aa@nohidden[-1]
  for l in range(j):
   nxt+=hist[j-1-l]@xx[l];nh+=hist[j-1-l]@nohidden[l]
  xx.append(nxt);nohidden.append(nh);approx.append(aa@approx[-1]);y=S@y;truth.append(y[:k].copy())
 y=y0.copy();Wc=T.T@W@T;e0=.5*h*y@Wc@y;ener=[]
 for j in range(steps+1):
  ener.append(float(.5*h*y@Wc@y));y=S@y
 rows.append(dict(tau=tau,response=res,sampled_time=dict(dt=dt,steps=steps,memory_error=rel(np.array(xx),np.array(truth)),omitted_initial_hidden_error=rel(np.array(nohidden),np.array(truth)),omitted_memory_and_hidden_error=rel(np.array(approx),np.array(truth)),energy_relative_drift=float(max(abs(np.array(ener)-e0))/abs(e0)),energy_initial=float(e0)),hamiltonian_identity=rel(M.T@W,-W@M)))
 print(tau,rows[-1],flush=True)
# Nonlinear retarded mediator: direct split integration vs trapezoidal history convolution.
p=a.astype(complex)+.02*np.exp(-(x/3)**2)*(1+.3j);p*=np.linalg.norm(a)/np.linalg.norm(p);m0=conv(a*a);v0=np.zeros(n)
nonlinear=[]
for dt in [.02,.01,.005,.0025]:
 tau=1.;steps=round(2/dt);omega=np.sqrt(1/ker)/tau;linop=np.exp(-1j*dt*k2);t=np.arange(steps+1)*dt
 sn=np.sin(t[:,None]*omega[None,:])/omega[None,:]/tau**2;cs=np.cos(t[:,None]*omega[None,:]);mhat=np.fft.fft(m0);vhat=np.fft.fft(v0)
 u=p.copy();v=p.copy();m=m0.copy();mv=v0.copy();mem=m0.copy();hist=np.zeros((steps+1,n),complex);hist[0]=np.fft.fft(abs(u)**2);co=np.cos(omega*dt);si=np.sin(omega*dt)
 def energy(p,m,mv):
  rho=abs(p)**2;return float(h*(np.sum(abs(np.fft.fft(p))**2*k2)/n-.5*rho@rho-m@rho+.5*(m@m+16*np.sum(abs(np.fft.fft(m))**2*k2)/n+tau*tau*mv@mv)))
 e0=energy(p,m0,v0);ed=0.;em=0.;diff=0.
 for j in range(1,steps+1):
  rho=abs(v)**2;v*=np.exp(.5j*dt*(rho+m));mv+=.5*dt*rho/tau**2;v=np.fft.ifft(linop*np.fft.fft(v));mk=np.fft.fft(m);vk=np.fft.fft(mv);m=np.fft.ifft(co*mk+si/omega*vk).real;mv=np.fft.ifft(co*vk-omega*si*mk).real;rho=abs(v)**2;v*=np.exp(.5j*dt*(rho+m));mv+=.5*dt*rho/tau**2
  u*=np.exp(.5j*dt*(abs(u)**2+mem));u=np.fft.ifft(linop*np.fft.fft(u));hist[j]=np.fft.fft(abs(u)**2)
  weights=hist[:j+1].copy();weights[[0,-1]]*=.5
  mem=np.fft.ifft(cs[j]*mhat+sn[j]*tau**2*vhat+dt*np.sum(sn[j::-1]*weights,axis=0)).real
  memv=np.fft.ifft(-omega*np.sin(t[j]*omega)*mhat+cs[j]*vhat+dt/tau**2*np.sum(cs[j::-1]*weights,axis=0)).real
  u*=np.exp(.5j*dt*(abs(u)**2+mem));ed=max(ed,abs(energy(v,m,mv)-e0)/abs(e0));em=max(em,abs(energy(u,mem,memv)-e0)/abs(e0));diff=max(diff,rel(u,v))
 nonlinear.append(dict(dt=dt,steps=steps,max_wave_difference=diff,final_mediator_difference=rel(mem,m),direct_energy_drift=ed,memory_energy_drift=em,memory_norm_drift=float(abs(h*np.sum(abs(u)**2)-h*np.sum(abs(p)**2)))))
 print('nonlinear',nonlinear[-1],flush=True)
out=dict(stationary=r,dimensions=[4*n,mid,k],orthogonal_error=rel(T.T@T,np.eye(4*n)),linear=rows,nonlinear=nonlinear)
(P/'circumpunct_recursive_memory_results.json').write_text(json.dumps(out,indent=2))
