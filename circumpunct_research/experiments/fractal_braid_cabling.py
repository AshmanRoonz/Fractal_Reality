"""Exact integer crossing counts for recursive 3-strand braid cabling.
No physical dynamics or spatial emergence is simulated."""
import numpy as np

def cable(word, m):
    out=[]
    for g in word:
        start=(abs(g)-1)*m
        sign=1 if g>0 else -1
        for j in range(m):
            out.extend(sign*k for k in range(start+m+j,start+j,-1))
    return out

def crossing(n, word):
    order=list(range(n)); C=np.zeros((n,n),dtype=np.int64)
    for g in word:
        p=abs(g)-1; a,b=order[p:p+2]
        C[a,b]+=1 if g>0 else -1; C[b,a]=C[a,b]
        order[p],order[p+1]=b,a
    assert order==list(range(n)), 'not a pure braid'
    assert np.all(C%2==0)
    return C//2

def block_mean(L,m):
    n=len(L)//m
    M=L.reshape(n,m,n,m).sum(axis=(1,3))
    np.fill_diagonal(M,0)
    assert np.all(M%(m*m)==0)
    return M//(m*m)

def internal(n,m,seed):
    rng=np.random.default_rng(seed); out=[]
    for start in range(0,n,m):
        for _ in range(4):
            g=int(rng.integers(1,m))*int(rng.choice([-1,1]));out += [start+abs(g) if g>0 else -(start+abs(g))]*2
    return out

def matrix(word):
    A={1:np.array([[1,1],[0,1]],dtype=object),-1:np.array([[1,-1],[0,1]],dtype=object),2:np.array([[1,0],[-1,1]],dtype=object),-2:np.array([[1,0],[1,1]],dtype=object)}
    M=np.eye(2,dtype=object)
    for g in word:M=M@A[g]
    return M

if __name__=='__main__':
    base=[1,1,-2,-2]
    L=crossing(3,base)
    print('outer linking matrix:',L.tolist())
    for seed in range(100):
        w9=cable(base,3)+internal(9,3,seed)
        w27=cable(w9,3)+internal(27,3,seed+100)
        L9=crossing(9,w9); L27=crossing(27,w27)
        assert np.array_equal(block_mean(L9,3),L)
        assert np.array_equal(block_mean(L27,3),L9)
    print('100/100 nested trials exact at both reductions; word lengths:',len(base),len(w9),len(w27))
    comm=[1,1,2,2,-1,-1,-2,-2]
    print('commutator linking:',crossing(3,comm).tolist(),'representation:',matrix(comm).tolist())
    assert not np.array_equal(matrix(comm),np.eye(2))
