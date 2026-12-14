"""Fractal Reality Test 3: one greater field -> many private centers -> back to field.

This is a constructive toy model, not a physical or consciousness claim.
Each center sees ONLY a field projection; centers never read each other's state.
A nonlinear private dynamical transformation emits into a single evolving field.
Controls remove field feedback and replace nonlinear centers with linear ones.
A superposition control tests whether the multi-center field equals a sum of
responses obtained by running each center alone.

Usage: python fractal_reality_test3.py
Requires numpy, matplotlib; writes figures and CSV/summary alongside this file.
"""
from pathlib import Path
import csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=Path(__file__).resolve().parent
SEED=20261123
N=7
M=96
PERIOD=110
STEPS=3300
ANALYSIS_WINDOW=1100
TRIALS=20
DECAY=.085
DIFFUSION=.15
DRIVE=.065
FEEDBACK=.012
CENTER_RESPONSE=.075
MEMORY_RESPONSE=.025
PRIVATE_INFLUENCE=.17
GAIN=3.0
COL={'bg':'#09130f','panel':'#12241b','green':'#43e3a1','mint':'#a4ffd1','white':'#ecfff6','orange':'#ffc07b','blue':'#81b6ff','muted':'#a9c2b6'}

# All spatial distances and kernel widths are assumed, NOT generated.
x=np.arange(M,dtype=float)
positions=np.array([3,17,30,43,57,71,85])
def cyclic_dist(x, c):
    d=np.abs(x-c)
    return np.minimum(d,M-d)

def kernel(sigma, normalize='sum'):
    z=np.stack([np.exp(-.5*(cyclic_dist(x,c)/sigma)**2) for c in positions])
    if normalize=='sum': z/=z.sum(axis=1,keepdims=True)
    if normalize=='max': z/=z.max(axis=1,keepdims=True)
    return z
READ=kernel(5.0,'sum')  # each center samples a local region of the WHOLE field
EMIT=kernel(6.5,'max')   # each center emits to the SAME field
SOURCE_SHAPE=1+.20*np.cos(2*np.pi*x/M)

# One shared field Phi(x,t), nonlinear private states u_i, h_i.
# phi(t+1) = (1-decay)*phi + D*Laplacian(phi) + external(t) + beta*sum_i emit_i(x)*q_i(t)
# a_i(t) = sum_x READ_i(x)*phi(x,t)  (field converges to each center)
# u_i(t+1) = u_i + CENTER_RESPONSE*(a_i + PRIVATE_INFLUENCE*h_i - u_i)
# h_i(t+1) = h_i + MEMORY_RESPONSE*(tanh(0.65*u_i + b_i) - h_i) [nonlinear mode]
# q_i(t) = tanh(GAIN*u_i + b_i) - tanh(b_i) [nonlinear mode]
# linear controls: replace tanh terms with their affine analogues.

rng=np.random.default_rng(SEED)
bias=rng.uniform(.20,.76,size=(TRIALS,N))
private0=rng.uniform(-.8,.8,size=(TRIALS,N))

# Batch all 20 trials and all counterfactuals together, with matched initial states:
# 0=nonlinear full feedback, 1=nonlinear no feedback, 2=linear full feedback,
# 3=external-only baseline, 4..(4+N-1)=nonlinear single centers,
# (4+N)..(4+2N-1)=linear single centers.
ARMS=4+2*N
B=TRIALS*ARMS
trial_id=np.repeat(np.arange(TRIALS),ARMS)
arm_id=np.tile(np.arange(ARMS),TRIALS)
bi=bias[trial_id]
phi=np.zeros((B,M),dtype=float)
u=np.zeros((B,N),dtype=float)
h=private0[trial_id].copy()
mask=np.zeros((B,N))
for row,arm in enumerate(arm_id):
    if arm==0 or arm==2: mask[row,:]=1.
    if 4 <= arm < 4+N:mask[row,arm-4]=1.
    if arm>=4+N:mask[row,arm-4-N]=1.
