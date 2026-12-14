"""Follow-up: vary intercell coupling, then test a fresh seed at J=3.
Requires resonant_associative_memory.py in the same directory.
"""
import resonant_associative_memory as m
import csv
rows=[]
for J in [0.5,1.,3.,5.,8.,12.]:
    m.J=J
    r=m.run(1213,3,.5,'learned');r['J']=J;rows.append(r);print(r,flush=True)
m.J=3.
for seed in [4321]:
    for load in [1,3,5]:
        for kind in ['learned','shuffled','zero']:
            r=m.run(seed,load,.5,kind);r['J']=m.J;rows.append(r);print(r,flush=True)
with open(m.P/'resonant_associative_followup.csv','w') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
