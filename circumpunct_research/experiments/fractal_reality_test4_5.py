"""Fractal Reality Tests 4 and 5: autonomous activity and wake/sleep/re-wake.

This is an illustrative numerical model, NOT evidence about minds, sleep,
consciousness, an infinite physical field, or new physics.

Architecture (adapts Test 3): seven private dynamical centers receive only
projections of ONE shared spatial field. Each center's internal state is
inaccessible to other centers. Center output is added to the shared field.

Test 4: turn off an oscillatory external driver. Is an oscillation maintained?
Controls: no field feedback, no slow private state.
Test 5: wake -> sleep (driver off and output gated) -> wake (driver back).
Controls: erase slow private state at re-wake, continuous wake, no feedback,
no slow private state. Sleep is a programmed low-input, low-output interval;
it is NOT biologically modeled sleep. Frozen memory is a modeling assumption.

Run: python fractal_reality_test4_5.py
Requires numpy, matplotlib. All outputs go beside this script.
"""
from pathlib import Path
import csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parent
N, M = 7, 96
SEED = 20261123
TRIALS = 40
PERIOD = 110
WAKE1_END = 1540  # 14 periods
SLEEP_END = 2640  # 10 periods later
AUTONOMOUS_END = 3740  # +20 periods beyond wake-1 stop
WAKE2_END = 3960  # +12 periods after sleep
DECAY, DIFFUSION = 0.085, 0.15
DRIVE, FEEDBACK = 0.065, 0.012
CENTER_RESPONSE, MEMORY_RESPONSE = 0.075, 0.025
PRIVATE_INFLUENCE, GAIN = 0.17, 3.0
SLEEP_OUTPUT_GATE = 0.10

x = np.arange(M)
positions = np.array([3, 17, 30, 43, 57, 71, 85])

def kernel(sigma, normalization):
    distance = np.abs(x[None, :] - positions[:, None])
    distance = np.minimum(distance, M - distance)
    value = np.exp(-0.5 * (distance / sigma) ** 2)
    if normalization == 'sum':
        return value / value.sum(axis=1, keepdims=True)
    return value / value.max(axis=1, keepdims=True)

READ = kernel(5., 'sum')
EMIT = kernel(6.5, 'max')
SOURCE_SHAPE = 1. + 0.20 * np.cos(2. * np.pi * x / M)

rng = np.random.default_rng(SEED)
BIAS = rng.uniform(0.20, 0.76, size=(TRIALS, N))
INITIAL_H = rng.uniform(-0.8, 0.8, size=(TRIALS, N))


def simulate(mode):
    arms = (['full', 'no_feedback', 'no_memory'] if mode == 'autonomous' else
            ['retained', 'reset', 'always_awake', 'no_feedback', 'no_memory'])
    narm = len(arms)
    time_len = AUTONOMOUS_END if mode == 'autonomous' else WAKE2_END
    armids = np.tile(np.arange(narm), TRIALS)
    B = TRIALS * narm
    bi = np.repeat(BIAS, narm, axis=0)
    phi = np.zeros((B, M))
    u = np.zeros((B, N))
    h = np.repeat(INITIAL_H, narm, axis=0).copy()
    # Memory-free control must start without memory, not merely clear it after step 0.
    h[armids == (2 if mode == 'autonomous' else 4), :] = 0.
    # Recorded per trial, allowing paired comparisons and uncertainty ranges.
    fieldrms = np.empty((time_len, TRIALS, narm))
    fieldmean = np.empty_like(fieldrms)
    emitted = np.empty((time_len, TRIALS, narm, N))
    memorynorm = np.empty_like(fieldrms)

    for t in range(time_len):
        sleep = mode == 'sleep' and WAKE1_END <= t < SLEEP_END
        source = DRIVE * np.sin(2 * np.pi * t / PERIOD) * SOURCE_SHAPE
        if mode == 'autonomous':
            source_on = t < WAKE1_END
            feedback_gate = np.where(armids == 1, 0., 1.)
            no_memory = armids == 2
        else:
            source_on = np.where(armids == 2, True, not sleep)
            feedback_gate = np.where(armids == 3, 0., 1.)
            if sleep:
                feedback_gate = np.where((armids == 0) | (armids == 1) |
                                         (armids == 4), SLEEP_OUTPUT_GATE, feedback_gate)
            no_memory = armids == 4
            # Ablation at exact moment stimulation returns. Before this both
            # memory-retained and memory-erased arms are identical.
            if t == SLEEP_END:
                h[armids == 1, :] = 0.

        field_input = phi @ READ.T  # ONLY path into centers
        u += CENTER_RESPONSE * (field_input + PRIVATE_INFLUENCE * h - u)
        if mode == 'sleep' and sleep:
            memory_rate = np.where((armids == 0) | (armids == 1), 0., MEMORY_RESPONSE)
        else:
            memory_rate = np.full(B, MEMORY_RESPONSE)
        h += memory_rate[:, None] * (np.tanh(0.65 * u + bi) - h)
        h[no_memory] = 0.
        q = np.tanh(GAIN * u + bi) - np.tanh(bi)
        laplacian = np.roll(phi, 1, axis=1) + np.roll(phi, -1, axis=1) - 2 * phi
        source_term = source_on[:, None] * source if isinstance(source_on, np.ndarray) else (source if source_on else 0.)
        phi = ((1. - DECAY) * phi + DIFFUSION * laplacian + source_term
               + FEEDBACK * ((feedback_gate[:, None] * q) @ EMIT))
        # Order is [trial, arm, ...]
        reshape_phi = phi.reshape(TRIALS, narm, M)
        fieldrms[t] = np.sqrt(np.mean(reshape_phi ** 2, axis=2))
        fieldmean[t] = np.mean(reshape_phi, axis=2)
        emitted[t] = q.reshape(TRIALS, narm, N)
        memorynorm[t] = np.linalg.norm(h.reshape(TRIALS, narm, N), axis=2)

    assert np.all(np.isfinite(phi))
    assert np.max(fieldrms) < 4.0, 'Unstable parameters'
    return dict(arms=arms, fieldrms=fieldrms, fieldmean=fieldmean,
                emitted=emitted, memorynorm=memorynorm)

