import numpy as np, json
from scipy.integrate import solve_ivp
from scipy.linalg import solve_banded
from pathlib import Path

def shell(l,a=.2,R=1.):
    # Unit-normalized angular harmonic, f=A r^l+B r^(-l-1).
    X=np.array([[a**l,a**(-l-1)],[R**l,R**(-l-1)]])
    Y=np.array([[-l*a**(l+1),(l+1)*a**(-l)], [l*R**(l+1),-(l+1)*R**(-l)]])
    return Y@np.linalg.inv(X)

def fem(l,n,K,a=.2,R=1.):
    r=np.linspace(a,R,n+1); h=(R-a)/n
    # Exact linear-element integration of r^2 times derivative product.
    grad=(r[:-1]**2+r[:-1]*r[1:]+r[1:]**2)/(3*h)
    ang=l*(l+1)*h/6
    diag=np.zeros(n+1); diag[:-1]+=grad+2*ang; diag[1:]+=grad+2*ang
    off=-grad+ang; diag[-1]+=K
    ab=np.zeros((3,n)); ab[1]=diag[1:]; ab[0,1:]=off[1:]; ab[2,:-1]=off[1:]
    rhs=np.zeros(n); rhs[0]=-off[0]
    return solve_banded((1,1),ab,rhs)[-1]

rows=[]
for l in range(7):
    A,C,D=shell(l)[0,0],shell(l)[0,1],shell(l)[1,1]
    # Scalar boundary texture stiffness, not literal shape bending.
    K=.1*l*(l+1)+.1*(l*(l+1))**2
    b=-C/(D+K); free=-C/D
    rows.append(dict(l=l,K=K,D=D,free=free,b=b,ratio=b/free,errors=[abs(fem(l,n,K)-b) for n in (50,100,200,400)]))

# Reciprocal field/boundary dynamics and power accounting.
k=1.; K=4.; gf=.1; gb=1.
s=np.sqrt((1-k/(2*K))/3); spinodal=4*K/k*s**3
b0=-np.sqrt(1-k/(2*K)); f0=b0/2

def run(U,T=30):
    # Ramp up and back to zero, then allow relaxation.
    def calc(t,y):
        if t<T: u=U*t/T; du=U/T
        elif t<2*T: u=U*(2-t/T); du=-U/T
        else: u=du=0.
        f,b,W,D=y
        df=k*(u+b-2*f)/gf; db=(k*(f-b)-K*b*(b*b-1))/gb
        return [df,db,k*(u-f)*du,gf*df*df+gb*db*db]
    ts=np.linspace(0,2*T+20,1601)
    sol=solve_ivp(calc,[0,2*T+20],[f0,b0,0,0],t_eval=ts,rtol=1e-9,atol=1e-11,max_step=.1)
    f,b,W,D=sol.y; u=U*np.maximum(0,1-np.abs(ts/T-1))
    E=.5*k*((f-u)**2+(f-b)**2)+K/4*(b*b-1)**2
    err=np.max(np.abs(E-E[0]-W+D))
    return dict(U=U,T=T,final_b=b[-1],final_f=f[-1],max_boundary_change=float(np.max(abs(b-b0))),max_field_change=float(np.max(abs(f-f0))),balance_error=err,work=W[-1],dissipation=D[-1],samples=[dict(t=float(ts[i]),u=float(u[i]),f=float(f[i]),b=float(b[i])) for i in range(0,len(ts),100)])

runs=[run(U,T) for T in [30,100] for U in [1.,2.,3.5,4.]]
res=dict(shell=rows,spinodal=spinodal,initial_boundary=b0,initial_field=f0,barrier=(K/4)*(1-k/(2*K))**2,runs=runs)
p=Path(__file__).with_name('circumpunct_persistence_results.json');p.write_text(json.dumps(res,indent=2))
for r in rows: print(r)
print('spinodal',spinodal,'barrier',res['barrier'])
for r in runs: print({k:v for k,v in r.items() if k!='samples'})