# arms 1 and 3 both external-only: arm1 has local nonlinear dynamics, arm3 is a baseline.
feedback_rows=(arm_id!=1)&(arm_id!=3)
linear_rows=(arm_id==2)|(arm_id>=4+N)
for row in range(B):
    if not feedback_rows[row]: mask[row,:]=0.

# We retain 10 full cycles for harmonic analysis; field snapshots, private divergence.
field_tail=np.zeros((B,ANALYSIS_WINDOW))
local_tail=np.zeros((TRIALS,N,ANALYSIS_WINDOW))
center_tail=np.zeros((TRIALS,N,ANALYSIS_WINDOW))
field_snapshots=[]

for t in range(STEPS):
    local=phi @ READ.T # Only permitted information into centers
    # Private center states depend on local field and a hidden memory term.
    u += CENTER_RESPONSE*(local+PRIVATE_INFLUENCE*h-u)
    nonlinear_h=np.tanh(.65*u+bi)
    linear_h=.65*u+bi
    h += MEMORY_RESPONSE*(np.where(linear_rows[:,None],linear_h,nonlinear_h)-h)
    nonlinear_q=np.tanh(GAIN*u+bi)-np.tanh(bi)
    linear_q=GAIN*u*(1.-np.tanh(bi)**2)
    q=np.where(linear_rows[:,None],linear_q,nonlinear_q)
    # All expressions are deposited in the shared field: NO s_i -> s_j call.
    injection=(q*mask) @ EMIT
    source=DRIVE*np.sin(2*np.pi*t/PERIOD)*SOURCE_SHAPE
    laplace=np.roll(phi,1,axis=1)+np.roll(phi,-1,axis=1)-2*phi
    phi=(1-DECAY)*phi+DIFFUSION*laplace+source+FEEDBACK*injection
    if t>=STEPS-ANALYSIS_WINDOW:
        idx=t-(STEPS-ANALYSIS_WINDOW)
        field_tail[:,idx]=np.mean(phi,axis=1)
        selected=np.arange(TRIALS)*ARMS
        local_tail[:,:,idx]=local[selected]
        center_tail[:,:,idx]=q[selected]
    if (t in (STEPS-ANALYSIS_WINDOW,STEPS-1)):
        field_snapshots.append(phi[0].copy())

signals=field_tail.reshape(TRIALS,ARMS,ANALYSIS_WINDOW)
# Calculate Fourier amplitudes at fundamental and new harmonics. Includes 10 cycles exactly.
frequencies=np.fft.rfftfreq(ANALYSIS_WINDOW,1)
fft=np.fft.rfft(signals-np.mean(signals,axis=2,keepdims=True),axis=2)*2/ANALYSIS_WINDOW
kfund=ANALYSIS_WINDOW//PERIOD
amp=np.abs(fft)
fund=amp[:,:,kfund]
second=amp[:,:,2*kfund]
third=amp[:,:,3*kfund]
# Nonadditivity: one whole with all 7 emitters vs baseline + sum of individual responses.
baseline=signals[:,3,:]
full=signals[:,0,:]
additive_pred=baseline+np.sum(signals[:,4:4+N,:]-baseline[:,None,:],axis=1)
# RMS interaction compared against total feedback-induced difference, not total AC drive.
rms=lambda a:np.sqrt(np.mean(a*a,axis=-1))
interaction_rms=rms(full-additive_pred)
feedback_effect=rms(full-baseline)
ratio=interaction_rms/(feedback_effect+1e-14)
linear_full=signals[:,2,:]
linear_additive=baseline+np.sum(signals[:,4+N:,:]-baseline[:,None,:],axis=1)
linear_interaction_rms=rms(linear_full-linear_additive)
linear_feedback_effect=rms(linear_full-baseline)
linear_ratio=linear_interaction_rms/(linear_feedback_effect+1e-14)
# Field-to-center readout distinctness at same time.
local_last=local_tail[:,:,-1]
local_spread=np.std(local_last,axis=1)
response_spread=np.std(center_tail[:,:,-1],axis=1)

# Direct control: local private-variable change does not immediately change field,
# absent a new emitted q. Center state is never an argument to another center.
# Results quantify only what the mathematical assumptions enforce.

