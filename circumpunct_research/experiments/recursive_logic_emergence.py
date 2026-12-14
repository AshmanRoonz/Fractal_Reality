from itertools import combinations_with_replacement

MASK=255
# Truth-table bit i is the output for (a,b,c) = binary i.
inputs={sum(((i>>j)&1)<<i for i in range(8)):('abc'[2-j],) for j in (2,1,0)}
nand=lambda a,b: MASK^(a&b)
witness=dict(inputs)
levels=[(0,len(witness))]
depth=0
while len(witness)<256:
    depth+=1
    new=dict(witness)
    for a,b in combinations_with_replacement(witness,2):
        new.setdefault(nand(a,b),('N',witness[a],witness[b]))
    assert len(new)>len(witness)
    witness=new
    levels.append((depth,len(witness)))
# Minimum NAND count for a formula tree (not a DAG with shared gates).
cost={k:0 for k in inputs}; expr=dict(inputs)
while True:
    old=dict(cost); oldexpr=dict(expr)
    for a,b in combinations_with_replacement(old,2):
        f=nand(a,b); c=old[a]+old[b]+1
        if c<cost.get(f,float('inf')):
            cost[f]=c; expr[f]=('N',oldexpr[a],oldexpr[b])
    if old==cost: break
assert len(cost)==256

def evaluate(e,i):
    if e[0]!='N': return (i>>(2-'abc'.index(e[0])))&1
    return 1-(evaluate(e[1],i)&evaluate(e[2],i))
def gates(e): return 0 if e[0]!='N' else 1+gates(e[1])+gates(e[2])
def height(e): return 0 if e[0]!='N' else 1+max(height(e[1]),height(e[2]))
def mask(fn): return sum(fn((i>>2)&1,(i>>1)&1,i&1)<<i for i in range(8))
for f,e in expr.items():
    assert gates(e)==cost[f]
    assert all(evaluate(e,i)==((f>>i)&1) for i in range(8))
for f,e in witness.items(): assert all(evaluate(e,i)==((f>>i)&1) for i in range(8))
print('depth / functions',levels)
for name,fn in [('majority',lambda a,b,c:int(a+b+c>=2)),('parity',lambda a,b,c:a^b^c),('multiplexer',lambda a,b,c:b if a else c),('AND3',lambda a,b,c:a&b&c),('OR3',lambda a,b,c:a|b|c)]:
    f=mask(fn); print(name, 'mask',f,'min depth',height(witness[f]),'min formula NANDs',cost[f])
print('max min formula gate count',max(cost.values()))
print('verified',len(expr)*8+len(witness)*8,'truth-table entries across two witness libraries')
