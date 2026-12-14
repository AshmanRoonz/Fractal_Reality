"""Experiment 43: finite-volume flux conservation and minimum-norm closure.
Periodic cubic grid, unit spacing, zero-mean compensated sources, q=4*pi*G*m.
No inverse-square force is used in the solver. The quadratic norm and geometry are assumed.
"""
import json
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent

def solve(rho):
    n=rho.shape[0]
    k=4*np.sin(np.pi*np.fft.fftfreq(n))**2
    kz=4*np.sin(np.pi*np.fft.rfftfreq(n))**2
    lam=k[:,None,None]+k[None,:,None]+kz[None,None,:]
    rh=np.fft.rfftn(rho); lam[0,0,0]=1
    ph=-rh/lam; ph[0,0,0]=0
    phi=np.fft.irfftn(ph,s=rho.shape,axes=(0,1,2))
    return [-np.roll(phi,-1,a)+phi for a in range(3)]

def divergence(g):
    return sum(x-np.roll(x,1,a) for a,x in enumerate(g))

def cube_flux(g,c,r):
    s=slice(c-r,c+r+1)
    flux=0.
    for a in range(3):
        hi=[s]*3; lo=[s]*3
        hi[a]=c+r; lo[a]=c-r-1
        flux+=g[a][tuple(hi)].sum()-g[a][tuple(lo)].sum()
    return float(flux)

def norm2(g): return float(sum(np.sum(x*x) for x in g))

def point(n):
    rho=np.full((n,)*3,-1/n**3); rho[(n//2,)*3]+=1
    return rho

def main():
    results={'units':'lattice spacing 1, total inward source strength q=1; periodic uniform compensator', 'grids':[]}
    for n in [65,97,129]:
        rho=point(n); c=n//2; g=solve(rho)
        r=np.arange(4,n//8+1,dtype=float)+.5
        f=-g[0][c+np.arange(4,n//8+1),c,c]
        slope=float(np.polyfit(np.log(r),np.log(f),1)[0]); coeff=4*np.pi*r*r*f
        radii=list(range(1,n//4+1,2)); flux=[cube_flux(g,c,t) for t in radii]
        target=[-1+(2*t+1)**3/n**3 for t in radii]
        results['grids'].append(dict(n=n,radial_exponent=slope,mean_abs_inverse_square_coefficient_error=float(np.mean(abs(coeff-1))),max_divergence_residual=float(np.max(abs(divergence(g)+rho))),max_cube_flux_residual=float(np.max(abs(np.array(flux)-target))),r=r.tolist(),force=f.tolist(),radii=radii,flux=flux,flux_expected=target))
        if n!=129: del g,rho
    # A divergence-free circulating field: x component depends only on y, and y only on x.
    u=np.arange(n)*2*np.pi/n
    swirl=[np.broadcast_to(np.sin(u)[None,:,None],rho.shape).copy(),np.broadcast_to(-np.sin(u)[:,None,None],rho.shape).copy(),np.zeros_like(rho)]
    scale=np.sqrt(norm2(g)/norm2(swirl)); swirl=[x*scale for x in swirl]
    alt=[a+b for a,b in zip(g,swirl)]
    cross=float(sum(np.sum(a*b) for a,b in zip(g,swirl)))
    curl=lambda f: (np.roll(f[1],-1,0)-f[1])-(np.roll(f[0],-1,1)-f[0])
    results['counterexample']={'relative_field_difference_l2':np.sqrt(norm2(swirl)/norm2(g)), 'divergence_residual':float(np.max(abs(divergence(alt)+rho))), 'max_cube_flux_difference':max(abs(cube_flux(alt,c,t)-cube_flux(g,c,t)) for t in results['grids'][-1]['radii']), 'quadratic_norm_ratio':norm2(alt)/norm2(g),'normalized_cross_term':cross/norm2(g),'max_xy_curl_base':float(np.max(abs(curl(g)))),'max_xy_curl_alternative':float(np.max(abs(curl(alt))))}
    del alt,swirl
    # Four point centers in xy plane, equal total source and zero dipole.
    cluster=np.full_like(rho,-1/n**3)
    for dx,dy in [(2,0),(-2,0),(0,2),(0,-2)]: cluster[c+dx,c+dy,c]+=0.25
    gc=solve(cluster)
    # cell-centered vectors for comparison, using adjacent face averages
    a=[(x+np.roll(x,1,j))/2 for j,x in enumerate(g)]
    b=[(x+np.roll(x,1,j))/2 for j,x in enumerate(gc)]
    z=np.arange(n)-c; rr=np.sqrt(z[:,None,None]**2+z[None,:,None]**2+z[None,None,:]**2)
    diff=sum((x-y)**2 for x,y in zip(a,b)); base=sum(x*x for x in a)
    shell_r=[4,6,8,12,16,24,32]; err=[]
    for r0 in shell_r:
        mask=(rr>=r0-.5)&(rr<r0+.5)
        err.append(float(np.sqrt(diff[mask].sum()/base[mask].sum())))
    results['cluster']={'positions':[[2,0,0],[-2,0,0],[0,2,0],[0,-2,0]],'strengths':[.25]*4,'shell_r':shell_r,'relative_vector_error':err,'fitted_exponent_6_to_24':float(np.polyfit(np.log(shell_r[1:6]),np.log(err[1:6]),1)[0]),'max_enclosing_flux_difference':max(abs(cube_flux(gc,c,t)-cube_flux(g,c,t)) for t in range(2,33))}
    # dimension scaling conditional on spherical symmetry, unit flux.
    results['dimension_exponents']={str(d):1-d for d in [1,2,3,4,5]}
    (ROOT/'circumpunct_center_flux_results.json').write_text(json.dumps(results,indent=2))
    fig,ax=plt.subplots(1,3,figsize=(13,4),layout='constrained')
    for row in results['grids']: ax[0].loglog(row['r'],row['force'],'o-',ms=3,label=f"{row['n']}³")
    r=np.array(results['grids'][-1]['r']);ax[0].loglog(r,1/(4*np.pi*r*r),'k--',label='1/(4πr²)');ax[0].set(xlabel='Distance (lattice units)',ylabel='Inward face field',title='Point source: local field');ax[0].legend()
    row=results['grids'][-1];ax[1].plot(row['radii'],-np.array(row['flux']),'o',ms=3,label='Computed');ax[1].plot(row['radii'],-np.array(row['flux_expected']),'--',label='Compensated source');ax[1].set(xlabel='Cube half-width',ylabel='Inward flux',title='Flux across nested boundaries');ax[1].legend()
    ax[2].loglog(shell_r,np.array(err)*100,'o-',label='Four centers vs. one');ax[2].loglog(shell_r,100*err[2]*(np.array(shell_r)/shell_r[2])**-2,'--',label='Relative r⁻² trend');ax[2].set(xlabel='Shell radius',ylabel='Relative field difference (%)',title='A cluster becomes pointlike');ax[2].legend()
    fig.savefig(ROOT/'circumpunct_center_flux_test.png',dpi=160);plt.close(fig)
    print(json.dumps({k:v for k,v in results.items() if k!='grids'},indent=2));print([{k:v for k,v in row.items() if not isinstance(v,list)} for row in results['grids']])
if __name__=='__main__': main()
