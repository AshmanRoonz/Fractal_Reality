"""Conservative input/output experiments on a periodic 1D lattice.
Requires NumPy. Strang splitting of discrete Laplacian and onsite phase response.
No gravitational or gauge force is modeled. All units dimensionless.
"""
import numpy as np
import csv
from pathlib import Path
OUT=Path(__file__).resolve().parent

def sech(x): return 1/np.cosh(x)

def simulate(name,g,phase=None,h=.125,dt=.005,T=12):
    n=round(64/h); x=(np.arange(n)-n//2)*h
    if phase is None: u=sech(x).astype(complex)
    else: u=sech(x+4)+np.exp(1j*phase)*sech(x-4)
    k=2*np.pi*np.fft.fftfreq(n,d=h)
    lin=np.exp(-1j*(1-np.cos(k*h))/h**2*dt)
    norm=lambda a: h*np.sum(abs(a)**2)
    N0=norm(u)
    energy=lambda a: h*np.sum(.5*abs(np.roll(a,-1)-a)**2/h**2-.5*g*abs(a)**4)
    H0=energy(u); rows=[]
    for step in range(round(T/dt)+1):
        if step%round(1/dt)==0:
            rho=abs(u)**2; m=norm(u)
            right=x>0; left=x<0
            sep=(np.sum(x[right]*rho[right])/np.sum(rho[right])-np.sum(x[left]*rho[left])/np.sum(rho[left])) if phase is not None else float('nan')
            rows.append(dict(case=name,h=h,dt=dt,t=step*dt,norm=m,norm_rel_error=abs(m-N0)/N0,energy_abs_error=abs(energy(u)-H0),rms_width=np.sqrt(h*np.sum(x*x*rho)/m),central_fraction=h*np.sum(rho[abs(x)<=2])/m,peak=rho.max(),separation=sep))
        if step==round(T/dt): break
        u*=np.exp(.5j*g*abs(u)**2*dt)
        u=np.fft.ifft(lin*np.fft.fft(u))
        u*=np.exp(.5j*g*abs(u)**2*dt)
    return rows

def main():
    rows=[]
    for h,dt in [(.25,.01),(.125,.005),(.0625,.0025)]:
        for name,g,phase in [('linear',0,None),('focusing',1,None),('defocusing',-1,None),('pair_same',1,0),('pair_opposite',1,np.pi),('pair_quadrature',1,np.pi/2)]:
            rows+=simulate(name,g,phase,h,dt)
    with (OUT/'rtm_input_output_results.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    for r in rows:
        if r['t'] in [0,4,8,12] and r['h']==.125 or r['t']==12 and r['h']!=.125:
            print(r['case'],r['h'],r['t'], 'width',round(r['rms_width'],4),'fraction',round(r['central_fraction'],4),'separation',round(r['separation'],4),'peak',round(r['peak'],4))
    print('max relative norm error',max(r['norm_rel_error'] for r in rows)); print('max absolute energy error',max(r['energy_abs_error'] for r in rows))
    # Exact two-center example: i du/dt=-Jv, i dv/dt=-Ju.
    t=np.linspace(0,2*np.pi,1001); J=1
    a=np.cos(J*t); b=1j*np.sin(J*t)
    print('two-center exact norm error', np.max(abs(abs(a)**2+abs(b)**2-1)))
if __name__=='__main__': main()