# Prepare summaries, numerical checks
assert np.all(np.isfinite(signals))
assert np.max(np.abs(signals)) < 6.0, 'Unstable run: retune parameters'
print(f'Trials={TRIALS}, centers={N}, field locations={M}, cycles={STEPS/PERIOD:g}')
print(f'Full field: fundamental amp {fund[:,0].mean():.5f}, 2nd harmonic {second[:,0].mean():.5f}, 3rd {third[:,0].mean():.5f}')
print(f'No feedback field: fundamental amp {fund[:,1].mean():.5f}, 2nd {second[:,1].mean():.7f}, 3rd {third[:,1].mean():.7f}')
print(f'Linear centers: fundamental amp {fund[:,2].mean():.5f}, 2nd {second[:,2].mean():.7f}, 3rd {third[:,2].mean():.7f}')
print('Nonlinear interaction RMS',interaction_rms.mean(),'nonadditivity fraction',ratio.mean())
print('Linear interaction RMS',linear_interaction_rms.mean(),'nonadditivity fraction',linear_ratio.mean())
print('Local field spread',local_spread.mean(),'center emission spread',response_spread.mean())

# Chart 1 frequency domain
fig,axs=plt.subplots(1,2,figsize=(12.5,5.3),layout='constrained',facecolor=COL['bg'])
for ax in axs:
    ax.set_facecolor(COL['bg']);ax.tick_params(colors=COL['white']);ax.grid(alpha=.12,color='white')
    for sp in ax.spines.values():sp.set_color('#4c7761')
    ax.xaxis.label.set_color(COL['white']);ax.yaxis.label.set_color(COL['white']);ax.title.set_color(COL['white'])
times=np.arange(ANALYSIS_WINDOW)/PERIOD
axs[0].plot(times,signals[0,0],lw=2.3,color=COL['green'],label='Nonlinear + feedback')
axs[0].plot(times,signals[0,1],lw=1.6,color=COL['orange'],label='No feedback')
axs[0].plot(times,signals[0,2],lw=1.6,color=COL['blue'],label='Linear centers')
axs[0].set(xlabel='Cycles (last 10)',ylabel='Mean field amplitude',title='One shared field, three causal tests')
axs[0].set_xlim(0,4)
axs[0].legend(facecolor=COL['panel'],labelcolor=COL['white'],edgecolor='#487159',fontsize=9)
xp=np.arange(1,7)
width=.23
for j,(arm,label,color) in enumerate([(0,'Nonlinear + feedback',COL['green']),(1,'No feedback',COL['orange']),(2,'Linear centers',COL['blue'])]):
    axs[1].bar(xp+(j-1)*width,amp[:,arm, kfund*xp].mean(axis=0),width=width,label=label,color=color)
axs[1].set(xlabel='Harmonic (1 = supplied frequency)',ylabel='Mean harmonic amplitude',title='Are new frequencies expressed in the field?',xticks=xp)
axs[1].legend(facecolor=COL['panel'],labelcolor=COL['white'],edgecolor='#487159',fontsize=8)
fig.suptitle('TEST 3  |  CONVERGENCE AND EMERGENCE',color=COL['mint'],fontsize=19,weight='bold')
fig.savefig(OUT/'fractal_test3_field_harmonics.png',dpi=180,facecolor=COL['bg']);plt.close(fig)

# Chart 2 non-additive collective organization
fig,axs=plt.subplots(1,2,figsize=(12.4,5.2),layout='constrained',facecolor=COL['bg'])
for ax in axs:
    ax.set_facecolor(COL['bg']);ax.tick_params(colors=COL['white']);ax.grid(alpha=.12,color='white')
    for sp in ax.spines.values():sp.set_color('#4c7761')
    ax.xaxis.label.set_color(COL['white']);ax.yaxis.label.set_color(COL['white']);ax.title.set_color(COL['white'])
