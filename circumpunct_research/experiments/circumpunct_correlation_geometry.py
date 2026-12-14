import numpy as np
from scipy.linalg import eigh
from scipy.spatial.distance import pdist, squareform
from scipy.sparse.csgraph import shortest_path, connected_components
from itertools import product

# hbar=1. H=(p^T p+x^T V x)/2; V=m^2 I+L.
# Ground state covariances X=V^-1/2/2, P=V^1/2/2.
def entropy(nu):
    n=np.maximum(np.asarray(nu)-.5,0.)
    return (n+1)*np.log1p(n)-n*np.log(np.maximum(n,1e-300))

def ground(A,m):
    V=m*m*np.eye(len(A))+np.diag(A.sum(1))-A
    w,U=eigh(V)
    X=(U*(.5/np.sqrt(w)))@U.T
    P=(U*(.5*np.sqrt(w)))@U.T
    s=entropy(np.sqrt(np.diag(X)*np.diag(P)))
    I=np.zeros_like(A,dtype=float)
    for i in range(len(A)):
        for j in range(i):
            ids=np.ix_([i,j],[i,j]); xx=X[ids]; pp=P[ids]
            ev=np.linalg.eigvals(xx@pp).real
            I[i,j]=I[j,i]=s[i]+s[j]-entropy(np.sqrt(ev)).sum()
    return I,w,U

def grid(d,n):
    x=np.array(list(product(range(n),repeat=d)))
    A=(squareform(pdist(x,metric='cityblock'))==1).astype(float)
    ix=np.random.default_rng(42+d).permutation(len(A))
    return A[ix][:,ix],x[ix]

def infer(I):
    # Unsupervised largest ratio among positive pairwise MI values.
    # Limit to upper half of ranked values to avoid numerical noise in tiny tails.
    n=len(I); ii,jj=np.triu_indices(n,1); vals=I[ii,jj]
    order=np.argsort(vals)[::-1]; sv=vals[order]; end=max(1,len(sv)//2)
    r=sv[:end]/np.maximum(sv[1:end+1],1e-300)
    cut=np.argmax(r)+1
    R=np.zeros_like(I); R[ii[order[:cut]],jj[order[:cut]]]=1
    return R+R.T,cut, r[cut-1]

def compare(A,R):
    tp=np.sum(A*R)/2; a=A.sum()/2; r=R.sum()/2
    return tp/a,tp/r if r else 0

def dim(R):
    w,U=eigh(np.diag(R.sum(1))-R)
    if np.sum(w<1e-9)!=1: return 0,None
    k=np.count_nonzero(np.isclose(w,w[1],rtol=1e-7,atol=1e-9))
    return k,U[:,1:1+k]

def embedding_error(R,x):
    k,U=dim(R)
    if k!=x.shape[1]: return np.nan
    # Low Laplacian eigenspace of a Cartesian grid gives cos coordinates.
    # Align via orthogonal Procrustes for scoring ONLY, not inferring dimensions.
    n=len(np.unique(x[:,0])); target=np.cos(np.pi*(x+.5)/n)
    tar=target/np.linalg.norm(target,axis=0)
    a,_,b=np.linalg.svd(U.T@tar); y=U@a@b
    return np.max(np.abs(y-tar))

def response(w,U,t):
    # i[x_i(t),p_j(0)]= -cos(sqrt(V)t)_ij; sign irrelevant here.
    return (U*np.cos(np.sqrt(w)*t))@U.T

if __name__=='__main__':
    for d in [1,2,3]:
        A,x=grid(d,5)
        for m in [.5,1,2]:
            I,w,U=ground(A,m); R,cut,gap=infer(I); rec,prec=compare(A,R)
            ei=I[A>0]; ni=I[(A==0)&(~np.eye(len(A),dtype=bool))]
            print(f'd={d} m={m} n={len(A)} edges={A.sum()/2:.0f} inferred={cut} recall={rec:.6f} precision={prec:.6f} dim={dim(R)[0]} min_edge/max_nonedge={ei.min()/ni.max():.6f} gap={gap:.6f} embedding_err={embedding_error(R,x):.3g}')
        t=.05; C=response(w,U,t); off=~np.eye(len(A),dtype=bool)
        estimate=2*C/t**2; print('  response edge error',np.max(np.abs(estimate[A>0]-1)),'nonedge max',np.max(np.abs(estimate[(A==0)&off])))
    # Negative controls: same pair MI of GHZ and fully classical correlated mixture, and different dynamics with same ground state.
    # A GHZ state on n>=3 qubits has S_i=S_ij=ln2; same for the diagonal mixture.
    print('GHZ and mixture pair MI:',np.log(2),'for every pair; no adjacency distinguished')
    A,x=grid(2,5); I,w,U=ground(A,1); t=.2
    print('same ground-state MI under H -> 2H, max response difference:',np.max(np.abs(response(w,U,t)-response(w,U,2*t))))
    # Stronger counterexample: number conserving oscillator networks share the vacuum.
    # H = sum_ij a_i^dagger W_ij a_j, W=I+L >0; vacuum is unique ground state.
    A,_=grid(1,5); B=np.ones((5,5))-np.eye(5)
    def single_particle(A,t):
        W=np.eye(len(A))+np.diag(A.sum(1))-A
        w,U=eigh(W)
        return (U*np.exp(-1j*w*t))@U.T
    print('vacuum pair MI both graphs: 0; chain and complete graph max transition amplitude difference:',np.max(np.abs(single_particle(A,.2)-single_particle(B,.2))))
    # Verify leading short-time response detects graph-distance exponent.
    A,_=grid(1,5); I,w,U=ground(A,1)
    D=shortest_path(np.ascontiguousarray(A),directed=False,unweighted=True)
    for r in range(1,5):
        # exact coefficient of t^(2r) in cos(sqrt(V)t), off-diagonal
        import math
        V=np.eye(len(A))+np.diag(A.sum(1))-A
        c=(-1)**r*np.linalg.matrix_power(V,r)/math.factorial(2*r)
        mask=D==r
        print('graph distance',r,'leading coefficient',c[mask].min(),'earlier coefficients zero',all(np.all(np.linalg.matrix_power(V,k)[mask]==0) for k in range(r)))
