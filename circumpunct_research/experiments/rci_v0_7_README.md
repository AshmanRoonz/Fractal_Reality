# RCI v0.7 — local metacognition and truthful reporting

Run with Python 3 and NumPy:

```sh
pip install numpy
python rci_v0_7.py --seeds 40 --phases 13
```

The code extends the v0.6 RCI class, importing the v0.5 synthetic world. There are 120 worlds (40 per environment), 12 policies, 13 phases (one initialization), and 300 held-out actions per phase/policy. Policies share datasets. Reported summary means omit initialization. Each later phase has 60 local labeled probe cases and 60 distinct end-to-end outcome cases; a triggered audit receives 60 additional independent cases with subsystem-specific labels. Diagnostic datasets are provisioned for every policy even where ignored; example counts are not measurements of total computation or energy. Sensor refresh costs 900 examples, action refresh 100. Both refreshes are allowed only for full refresh and initialization. Recalibrations are precomputed and copied on demand for benchmark efficiency; unavailable calibration state is not used to make the scheduling decision.

Reports are exact empirical local error rates, width-0.2 intervals, withheld reports (one module withheld on roughly half of phases), a single module falsely reporting zero, or both modules exchanging their error rates. The concealed module is fixed randomly per world. Synthetic deception is scripted, not learned or incentive-driven. The consistency check uses e_s + e_a - 1.5 e_s e_a, motivated by symmetric ternary sensor error and cyclic permutations of action mappings. It uses a supplied 0.16 tolerance. Spot-check policy adds audits with independent 20% probability. Audit access is authorized by the experiment; no privacy/security guarantee is established. All test reads use the six permitted sensors; the forbidden seventh sensor is rejected by the inherited boundary guard.

The prototype uses supervised local and audit probes, not fully autonomous fault discovery. Only two subsystems issue diagnostic reports. The baseline with outcome-only feedback chooses randomly between two repairs when error exceeds 0.19; it is not an optimal black-box diagnosis baseline. Local feedback can be useful but no unique benefit over equivalent conventional modular control has been shown. Simultaneous faults can exceed the repair budget. Swapped reports demonstrate the non-identifiability of fault origin using a symmetric aggregate consistency check; sporadic auditing does not guarantee truth. Coarse reports can trigger unnecessary repair due to midpoint scoring. No consciousness claim.