A = simulate('autonomous')
W = simulate('sleep')

# TEST 4: Mean late amplitude is NOT a measure of ongoing dynamics. The key
# autonomous measure is temporal variation AFTER transient effects have died.
late_slice = slice(AUTONOMOUS_END - 550, AUTONOMOUS_END)
auto_mean_rms = A['fieldrms'][late_slice].mean(axis=0)
auto_osc_sd = A['fieldmean'][late_slice].std(axis=0)
auto_first_rms = A['fieldrms'][WAKE1_END-110:WAKE1_END].mean(axis=0)

# TEST 5: final periodic wake state and low-activity sleep state.
wake1_rms = W['fieldrms'][WAKE1_END-110:WAKE1_END].mean(axis=0)
sleep_rms = W['fieldrms'][SLEEP_END-110:SLEEP_END].mean(axis=0)
wake2_rms = W['fieldrms'][WAKE2_END-110:WAKE2_END].mean(axis=0)

# Paired recovery relative to an always-awake reference, using the same
# initial private biases, field equations, and sinusoidal phase.
# Moving-window RMS error in 7 center emissions, normalized to reference RMS.
MOVING = 55
THRESH = 0.05
POST = WAKE2_END-SLEEP_END
recovery_relative = np.empty((POST-MOVING+1, TRIALS, 2))
recovery_steps = np.full((TRIALS, 2), np.nan)
ref = W['emitted'][SLEEP_END:, :, 2, :]
ref_rms = np.sqrt(np.mean(ref[-1100:]**2,axis=(0,2)))
for a in (0, 1):
    diff2 = np.mean((W['emitted'][SLEEP_END:, :, a, :] - ref) ** 2, axis=2)
    # cumulative-sum moving mean for every trial
    rolling = np.cumsum(np.concatenate([np.zeros((1,TRIALS)), diff2],axis=0),axis=0)
    rolling = (rolling[MOVING:] - rolling[:-MOVING]) / MOVING
    recovery_relative[:,:,a] = np.sqrt(rolling) / ref_rms[None,:]
    for j in range(TRIALS):
        v = recovery_relative[:,j,a]
        # Sustained return: below 5% for an entire 110-step period.
        for i in range(len(v)-PERIOD+1):
            if np.all(v[i:i+PERIOD] < THRESH):
                recovery_steps[j,a] = i
                break

