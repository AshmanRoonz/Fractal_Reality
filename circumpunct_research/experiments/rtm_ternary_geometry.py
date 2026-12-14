"""RTM toy model: oriented cubical cells, exact integer boundary checks.
Run with Python 3; optional SymPy for rational homology ranks.
Ternary face labels: -1 lower endpoint, 0 free interval, +1 upper endpoint.
These are not the arithmetic digit values used for carries.
"""
from itertools import product
from collections import Counter
from math import comb
import sympy as sp

def boundary(cell):
    result = {}
    preceding = 0
    for i, x in enumerate(cell):
        if x == 0:
            for s in (-1, 1):
                face = cell[:i] + (s,) + cell[i+1:]
                result[face] = s * (-1)**preceding
            preceding += 1
    return result

def apply_boundary(chain):
    out = Counter()
    for cell, coeff in chain.items():
        for face, sign in boundary(cell).items():
            out[face] += coeff * sign
    return {x: a for x, a in out.items() if a}

for n in range(1, 7):
    cells = list(product((-1, 0, 1), repeat=n))
    counts = [sum(c.count(0)==k for c in cells) for k in range(n+1)]
    assert counts == [comb(n,k)*2**(n-k) for k in range(n+1)]
    assert all(not apply_boundary(boundary(c)) for c in cells)
    print(f'd={n}: counts={counts}; cells={len(cells)}; boundary squared = 0')
    if n <= 4:
        groups = [[c for c in cells if c.count(0)==k] for k in range(n+1)]
        ranks=[0]
        for k in range(1,n+1):
            index={c:i for i,c in enumerate(groups[k-1])}
            matrix=sp.zeros(len(groups[k-1]),len(groups[k]))
            for j,c in enumerate(groups[k]):
                for f,s in boundary(c).items(): matrix[index[f],j]=s
            ranks.append(matrix.rank())
        ranks.append(0)
        print('  rational Betti numbers:',[len(groups[k])-ranks[k]-ranks[k+1] for k in range(n+1)])

# Aggregate unit n-cubes, represented by doubled coordinate midpoint labels.
# Odd coordinate = interval, even = endpoint. Orientation uses same sign rule.
def grid_boundary(cell):
    result={}
    preceding=0
    for i,x in enumerate(cell):
        if x%2:
            for s in (-1,1):
                face=cell[:i]+(x+s,)+cell[i+1:]
                result[face]=s*(-1)**preceding
            preceding+=1
    return result

for n in range(1,5):
    side=3
    cubes=list(product(range(1,2*side,2),repeat=n))
    out=Counter()
    for cube in cubes: out.update(grid_boundary(cube))
    external={c:s for c,s in out.items() if s}
    assert len(external)==2*n*side**(n-1)
    assert all(abs(s)==1 for s in external.values())
    second=Counter()
    for face,s in external.items():
        for f,t in grid_boundary(face).items(): second[f]+=s*t
    assert all(s==0 for s in second.values())
    total=2*n*len(cubes)
    print(f'3^{n} grid: cubes={len(cubes)}, face contributions={total}, external faces={len(external)}, internal pairs={(total-len(external))//2}')