axs[0].plot(times,full[0],color=COL['green'],lw=2.2,label='All centers together')
axs[0].plot(times,additive_pred[0],color=COL['orange'],lw=1.7,ls='--',label='Sum of single-center runs')
axs[0].set_xlim(0,4)
axs[0].set(xlabel='Cycles (last 10)',ylabel='Mean field amplitude',title='Does the whole equal a sum of isolated responses?')
axs[0].legend(facecolor=COL['panel'],labelcolor=COL['white'],edgecolor='#487159',fontsize=9)
axs[1].scatter(np.arange(1,TRIALS+1),ratio,color=COL['green'],s=44,label='Nonlinear centers')
axs[1].scatter(np.arange(1,TRIALS+1),linear_ratio,color=COL['blue'],s=37,marker='x',label='Linear centers')
axs[1].axhline(ratio.mean(),color=COL['mint'],lw=1.5,ls='--',label=f'Nonlinear mean {ratio.mean():.1%}')
axs[1].axhline(linear_ratio.mean(),color=COL['blue'],lw=1.2,ls=':',label=f'Linear mean {linear_ratio.mean():.1%}')
axs[1].set(xlabel='Trial',ylabel='Non-additive residual / total feedback effect',title='Difference attributable to collective interaction',ylim=(0,max(.05,ratio.max()*1.15,linear_ratio.max()*1.15)))
axs[1].legend(facecolor=COL['panel'],labelcolor=COL['white'],edgecolor='#487159',fontsize=9)
fig.suptitle('TEST 3  |  THE WHOLE VS. A SUM OF PARTS',color=COL['mint'],fontsize=19,weight='bold')
fig.savefig(OUT/'fractal_test3_nonadditivity.png',dpi=180,facecolor=COL['bg']);plt.close(fig)

# Chart 3 field converges through different kernels to distinct centers, then re-enters.
fig,axs=plt.subplots(2,1,figsize=(11,6.8),layout='constrained',facecolor=COL['bg'])
for ax in axs:
    ax.set_facecolor(COL['bg']);ax.tick_params(colors=COL['white']);ax.grid(alpha=.10,color='white')
    for sp in ax.spines.values():sp.set_color('#4c7761')
    ax.xaxis.label.set_color(COL['white']);ax.yaxis.label.set_color(COL['white']);ax.title.set_color(COL['white'])
for i in range(N):
    axs[0].plot(times[:220],local_tail[0,i,:220],lw=1.5,label=f'Center {i+1}')
    axs[1].plot(times[:220],center_tail[0,i,:220],lw=1.5,label=f'Center {i+1}')
axs[0].set(title='Different convergent readings of one field',ylabel='Convergent input',xlim=(0,2))
axs[1].set(title='Different emergent expressions',xlabel='Cycles',ylabel='Expressed signal',xlim=(0,2))
axs[1].legend(ncol=7,loc='upper center',fontsize=8,facecolor=COL['panel'],labelcolor=COL['white'],edgecolor='#487159')
fig.suptitle('TEST 3  |  PRIVATE CENTERS, SHARED FIELD',color=COL['mint'],fontsize=19,weight='bold')
fig.savefig(OUT/'fractal_test3_distinct_centers.png',dpi=180,facecolor=COL['bg']);plt.close(fig)

records=[]
for i in range(TRIALS):
    records.append({'trial':i+1,'full_fundamental':fund[i,0],'full_second_harmonic':second[i,0], 'full_third_harmonic':third[i,0],
            'no_feedback_second_harmonic':second[i,1],'linear_second_harmonic':second[i,2],
            'multi_center_interaction_rms':interaction_rms[i], 'interaction_fraction':ratio[i], 'linear_interaction_fraction':linear_ratio[i],
            'local_input_spread':local_spread[i], 'output_spread':response_spread[i]})
with open(OUT/'fractal_test3_results.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
with open(OUT/'fractal_test3_summary.txt','w') as f:
    f.write('Test 3: field convergence to private centers and emergent feedback\n')
    f.write('All amplitudes and time scales are dimensionless model quantities.\n')
    for key in records[0]:
        if key!='trial':f.write(f'{key}: mean={np.mean([r[key] for r in records]):.8g}, min={np.min([r[key] for r in records]):.8g}, max={np.max([r[key] for r in records]):.8g}\n')
    f.write('This is not evidence for consciousness or new physics; field, coordinates, and nonlinearities are assumed.\n')
print('Saved code, three charts, CSV, summary')
