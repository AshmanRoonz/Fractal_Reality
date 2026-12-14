import numpy as np,json
from scipy.linalg import eigvals
from scipy.optimize import root
from pathlib import Path

def solve(n,L,g,A,ell,Q,odd):
 h=L/n;x=(np.arange(n)-n//2)*h;k2=(2*np.pi*np.fft.fftfreq(n,h))**2;ker=1/(1+ell**2*k2)
 def op(v,k):return np.fft.ifft(k*np.fft.fft(v)).real
 def norm(v):return np.sqrt(h*np.sum(abs(v)**2))
 a=np.exp(-(x-2)**2/2)-np.exp(-(x+2)**2/2) if odd else np.exp(-x*x/2);a*=np.sqrt(Q)/norm(a);dt=.025
 for t in range(12000):
  b=a*np.exp(dt/2*(g*a*a+A*op(a*a,ker)));b=op(b,np.exp(-dt*k2));b*=np.exp(dt/2*(g*b*b+A*op(b*b,ker)));b=(b+(-1 if odd else 1)*b[(-np.arange(n))%n])/2;b*=np.sqrt(Q)/norm(b)
  if norm(b-a)<1e-9:break
  a=b
 mu=h*np.dot(a,op(a,k2)-g*a**3-A*op(a*a,ker)*a)/Q
 inds=np.arange(1,n//2) if odd else np.arange(n//2+1)
 def unpack(v):
  b=np.zeros(n);b[inds]=v[:-1];b[(-inds)%n]=(-1 if odd else 1)*v[:-1];return b,v[-1]
 def fun(v):
  b,m=unpack(v);return np.r_[(op(b,k2)-g*b**3-A*op(b*b,ker)*b-m*b)[inds],norm(b)**2-Q]
 K=np.fft.ifft(k2[:,None]*np.fft.fft(np.eye(n),axis=0),axis=0).real;C=np.fft.ifft(ker[:,None]*np.fft.fft(np.eye(n),axis=0),axis=0).real
 B=np.zeros((n,len(inds)));B[inds,np.arange(len(inds))]=1;B[(-inds)%n,np.arange(len(inds))]=-1 if odd else 1
 def jac(v):
  b,m=unpack(v);rho=b*b;H=K-np.diag(3*g*rho+A*op(rho,ker)+m)-2*A*(b[:,None]*C*b[None,:]);return np.block([[(H@B)[inds],-b[inds,None]],[(2*h*b@B)[None,:],np.zeros((1,1))]])
 sol=root(fun,np.r_[a[inds],mu],jac=jac,tol=1e-10);a,mu=unpack(sol.x);rho=a*a
 E=h*(np.dot(a,op(a,k2))-.5*g*np.dot(rho,rho)-.5*A*np.dot(rho,op(rho,ker)))
 res=norm(op(a,k2)-g*a**3-A*op(rho,ker)*a-mu*a)
 growth=0.
 if odd:
  K=np.fft.ifft(k2[:,None]*np.fft.fft(np.eye(n),axis=0),axis=0).real;C=np.fft.ifft(ker[:,None]*np.fft.fft(np.eye(n),axis=0),axis=0).real
  Lm=K-np.diag(g*rho+A*op(rho,ker)+mu);Lp=Lm-2*g*np.diag(rho)-2*A*(a[:,None]*C*a[None,:]);growth=float(max(eigvals(np.block([[np.zeros_like(K),Lm],[-Lp,np.zeros_like(K)]] )).real))
 pos=x>=0;sep=2*np.dot(x[pos],rho[pos])/rho[pos].sum()
 return dict(n=n,L=L,g=g,alpha=A,ell=ell,Q=Q,odd=odd,mu=mu,E=E,residual=res,sep=sep,max_growth=growth,peak=float(max(rho)),iterations=t,success=bool(sol.success)),(x,a,k2,ker)

def main():
 rows=[]
 for g in [1.,0.]:
  for A in [1.,4.,8.]:
   r,_=solve(256,48,g,A,4.,8.,True);s,_=solve(256,48,g,A,4.,4.,False);r['binding']=r['E']-2*s['E'];rows.append(r);print(r,flush=True)
 sel=min([r for r in rows if r['g']==1 and r['residual']<1e-6 and r['sep']<15],key=lambda r:r['max_growth']);checks=[]
 for n,L in [(384,48),(512,64)]:
  r,arr=solve(n,L,sel['g'],sel['alpha'],sel['ell'],8.,True);s,_=solve(n,L,sel['g'],sel['alpha'],sel['ell'],4.,False);r['binding']=r['E']-2*s['E'];checks.append(r);print('refine',r,flush=True)
 x,a,k2,ker=arr;h=x[1]-x[0];g=sel['g'];A=sel['alpha'];rng=np.random.default_rng(527);p=rng.normal(size=len(a))+1j*rng.normal(size=len(a));p=np.fft.ifft(np.fft.fft(p)*np.exp(-.3*k2));p*=.01*np.linalg.norm(a)/np.linalg.norm(p)
 def conv(v):return np.fft.ifft(ker*np.fft.fft(v)).real
 def obs(u):
  rho=abs(u)**2;E=h*(np.sum(abs(np.fft.fft(u))**2*k2)/len(u)-.5*g*np.dot(rho,rho)-.5*A*np.dot(rho,conv(rho)));fid=max(abs(np.fft.ifft(np.fft.fft(u)*np.conj(np.fft.fft(a)))))**2/(rho.sum()*np.sum(a*a));return [float(h*rho.sum()),float(E),float(fid)]
 dyn=[]
 for dt in [.005,.0025]:
  u=a.astype(complex)+p;u*=np.linalg.norm(a)/np.linalg.norm(u);samples=[];lin=np.exp(-1j*dt*k2)
  for i in range(round(40/dt)+1):
   if i%round(2/dt)==0:samples.append([i*dt,*obs(u)])
   if i==round(40/dt):break
   rho=abs(u)**2;u*=np.exp(.5j*dt*(g*rho+A*conv(rho)));u=np.fft.ifft(lin*np.fft.fft(u));rho=abs(u)**2;u*=np.exp(.5j*dt*(g*rho+A*conv(rho)))
  dyn.append(dict(dt=dt,samples=samples));print('dyn',dt,samples[-1],flush=True)
 full=[]
 for tau in [.25,1.]:
  for dt in [.005,.0025]:
   u=a.astype(complex)+p;u*=np.linalg.norm(a)/np.linalg.norm(u);m=A*conv(a*a);v=np.zeros_like(m);w=np.sqrt(1/ker)/tau;co=np.cos(w*dt);si=np.sin(w*dt);lin=np.exp(-1j*dt*k2);samples=[]
   for i in range(round(40/dt)+1):
    if i%round(2/dt)==0:
     rho=abs(u)**2;energy=h*(np.sum(abs(np.fft.fft(u))**2*k2)/len(u)-.5*g*np.dot(rho,rho)-np.dot(m,rho)+(np.dot(m,m)+sel['ell']**2*np.sum(abs(np.fft.fft(m))**2*k2)/len(u)+tau*tau*np.dot(v,v))/(2*A));o=obs(u);samples.append([i*dt,o[0],float(energy),o[2]])
    if i==round(40/dt):break
    rho=abs(u)**2;u*=np.exp(.5j*dt*(g*rho+m));v+=.5*dt*A*rho/tau**2
    u=np.fft.ifft(lin*np.fft.fft(u));mk=np.fft.fft(m);vk=np.fft.fft(v);m=np.fft.ifft(co*mk+si/w*vk).real;v=np.fft.ifft(co*vk-w*si*mk).real
    rho=abs(u)**2;u*=np.exp(.5j*dt*(g*rho+m));v+=.5*dt*A*rho/tau**2
   full.append(dict(tau=tau,dt=dt,samples=samples));print('full',tau,dt,samples[-1],flush=True)
 Path(__file__).with_name('circumpunct_mediated_partitions_results.json').write_text(json.dumps(dict(sweep=rows,selected=sel,refinement=checks,dynamics=dyn,full_dynamics=full,profile={'x':x.tolist(),'a':a.tolist(),'mediator':(A*conv(a*a)).tolist()}),indent=2))
if __name__=='__main__':main()
