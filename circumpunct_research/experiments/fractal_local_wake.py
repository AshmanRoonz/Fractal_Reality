"""Local harmonic ring: static/driven response and conservative moving source.
All units dimensionless. Run with Python 3 + NumPy; writes two CSVs beside script.
"""
from pathlib import Path
import numpy as np
import csv
P=Path(__file__).resolve().parent
N=256; j=np.arange(N); c=1.; w0=1.; sig=.8
k=2*np.pi*np.fft.fftfreq(N); eig=w0*w0+4*c*c*np.sin(k/2)**2

def K(u): return w0*w0*u+c*c*(2*u-np.roll(u,1)-np.roll(u,-1))
def f(x):
    th=2*np.pi*(j-x)/N
    a=np.exp((np.cos(th)-1)*(N/(2*np.pi*sig))**2)
    b=a*np.sin(th)*N/(2*np.pi*sig**2)
    s=a.sum(); return a/s, (b-a*b.sum()/s)/s

def write(name, rows):
    with open(P/name,'w',newline='') as file:
        w=csv.DictWriter(file,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

# Response to a single local point driver; no wave shape supplied.
rows=[]
for omega in [0.,.8,1.2,1.5,1.8,2.4]:
    gamma=.05
    G=np.fft.ifft(1/(eig-omega**2+1j*gamma*omega))
    maxima=[d for d in range(1,41) if G[d].real>G[d-1].real and G[d].real>G[d+1].real]
    print('frequency',omega,'positive-distance local maxima',maxima[:5], 'G1',G[1].real)
    for d in range(41): rows.append(dict(frequency=omega,distance=d,real_response=G[d].real,imag_response=G[d].imag))
write('fractal_local_wake_response.csv',rows)

# Integrate local driven equations as independent check: RK4, demodulate last 20 periods.
omega=1.5; gamma=.05; period=2*np.pi/omega; dt=period/160; u=np.zeros(N); v=u.copy(); driver=np.zeros(N);driver[0]=1
acc=lambda u,v,t: -K(u)-gamma*v+driver*np.cos(omega*t)
coef=np.zeros(N,complex); num=160*20; steps=160*100
for i in range(steps):
    t=i*dt
    a=acc(u,v,t); b=acc(u+dt*v/2,v+dt*a/2,t+dt/2); cc=acc(u+dt*(v+dt*a/2)/2,v+dt*b/2,t+dt/2); dd=acc(u+dt*(v+dt*b/2),v+dt*cc,t+dt)
    u+=dt*(v+2*(v+dt*a/2)+2*(v+dt*b/2)+(v+dt*cc))/6
    v+=dt*(a+2*b+2*cc+dd)/6
    if i>=steps-num: coef+=2*u*np.exp(-1j*omega*(t+dt))/num
G=np.fft.ifft(1/(eig-omega**2+1j*gamma*omega))
print('driven relative L2 validation',np.linalg.norm(coef-G)/np.linalg.norm(G))

# Autonomous Hamiltonian particle + field. Start from a relaxed field and kick particle.
def run(g,speed,dt,T=80.):
    x=64.; p=speed; w,wp=f(x); u=np.fft.ifft(g*np.fft.fft(w)/eig).real; v=np.zeros(N)
    def forces(x,u):
        w,wp=f(x); return g*np.dot(wp,u), -K(u)+g*w
    def energy():
        w,_=f(x); Ek=p*p/2; Ef=.5*(np.dot(v,v)+np.dot(u,K(u))); Ei=-g*np.dot(w,u)
        # energy above instantaneous minimum field + coupling
        minimum=-.5*g*g*np.dot(w,np.fft.ifft(np.fft.fft(w)/eig).real)
        return Ek, Ef, Ei, Ek+Ef+Ei, Ef+Ei-minimum
    e0=energy(); maxerr=0.; out=[]; n=round(T/dt); sample=round(5/dt)
    for i in range(n+1):
        if i%sample==0:
            ek,ef,ei,h,ex=energy(); maxerr=max(maxerr,abs(h-e0[3]));out.append(dict(coupling=g,initial_speed=speed,dt=dt,time=i*dt,position=x,velocity=p,kinetic=ek,field_energy=ef,interaction_energy=ei,total_energy=h,field_excess=ex))
        if i==n: break
        a,b=forces(x,u); p+=dt*a/2; v+=dt*b/2; x+=dt*p;u+=dt*v; a,b=forces(x,u);p+=dt*a/2;v+=dt*b/2
    print('motion',g,speed,dt,'end v',p,'K',out[-1]['kinetic'],'field excess',out[-1]['field_excess'],'max sampled H error',maxerr,'H0',e0[3]);return out
rows=[]
for g in [0.,1.,2.]:
    for speed in [.5,1.5]:
        for dt in [.04,.02]:rows.extend(run(g,speed,dt))
write('fractal_local_wake_energy.csv',rows)
