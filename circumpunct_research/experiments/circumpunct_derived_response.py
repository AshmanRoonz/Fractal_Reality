import numpy as np,json
from scipy.linalg import eigvals,solve as lin
from pathlib import Path
from circumpunct_mediated_partitions import solve

def test(n,L,Q,odd):
 r,(x,a,k2,ker)=solve(n,L,1.,1.,4.,Q,odd);h=L/n;I=np.eye(n);K=np.fft.ifft(k2[:,None]*np.fft.fft(I,axis=0),axis=0).real;C=np.fft.ifft(ker[:,None]*np.fft.fft(I,axis=0),axis=0).real
 A=np.diag(a);Lm=K-np.diag(a*a+C@(a*a)+r['mu']);Lp=Lm-2*A@A;D=I+16*K;Z=np.zeros_like(I)
 fs=np.stack([np.exp(-(x/2)**2),np.exp(-(x/6)**2)*np.cos(x)],axis=1);fs/=np.sqrt(h*np.sum(fs**2,axis=0));F=A@fs
 zs=np.array([.005,.02,.05,.1,.2,.4,.8,1.6,3.2,6.4]);out=[]
 for tau in [0.,1.,4.]:
  vals=[];err=[]
  B=np.block([[Z,Lm],[-Lp+2*A@lin(D,A,assume_a='pos'),Z]]) if tau==0 else np.block([[Z,Lm,Z,Z],[-Lp,Z,A,Z],[Z,Z,Z,I],[2*A/tau**2,Z,-D/tau**2,Z]])
  for z in zs:
   D_z=D+tau*tau*z*z*I;Le=Lp-2*A@lin(D_z,A,assume_a='pos');u=lin(z*z*I+Lm@Le,Lm@F);chi=2*h*F.T@u;vals.append(chi.tolist())
   if n==192 and z in [.1,.8,3.2]:
    rhs=np.vstack([np.zeros_like(F),F]+([np.zeros_like(F)]*2 if tau else []));uf=lin(z*np.eye(len(B))-B,rhs)[:n];err.append(float(np.linalg.norm(uf-u)/np.linalg.norm(uf)))
  vals=np.array(vals);fits=[]
  for j in range(2):
   y=vals[:,j,j];slope=(1/y[1]-1/y[0])/(zs[1]**2-zs[0]**2);inter=1/y[0]-slope*zs[0]**2;pred=1/(inter+slope*zs**2);fits.append(dict(chi0=1/inter,tau_squared=slope/inter,relative_error=float(np.linalg.norm(pred-y)/np.linalg.norm(y)),pred=pred.tolist()))
  eig=eigvals(B); unstable=eig[eig.real>1e-5];out.append(dict(tau=tau,chi=vals.tolist(),fit=fits,full_error=max(err,default=None),max_growth=float(np.max(eig.real)),unstable_count=len(unstable),unstable=[[float(z.real),float(z.imag)] for z in sorted(unstable,key=lambda z:-z.real)[:8]]))
  print(n,Q,tau,'growth',out[-1]['max_growth'],'fit',[(f['tau_squared'],f['relative_error']) for f in fits],flush=True)
 return dict(n=n,L=L,Q=Q,odd=odd,stationary=r,z=zs.tolist(),response=out)

if __name__=='__main__':
 rows=[test(n,L,Q,odd) for n,L in [(192,48),(256,64),(384,48)] for Q,odd in [(4.,False),(8.,True)]]
 Path(__file__).with_name('circumpunct_derived_response_results.json').write_text(json.dumps(rows,indent=2))