# Re-awake nonlinear harmonics: last ten full periods (1100 time steps).
TAIL = 1100
wake_field = W['fieldmean'][-TAIL:] # time, trial, arm
fourier = (2./TAIL) * np.abs(np.fft.rfft(wake_field-wake_field.mean(axis=0),axis=0))
second_amp = fourier[2*(TAIL//PERIOD)]
fund_amp = fourier[TAIL//PERIOD]

# Write data so all numerical claims are auditable.
records = []
for j in range(TRIALS):
    records.append(dict(
        trial=j+1,
        autonomous_full_late_rms=auto_mean_rms[j,0],
        autonomous_no_feedback_late_rms=auto_mean_rms[j,1],
        autonomous_no_memory_late_rms=auto_mean_rms[j,2],
        autonomous_full_late_temporal_sd=auto_osc_sd[j,0],
        autonomous_no_feedback_late_temporal_sd=auto_osc_sd[j,1],
        autonomous_no_memory_late_temporal_sd=auto_osc_sd[j,2],
        sleep_retained_wake1_rms=wake1_rms[j,0],
        sleep_retained_sleep_rms=sleep_rms[j,0],
        sleep_retained_rewake_rms=wake2_rms[j,0],
        sleep_reset_rewake_rms=wake2_rms[j,1],
        sleep_no_feedback_rewake_rms=wake2_rms[j,3],
        recovery_retained_steps=recovery_steps[j,0],
        recovery_reset_steps=recovery_steps[j,1],
        second_harmonic_retained=second_amp[j,0],
        second_harmonic_no_feedback=second_amp[j,3],
        last_sleep_memory_retained=W['memorynorm'][SLEEP_END-1,j,0],
        last_sleep_memory_to_reset=W['memorynorm'][SLEEP_END-1,j,1]
    ))
with open(OUT/'fractal_tests4_5_results.csv','w',newline='') as fp:
    writer=csv.DictWriter(fp,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)

STYLE = dict(bg='#080f0d',green='#3fe5a0',mint='#b9ffdb',orange='#ffbd7c',blue='#8ab7ff',white='#eafff2',muted='#b7cac1')
def prepare(title, ylabel):
    fig,ax=plt.subplots(figsize=(11.2,5.4),facecolor=STYLE['bg'])
    ax.set_facecolor(STYLE['bg'])
    ax.tick_params(colors=STYLE['white'])
    for spine in ax.spines.values():spine.set_color('#56816d')
    ax.xaxis.label.set_color(STYLE['white'])
    ax.yaxis.label.set_color(STYLE['white'])
    ax.grid(alpha=0.17,color='white',linewidth=.65)
    ax.set_title(title,color=STYLE['mint'],fontsize=17,weight='bold',pad=16)
    ax.set_ylabel(ylabel,color=STYLE['white'])
    ax.set_xlabel('Simulation steps',color=STYLE['white'])
    return fig,ax

def finish(fig,ax,filename):
    ax.legend(facecolor='#16291f',edgecolor='#5b9a7a',labelcolor=STYLE['white'],fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT/filename,dpi=175,facecolor=STYLE['bg'])
    plt.close(fig)

# Plot autonomous behavior.
fig,ax=prepare('TEST 4  |  DOES ACTIVITY PERSIST WITHOUT EXTERNAL STIMULATION?',
               'Field RMS amplitude (mean across 40 trials)')
ax.axvspan(WAKE1_END,AUTONOMOUS_END,color=STYLE['blue'],alpha=.10,label='External stimulation off')
for idx,label,color in [(0,'Feedback + private state',STYLE['green']),
                         (1,'No field feedback',STYLE['orange']),
                         (2,'Feedback without private memory',STYLE['blue'])]:
    mean=A['fieldrms'][:,:,idx].mean(axis=1)
    low=np.quantile(A['fieldrms'][:,:,idx],.10,axis=1)
    hi=np.quantile(A['fieldrms'][:,:,idx],.90,axis=1)
    ts=np.arange(len(mean))
    ax.plot(ts,mean,color=color,linewidth=2,label=label)
    ax.fill_between(ts,low,hi,color=color,alpha=.09)
ax.axvline(WAKE1_END,color=STYLE['white'],lw=1.25,ls='--')
ax.set_xlim(0,AUTONOMOUS_END)
finish(fig,ax,'fractal_test4_autonomy.png')

# Wake -> sleep -> wake, showing actual return of the oscillatory field.
fig,ax=prepare('TEST 5  |  WAKE, SLEEP, AND REAWAKENING',
               'Field RMS amplitude (mean across 40 trials)')
ax.axvspan(WAKE1_END,SLEEP_END,color=STYLE['blue'],alpha=.15,label='Sleep: low output, no stimulus')
for idx,label,color in [(0,'Sleep, private memory retained',STYLE['green']),
                         (2,'Continuous wake control',STYLE['orange']),
                         (3,'Sleep, no field feedback',STYLE['blue'])]:
    mean=W['fieldrms'][:,:,idx].mean(axis=1)
    ts=np.arange(len(mean))
    ax.plot(ts,mean,color=color,lw=1.9,label=label)
for point,label in [(WAKE1_END,'SLEEP'),(SLEEP_END,'WAKE')]:
    ax.axvline(point,color=STYLE['white'],ls='--',lw=1)
    ax.text(point+18,0.98,label,transform=ax.get_xaxis_transform(),color=STYLE['white'],fontsize=10,va='top')
ax.set_xlim(0,WAKE2_END)
finish(fig,ax,'fractal_test5_wake_sleep.png')

# Recovery of centers' private output pattern vs continuous-wake reference.
fig,ax=prepare('TEST 5  |  DOES RETAINING SLOW MEMORY SPEED REAWAKENING?',
               'Relative RMS error in center outputs vs continuous wake')
for a,label,color in [(0,'Retained slow memory',STYLE['green']),
                       (1,'Reset slow memory at wake',STYLE['orange'])]:
    mean=np.mean(recovery_relative[:,:,a],axis=1)
    q10=np.quantile(recovery_relative[:,:,a],.10,axis=1)
    q90=np.quantile(recovery_relative[:,:,a],.90,axis=1)
    ts=np.arange(len(mean))
    ax.plot(ts,mean,color=color,lw=2,label=label)
    ax.fill_between(ts,q10,q90,color=color,alpha=.12)
ax.axhline(THRESH,color=STYLE['white'],ls='--',lw=1,label='5% recovery criterion')
ax.set_xlim(0,350)
ax.set_xlabel('Steps since reawakening',color=STYLE['white'])
finish(fig,ax,'fractal_test5_recovery.png')

# Simple summary stats
mean=lambda x:float(np.mean(x))
median=lambda x:float(np.median(x))
summary={
  'autonomy_full_late_rms_mean': mean(auto_mean_rms[:,0]),
  'autonomy_no_feedback_late_rms_mean':mean(auto_mean_rms[:,1]),
  'autonomy_no_memory_late_rms_mean':mean(auto_mean_rms[:,2]),
  'autonomy_full_late_temporal_std_mean':mean(auto_osc_sd[:,0]),
  'wake1_full_field_rms_mean':mean(wake1_rms[:,0]),
  'sleep_full_field_rms_mean':mean(sleep_rms[:,0]),
  'rewake_full_field_rms_mean':mean(wake2_rms[:,0]),
  'wake2_nofeedback_rms_mean':mean(wake2_rms[:,3]),
  'postwake_recovery_retained_median_steps':median(recovery_steps[:,0]),
  'postwake_recovery_reset_median_steps':median(recovery_steps[:,1]),
  'retained_faster_fraction':mean(recovery_steps[:,0] < recovery_steps[:,1]),
  'reset_faster_fraction':mean(recovery_steps[:,1] < recovery_steps[:,0]),
  'second_harmonic_rewake_full_mean':mean(second_amp[:,0]),
  'second_harmonic_rewake_nofeedback_mean':mean(second_amp[:,3]),
  'private_memory_norm_last_sleep_mean':mean(W['memorynorm'][SLEEP_END-1,:,0]),
}
with open(OUT/'fractal_tests4_5_summary.txt','w') as fp:
    fp.write('TEST 4 and TEST 5: assumed toy dynamics, dimensionless units; 40 paired trials\n')
    for key,value in summary.items():fp.write(f'{key}: {value:.10g}\n')
    fp.write('EXPLICIT LIMITATIONS: sleep and memory freeze are programmed, not emergent.\n')
    fp.write('A late nonzero field may be a stationary equilibrium, not oscillatory autonomy.\n')
    fp.write('The internal biases and feedback supply activity without an energy budget.\n')
    fp.write('One-dimensional spatial geometry and field dynamics are assumed.\n')
    fp.write('Nothing in these tests establishes consciousness or physical field ontology.\n')
print('Test 4 & 5 complete: 40 matched trials')
for key,value in summary.items():print(f'{key}: {value:.7g}')
print('Files written: Python, CSV, summary, autonomy chart, wake-sleep chart, recovery chart')
