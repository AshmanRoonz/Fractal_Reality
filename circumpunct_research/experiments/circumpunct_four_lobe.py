import numpy as np,json
from scipy.linalg import eigvals
from scipy.optimize import root
from scipy.signal import find_peaks
from pathlib import Path
from circumpunct_mediated_partitions import solve

def run(n,L):
 h=L/n;x=(np.arange(n)-n//2)*h;k2=(2*np.pi*np.fft.fftfreq(n,h))**2;I=np.eye(n);K=np.fft.ifft(k2[:,None]*np.fft.fft(I,axis=0),axis=0).real;D=I+16*K;C=np.linalg.inv(D);Z=np.zeros_like(I)
 base,(xb,a0,*_)=solve(n,L,1.,1.,4.,8.,True);rows=[]
 for R in [10.,14.,18.]:
  for sign in [1,-1]:
   # two copies of odd pair, with symmetric/antisymmetric total parity
   a=np.interp(x-R/2,xb,a0,left=0,right=0)+sign*np.interp(x+R/2,xb,a0,left=0,right=0);par=-sign;a=(a+par*a[(-np.arange(n))%n])/2;a*=np.sqrt(16/(h*np.dot(a,a)));inds=np.arange(1,n//2) if par==-1 else np.arange(n//2+1);B=np.zeros((n,len(inds)));B[inds,np.arange(len(inds))]=1;B[(-inds)%n,np.arange(len(inds))]=par
   def fun(y):
    a=B@y[:-1];rho=a*a;return np.r_[(K@a-(rho+C@rho+y[-1])*a)[inds],h*np.dot(a,a)-16]
   def jac(y):
    a=B@y[:-1];rho=a*a;H=K-np.diag(3*rho+C@rho+y[-1])-2*(a[:,None]*C*a[None,:]);return np.block([[(H@B)[inds],-a[inds,None]],[(2*h*a@B)[None,:],np.zeros((1,1))]])
   sol=root(fun,np.r_[a[inds],base['mu']],jac=jac,tol=1e-10);a=B@sol.x[:-1];mu=sol.x[-1];rho=a*a;res=np.sqrt(h)*np.linalg.norm(K@a-(rho+C@rho+mu)*a);ix=find_peaks(rho,height=.1*rho.max())[0];peaks=x[ix];gaps=np.diff(peaks);row=dict(n=n,L=L,initial_separation=R,relative_sign=sign,residual=float(res),norm=float(h*np.dot(a,a)),peaks=peaks.tolist(),gaps=gaps.tolist(),energy=float(h*(a@K@a-.5*rho@rho-.5*rho@C@rho)),binding_vs_pairs=None,growth=[])
   row['binding_vs_pairs']=row['energy']-2*base['E']
   if res<1e-7 and abs(row['norm']-16)<1e-6:
    A=np.diag(a);Lm=K-np.diag(rho+C@rho+mu);Lp=Lm-2*A@A
    for tau in [0.,1.,4.]:
     M=np.block([[Z,Lm],[-Lp+2*A@C@A,Z]]) if tau==0 else np.block([[Z,Lm,Z,Z],[-Lp,Z,A,Z],[Z,Z,Z,I],[2*A/tau**2,Z,-D/tau**2,Z]])
     ev=eigvals(M);row['growth'].append([tau,float(max(ev.real))])
   print(row,flush=True);rows.append(row)
 return rows
if __name__=='__main__':
 rows=run(256,64)
 Path(__file__).with_name('circumpunct_four_lobe_results.json').write_text(json.dumps(rows,indent=2))
