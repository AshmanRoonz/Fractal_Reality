from fractal_emergent_wholes import run
import csv,pandas as pd
from pathlib import Path
rows=[]
for memory,beta in [(0.,30.),(.9,30.),(.98,30.)]:
    for seed in range(6):
        for rule in ['coherence','shuffled']:
            rows.append(run(seed,rule,beta=beta,memory=memory))
with Path(__file__).with_suffix('.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
print(pd.DataFrame(rows).groupby(['memory','rule']).mean(numeric_only=True).to_string())
