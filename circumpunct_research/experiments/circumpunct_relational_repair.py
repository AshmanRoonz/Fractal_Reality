"""Norm-preserving phase damage, repeated challenge, mediator replay."""
import numpy as np,json
from pathlib import Path
from circumpunct_causal_individuality import baseline
from circumpunct_emergent_harmonics import ops,dist
from circumpunct_mediated_partitions import solve
P=Path(__file__).parent

def experiment(state,x,dt,ends,amplitudes=(.5,1.5)):
 n=len(x);dx=x[1]-x[0];L=n*dx;k=2*np.pi*np.fft.fftfreq(n,dx);D=1+16*k*k;om=np.sqrt(D)/4;kin=np.exp(-.5j*dt*k*k);c=np.cos(om*dt);s=np.sin(om*dt);so=s/om;co=(1-c)/om**2
 p,m,w=state;Q=dx*np.sum(abs(p)**2);rows=[dict(region=i,amp=amp,repeat=rep,replay=rp) for i in range(len(ends)) for amp in amplitudes for rep in [False,True] for rp in [False,True]];N=len(rows);ps=np.tile(p,(N+1,1));ms=np.tile(m,(N+1,1));ws=np.tile(w,(N+1,1));replay=np.r_[False,[r['replay'] for r in rows]];idx=np.array([r['region'] for r in rows]);amps=np.array([r['amp'] for r in rows]);ids=np.arange(1,N+1)
 def cdf(r):return np.r_[0,np.cumsum(.5*dx*(r+np.roll(r,-1)))]/Q
 labels=np.interp(ends,np.r_[x,L],cdf(abs(p)**2));flux=0.
 def getends():return np.interp((labels+flux/Q)%1,cdf(abs(ps[0])**2),np.r_[x,L])
 def weights(ab):
  width=(ab[:,1]-ab[:,0])%L;u=((x[None,:]-ab[:,0,None])%L)/width[:,None];mask=np.where(u<1,np.sin(np.pi*u)**2,0.);return mask,mask*np.sin(4*np.pi*u)
 def energy():
  r=abs(ps)**2;mm=np.fft.ifft(ms,axis=-1).real;mx=np.fft.ifft(1j*k*ms,axis=-1).real;mt=np.fft.ifft(ws,axis=-1).real;px=np.fft.ifft(1j*k*np.fft.fft(ps,axis=-1),axis=-1);return dx*np.sum(abs(px)**2-.5*r*r+.5*(mm*mm+16*mx*mx+16*mt*mt)-mm*r,axis=1)
 def current():return float(2*np.imag(ps[0,0].conj()*np.fft.ifft(1j*k*np.fft.fft(ps[0]))[0]))
 def kick(ab,sel):
  _,W=weights(ab);old=energy();rho=abs(ps[ids[sel]])**2;ps[ids[sel]]*=np.exp(1j*amps[sel,None]*W[idx[sel]]);return energy()-old,float(np.max(abs(abs(ps[ids[sel]])**2-rho)))
 def observe(ab):
  W,_=weights(ab);W=W[idx];r=abs(ps)**2;r0=r[0];a=ps[1:];b=ps[0];qa=np.sum(W*abs(a)**2,axis=1);qb=np.sum(W*abs(b)**2,axis=1);overlap=abs(np.sum(W*a*b.conj(),axis=1))/np.sqrt(np.maximum(qa*qb,1e-30));phase=np.sqrt(2*np.maximum(0,1-np.minimum(overlap,1)));density=np.sqrt(np.sum(W*(r[1:]-r0)**2,axis=1)/np.maximum(np.sum(W*r0*r0,axis=1),1e-30));mass=abs(qa-qb)/np.maximum(qb,1e-30);j=2*np.imag(ps.conj()*np.fft.ifft(1j*k*np.fft.fft(ps,axis=-1),axis=-1));cur=np.sqrt(np.sum(W*(j[1:]-j[0])**2,axis=1)/np.maximum(np.sum(W*r0*r0,axis=1),1e-30));g=np.exp(-.5*(dist(x[None,None,:],ab[idx,:,None],L)/.4)**2);perm=(np.sum(g*r[1:,None,:]**2,axis=(1,2))/np.sum(g,axis=(1,2)))/(Q/L)**2;pref=(np.sum(g*r0[None,None,:]**2,axis=(1,2))/np.sum(g,axis=(1,2)))/(Q/L)**2;return np.stack([phase,density,mass,cur,perm,pref],axis=1)
 e0=energy();injected,dens0=kick(ends,np.ones(N,bool));ed=0.;nd=0.;tr=[];times=[];prev=current()
 for i in range(round(8/dt)+1):
  t=i*dt;ab=getends()
  if i==round(4/dt):
   sel=np.array([r['repeat'] for r in rows]);de,di=kick(ab,sel);injected+=de;dens0=max(dens0,di)
  if i%round(.1/dt)==0:
   tr.append(observe(ab));times.append(t);ed=max(ed,float(np.max(abs((energy()-e0-injected)[~replay])/np.maximum(abs((e0+injected)[~replay]),1e-12))));nd=max(nd,float(np.max(abs(dx*np.sum(abs(ps)**2,axis=1)-Q))))
  if i==round(8/dt):break
  ps=np.fft.ifft(np.fft.fft(ps,axis=-1)*kin,axis=-1);r=abs(ps)**2;eq=np.fft.fft(r,axis=-1)/D;eq[replay]=eq[0];old=ms-eq;integ=eq*dt+old*so+ws*co;ms=eq+old*c+ws*so;ws=-old*om*s+ws*c;ps*=np.exp(1j*(r*dt+np.fft.ifft(integ,axis=-1).real));ps=np.fft.ifft(np.fft.fft(ps,axis=-1)*kin,axis=-1);j=current();flux+=dt*.5*(j+prev);prev=j
 # terminal response probe under full feedback, same mask for each paired comparison
 ab=getends();mask,W=weights(ab);allp=np.concatenate([ps[1:],np.repeat(ps[:1],len(ends),axis=0)]);allm=np.concatenate([ms[1:],np.repeat(ms[:1],len(ends),axis=0)]);allw=np.concatenate([ws[1:],np.repeat(ws[:1],len(ends),axis=0)]);rr=np.r_[idx,np.arange(len(ends))];mask=mask[rr];W=mask.copy();eps=1e-4;z=np.concatenate([allp*np.exp(1j*eps*W),allp*np.exp(-1j*eps*W)]);mm=np.tile(allm,(2,1));ww=np.tile(allw,(2,1));_,_,step=ops(n,L,dt);resp=[];nn=len(allp);den=np.sum(mask*abs(allp)**2,axis=1)
 for i in range(round(2/dt)+1):
  if i%round(.1/dt)==0:resp.append(np.sum(mask*(abs(z[:nn])**2-abs(z[nn:])**2),axis=1)/(2*eps*np.maximum(den,1e-30)))
  if i<round(2/dt):z,mm,ww=step(z,mm,ww)
 resp=np.array(resp).T;tr=np.array(tr);tt=np.array(times);late1=(tt>=3)&(tt<4);late2=tt>=7
 for i,r in enumerate(rows):
  a=tr[:,i];refresp=resp[N+r['region']];err=float(np.linalg.norm(resp[i]-refresp)/max(np.linalg.norm(refresp),1e-12));r.update(initial=a[0].tolist(),late1=a[late1].mean(axis=0).tolist(),late2=a[late2].mean(axis=0).tolist(),response_error=err,reference_response_norm=float(np.linalg.norm(refresp)),kick_energy=float(injected[i+1]),trace=a.tolist());r['recovered']=bool(r['late2'][0]<.15 and r['late2'][1]<.2 and r['late2'][2]<.2 and err<.5 and np.linalg.norm(refresp)>1e-6)
 return dict(rows=rows,max_energy_drift_full=ed,max_norm_drift=nd,instant_density_change=dens0,times=times)

