"""Rigid-rotor quantization of the existing dimensionless Skyrme hedgehog.
Requires circumpunct_gravitating_wholes.py, numpy and scipy.
No physical calibration. FR character is a quantum assumption, not derived.
"""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import simpson
from scipy.linalg import expm
from circumpunct_gravitating_wholes import solve

profiles=[]
for outer,eps,tol in [(20,1e-3,1e-7),(40,1e-3,1e-7),(80,1e-3,1e-8)]:
    sol,info=solve(0,outer,tol,eps=eps)
    r=np.geomspace(eps,outer,30001)
    f,fp=sol.sol(r)[:2]; s=np.sin(f)**2; y=s/r**2
    M=4*np.pi*simpson(r*r*(fp*fp+2*y+2*fp*fp*y+y*y),x=r)
    I2=16*np.pi/3*simpson(r*r*s,x=r)
    I4=16*np.pi/3*simpson(r*r*s*(fp*fp+y),x=r)
    I=I2+I4
    # Tail f~C/r^2. leading omitted inertia and energy terms.
    C=f[-1]*outer**2
    I_tail=16*np.pi/3*C*C/outer
    M_tail=8*np.pi*C*C/outer**3
    profiles.append(dict(outer=outer,mass=M,inertia_line=I2,inertia_interface=I4,inertia=I,inertia_tail=I_tail,inertia_corrected=I+I_tail,mass_corrected=M+M_tail))
    print(profiles[-1],flush=True)
# Construct exact angular momentum matrices; check Casimir and 2pi,4pi rotation.
rotors=[]
I=profiles[-1]['inertia_corrected']; M=profiles[-1]['mass_corrected']
for twicej in range(9):
    j=twicej/2; m=np.arange(-j,j+1); z=np.diag(m); plus=np.zeros((len(m),len(m)),complex)
    for k in range(len(m)-1): plus[k+1,k]=np.sqrt(j*(j+1)-m[k]*(m[k]+1))
    x=(plus+plus.T.conj())/2; y=(plus-plus.T.conj())/(2*1j)
    eye=np.eye(len(m)); cas=x@x+y@y+z@z
    # arbitrary rotation axis, not just diagonal z
    axis=(x+2*y+3*z)/np.sqrt(14)
    rotors.append(dict(j=j,energy=j*(j+1)/(2*I),degeneracy=len(m)**2,casimir_error=float(np.linalg.norm(cas-j*(j+1)*eye)),rotation_2pi_error=float(np.linalg.norm(expm(-2j*np.pi*axis)-(-1)**twicej*eye)),rotation_4pi_error=float(np.linalg.norm(expm(-4j*np.pi*axis)-eye)),FR_odd_allowed=bool(twicej%2)))
# Composite spin-1/2 states: singlet and triplet.
sig=[np.array([[0,1],[1,0]],complex),np.array([[0,-1j],[1j,0]]),np.diag([1,-1])]
J=[(np.kron(s,np.eye(2))+np.kron(np.eye(2),s))/2 for s in sig]
C2=sum(a@a for a in J); eig=np.linalg.eigvalsh(C2)
# Pure singlet reduced state and global purity.
psi=np.array([0,1,-1,0])/np.sqrt(2); mat=psi.reshape(2,2); rho=mat@mat.T.conj()
composition=dict(casimir_eigenvalues=eig.tolist(),singlet_reduced_purity=float(np.trace(rho@rho)),singlet_total_purity=float(np.vdot(psi,psi).real**2),two_pi_error=float(np.linalg.norm(expm(-2j*np.pi*J[0])-np.eye(4))))
results=dict(profiles=profiles,rotors=rotors,composition=composition,delta_gap=1.5/I,rest_energy=M)
Path(__file__).with_name('circumpunct_collective_spin_results.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results,indent=2))
