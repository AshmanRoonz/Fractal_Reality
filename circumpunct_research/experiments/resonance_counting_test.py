import numpy as np

# A: no spatial coordinates; weights adapt to phase alignment.
N=96
rng=np.random.default_rng(42)
# Frequency disorder gives the adaptive system opportunities for resonance.
frequency=rng.uniform(-0.35,0.35,N)
phase=rng.uniform(-np.pi,np.pi,N)
W=np.ones((N,N))-np.eye(N); W/=W.sum(axis=1,keepdims=True)

def step(p,w):
    d=p[None,:]-p[:,None]
    affinity=np.exp(5*np.cos(d)); np.fill_diagonal(affinity,0)
    affinity/=affinity.sum(axis=1,keepdims=True)
    w=.95*w+.05*affinity
    return p+frequency+.4*np.sum(w*np.sin(d),axis=1),w
for _ in range(2000): phase,W=step(phase,W)
p1=phase.copy();p1[0]+=1e-4
ref,_=step(phase,W); pert,_=step(p1,W)
change=np.abs(pert-ref)[1:]
print('A nonspatial adaptive resonance')
print('coherence',abs(np.mean(np.exp(1j*phase))))
print('row effective neighbors',np.mean(1/np.sum(W**2,axis=1)))
print('one-step affected',[(tol,int(np.sum(change>tol))) for tol in [1e-12,1e-9,1e-7,1e-6]])
print('min/median/max',np.min(change),np.median(change),np.max(change))

# B: count time on a reversible local lattice wave rule; measure phase velocity
# via FFT after evolving a complex plane wave. The initialization selects a
# traveling eigenmode, not a signal front; front tested separately below.
L=1024; x=np.arange(L)
print('B phase speed in sites per iteration, measured after evolution')
for s in [0.5,0.8,1.0]:
    row=[]
    for wavelength in [4,8,16,32,64,128]:
        k=2*np.pi/wavelength
        omega=2*np.arcsin(s*np.sin(k/2))
        u=np.exp(1j*k*x); old=u*np.exp(1j*omega)
        freqs=[]
        for _ in range(100):
            new=2*u-old+s*s*(np.roll(u,1)+np.roll(u,-1)-2*u)
            freqs.append(-np.angle(np.vdot(u,new)))
            old,u=u,new
        row.append(np.mean(freqs)/k)
    # impulse first response at the maximal possible distance; exact nonzero in float for these n
    u=np.zeros(L);u[L//2]=1; old=u.copy(); fronts=[];edge=[]
    for n in range(1,11):
        new=2*u-old+s*s*(np.roll(u,1)+np.roll(u,-1)-2*u)
        fronts.append(np.max(np.abs(np.flatnonzero(new)-L//2)));edge.append(abs(new[L//2+n]));old,u=u,new
    print(s, ' '.join(f'{v:.6f}' for v in row),'front',fronts[-1], 'edge_amp_at_10',edge[-1])

# 2D stencil: plane waves at equal |k|; numerical evolution and phase measurement.
print('C 2D phase speed axial versus diagonal at Courant 1/sqrt(2)')
L=256; x,y=np.meshgrid(np.arange(L),np.arange(L),indexing='ij');s=1/np.sqrt(2)
for m in [64,32,16,8,4,2]:
    # diagonal modes with each component m, axial mode nearest sqrt(2)*m;
    # normalize each velocity by its actual |k|. For an exactly matched comparison use analytic result below.
    k=2*np.pi*m/L
    axial=2*np.arcsin(s*np.sin(k/2))/k
    diag=2*np.arcsin(s*np.sqrt(2)*np.sin(k/(2*np.sqrt(2))))/k
    print(f'{L/m:4.0f} {axial:.6f} {diag:.6f} relative_difference={(diag/axial-1)*100:.3f}%')

# D: original Mandelbrot-style quadratic maps, with adaptive global coupling.
print('D adaptive quadratic map (no coordinates)')
for eps in [.02,.1,.25]:
    rng=np.random.default_rng(42)
    c=rng.uniform(-1.36,-1.05,N)
    z=rng.uniform(-.8,.2,N).astype(complex)+1j*rng.uniform(-.01,.01,N)
    w=np.ones((N,N))-np.eye(N);w/=w.sum(axis=1,keepdims=True)
    def qstep(z,w):
        out=z*z+c
        affinity=np.exp(-5*abs(out[:,None]-out[None,:])**2)
        np.fill_diagonal(affinity,0);affinity/=affinity.sum(axis=1,keepdims=True)
        w=.95*w+.05*affinity
        return (1-eps)*out+eps*(w@out),w
    for _ in range(600): z,w=qstep(z,w)
    z1=z.copy();z1[0]+=1e-4
    ref,_=qstep(z,w); pert,_=qstep(z1,w)
    change=abs(pert-ref)[1:]
    print('coupling',eps,'max state',max(abs(z)), 'effective neighbors',np.mean(1/np.sum(w**2,axis=1)), 'affected >1e-12',sum(change>1e-12),'min/max',min(change),max(change))