def main():
 old=json.loads((P/'circumpunct_causal_individuality_results.json').read_text());out=dict(parameters=dict(T=8,repeat_time=4,amplitudes=[.5,1.5],criteria='late mean aligned complex distance <.15, density error <.2, weighted norm error <.2, final even phase probe trace relative error <.5 and reference trace norm >1e-6',metrics=['phase_aligned_complex_distance','density_relative_l2','weighted_mass_relative_error','current_error_normalized_density','permeability','reference_permeability']),runs=[])
 def save(): (P/'circumpunct_relational_repair_results.json').write_text(json.dumps(out,indent=2))
 for run in old['runs']:
  n,dt,seed=run['n'],run['dt'],run['seed'];x,states,ts,X=baseline(n,dt,seed)
  for t in [80,96]:
   choices=[r for r in run['rows'] if r['t']==t]
   if not choices:continue
   r=choices[0];ix=np.argmin(abs(ts-t));ends=np.array([[X[ix,r['a']],X[ix,r['b']]],[X[ix,r['control_a']],X[ix,r['control_b']]]]);v=experiment(states[t],x,dt,ends);v.update(n=n,dt=dt,seed=seed,t=t,kinds=['inferred','arbitrary'],ends=ends.tolist());out['runs'].append(v);print(n,seed,t,v['max_energy_drift_full'],sum(q['recovered'] for q in v['rows']),flush=True);save()
 for n,dt in [(256,.01),(512,.005)]:
  L=48.;x,D,_=ops(n,L,dt);r,(_,a,*_)=solve(n,L,1.,1.,4.,4.,False);state=(a.astype(complex),np.fft.fft(a*a)/D,np.zeros(n,complex));ends=np.array([[20.,28.],[16.,32.]]);v=experiment(state,x,dt,ends);v.update(n=n,dt=dt,seed=-1,t=0,kinds=['stationary8','stationary16'],ends=ends.tolist(),stationary_residual=r['residual']);out['runs'].append(v);print('stationary',n,v['max_energy_drift_full'],sum(q['recovered'] for q in v['rows']),flush=True);save()
def weak_control():
 path=P/'circumpunct_relational_repair_results.json';out=json.loads(path.read_text());n=512;dt=.005;L=48.;x,D,_=ops(n,L,dt);r,(_,a,*_)=solve(n,L,1.,1.,4.,4.,False);state=(a.astype(complex),np.fft.fft(a*a)/D,np.zeros(n,complex));ends=np.array([[20.,28.],[16.,32.]]);v=experiment(state,x,dt,ends,amplitudes=(.02,));v.update(n=n,dt=dt,seed=-2,t=0,kinds=['weak_stationary8','weak_stationary16'],ends=ends.tolist(),stationary_residual=r['residual']);out['runs']=[z for z in out['runs'] if z['seed']!=-2]+[v];path.write_text(json.dumps(out,indent=2));print('weak',sum(q['recovered'] for q in v['rows']),len(v['rows']),flush=True)
if __name__=='__main__':
 import sys
 if '--weak-only' not in sys.argv:main()
 weak_control()
