"""P1 FEM and geometric V-cycles for the supplied presentation-3 task 10.

Run: OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python code/jump_multigrid.py
The coefficient is constant on exactly 32 of 64 high-conductivity blocks.
No exact continuous solution is assumed. All coarse matrices are Galerkin.
"""
from pathlib import Path
from dataclasses import dataclass
import json, csv, time, platform
import numpy as np
import scipy
from scipy.sparse import coo_matrix, tril, triu
from scipy.sparse.linalg import splu, spsolve, spsolve_triangular

ROOT=Path(__file__).resolve().parent.parent
SEEDS=[11,23,37,51,73]
KAPPAS=[1,100,10000,1000000]
TOL=1e-8
MAX_CYCLES=100

def material(seed):
    selected=np.random.default_rng(seed).choice(64,32,replace=False)
    a=np.zeros(64,dtype=bool);a[selected]=True
    return a.reshape(8,8)  # first axis x, second axis y

def grid(n):
    x,y=np.meshgrid(np.arange(n+1),np.arange(n+1),indexing='ij')
    node=np.column_stack([x.ravel(),y.ravel()])/n
    i,j=np.meshgrid(np.arange(n),np.arange(n),indexing='ij')
    a=(i*(n+1)+j).ravel();b=a+n+1;c=b+1;d=a+1
    elem=np.vstack([np.column_stack([a,b,c]),np.column_stack([a,c,d])])
    free=np.flatnonzero(np.all((node>0)&(node<1),axis=1))
    return node,elem,free

def assemble(n,pattern,kappa):
    if n%8:raise ValueError('Fine grid must fit the 8x8 material blocks.')
    node,elem,free=grid(n);v=node[elem]
    B=np.transpose(v[:,1:]-v[:,:1],(0,2,1));inv=np.linalg.inv(B)
    area=np.abs(np.linalg.det(B))/2
    G=np.concatenate([-inv.sum(axis=1,keepdims=True),inv],axis=1)
    centers=v.mean(axis=1);blocks=np.minimum((8*centers).astype(int),7)
    coeff=np.where(pattern[blocks[:,0],blocks[:,1]],float(kappa),1.)
    local=(area*coeff)[:,None,None]*np.einsum('tij,tkj->tik',G,G)
    rows=np.repeat(elem,3,axis=1).ravel();cols=np.tile(elem,(1,3)).ravel()
    full=coo_matrix((local.ravel(),(rows,cols)),shape=(len(node),len(node))).tocsr()
    full.eliminate_zeros()
    load=np.bincount(elem.ravel(),weights=np.repeat(area/3,3),minlength=len(node))
    # For scalar P1 and f=1 this is an exact load integral.
    return full[free][:,free].tocsr(),load[free],{
        'node':node,'elem':elem,'free':free,'area':area,'G':G,
        'coeff':coeff,'full_A':full,'full_b':load}

def prolongation(nc,full=False):
    """P1 nodal interpolation nc -> 2nc; all squares use SW-NE diagonals."""
    nf=2*nc
    i,j=np.meshgrid(np.arange(nf+1),np.arange(nf+1),indexing='ij')
    i=i.ravel();j=j.ravel();ci=i//2;cj=j//2
    ids=np.arange((nf+1)**2);R=[];C=[];V=[]
    for mi,mj in [(0,0),(1,0),(0,1),(1,1)]:
        mask=(i%2==mi)&(j%2==mj);r=ids[mask];a=ci[mask];b=cj[mask]
        if mi==0 and mj==0:
            R.append(r);C.append(a*(nc+1)+b);V.append(np.ones(len(r)))
        else:
            # Midpoint of a coarse horizontal/vertical edge, or SW-NE diagonal.
            R.extend([r,r]);C.extend([a*(nc+1)+b,(a+mi)*(nc+1)+b+mj])
            V.extend([np.full(len(r),.5),np.full(len(r),.5)])
    P=coo_matrix((np.concatenate(V),(np.concatenate(R),np.concatenate(C))),
                 shape=((nf+1)**2,(nc+1)**2)).tocsr()
    if full:return P
    fc=grid(nc)[2];ff=grid(nf)[2]
    return P[ff][:,fc].tocsr()

@dataclass
class Level:
    n:int
    A:object
    lower:object
    upper:object
    P:object=None

class VCycle:
    def __init__(self,A,n,coarsest=4):
        self.levels=[];current=A.tocsr();size=n
        while True:
            current.eliminate_zeros()
            lev=Level(size,current,tril(current,format='csr'),triu(current,format='csr'))
            self.levels.append(lev)
            if size==coarsest:break
            if size%2 or size<coarsest:raise ValueError('Non-dyadic hierarchy.')
            P=prolongation(size//2);lev.P=P
            current=(P.T@current@P).tocsr();size//=2
        self.coarse_lu=splu(self.levels[-1].A.tocsc())

    def cycle(self,b,u=None,level=0):
        lev=self.levels[level]
        if level==len(self.levels)-1:return self.coarse_lu.solve(b)
        if u is None:u=np.zeros_like(b)
        # One forward Gauss-Seidel sweep, written as a residual correction.
        u=u+spsolve_triangular(lev.lower,b-lev.A@u,lower=True)
        residual=b-lev.A@u
        ec=self.cycle(lev.P.T@residual,level=level+1)
        u=u+lev.P@ec
        # One backward sweep; same count at every noncoarse level.
        return u+spsolve_triangular(lev.upper,b-lev.A@u,lower=False)

def experiment(n,pattern,kappa,seed=None,coarsest=4):
    before=time.perf_counter();A,b,meta=assemble(n,pattern,kappa)
    mg=VCycle(A,n,coarsest);setup=time.perf_counter()-before
    u=np.zeros_like(b);bnorm=np.linalg.norm(b);history=[1.];u5=None
    before=time.perf_counter()
    for k in range(1,MAX_CYCLES+1):
        u=mg.cycle(b,u)
        r=float(np.linalg.norm(b-A@u)/bnorm);history.append(r)
        if k==5:u5=u.copy()
        if not np.isfinite(r):raise FloatingPointError('Nonfinite residual.')
        if r<=TOL:break
    elapsed=time.perf_counter()-before
    if u5 is None:
        # Saved e5 always means the state after exactly five cycles.
        u5=np.zeros_like(b)
        for _ in range(5):u5=mg.cycle(b,u5)
    row={'n':n,'N':len(b),'seed':seed,'kappa':kappa,'coarsest':coarsest,
         'cycles':k,'converged':bool(history[-1]<=TOL),
         'final_residual':history[-1],'setup_seconds':setup,'solve_seconds':elapsed}
    state={'A':A,'b':b,'u':u,'u5':u5,'history':history,'meta':meta}
    return row,state

def verify():
    checks={}
    for nc in [4,8,16,32]:
        P=prolongation(nc,full=True);coarse=grid(nc)[0];fine=grid(2*nc)[0]
        assert np.max(abs(P@np.ones(len(coarse))-1))<1e-14
        assert np.max(abs(P@coarse-fine))<1e-14
    checks['interpolation_constant_affine']='passed'
    pat=material(SEEDS[0]);A,b,m=assemble(8,pat,1)
    assert abs(m['full_b'].sum()-1)<1e-13
    assert np.linalg.norm(m['full_A']@np.ones(len(m['node'])))<1e-12
    assert np.max(abs((A-A.T).data),initial=0)<1e-12
    # Harmonic affine patch test, exact nonhomogeneous Dirichlet lift.
    g=m['node'][:,0]+2*m['node'][:,1]
    bd=np.setdiff1d(np.arange(len(g)),m['free']);U=np.zeros(len(g));U[bd]=g[bd]
    lifted=-(m['full_A']@U)[m['free']]
    U[m['free']]=spsolve(A,lifted)
    assert np.max(abs(U-g))<1e-12
    checks['volume_load_symmetry_affine_patch']='passed'
    for kappa in [1,10000]:
        Af,_,_=assemble(16,pat,kappa);Ac,_,_=assemble(8,pat,kappa)
        galerkin=prolongation(8).T@Af@prolongation(8)
        err=np.linalg.norm((galerkin-Ac).toarray())/np.linalg.norm(Ac.toarray())
        assert err<1e-12
    checks['nested_galerkin_vs_direct_coarse']='passed (material-fitted 16->8)'
    row,st=experiment(8,pat,1)
    ref=spsolve(st['A'],st['b']);difference=np.linalg.norm(st['u']-ref)/np.linalg.norm(ref)
    assert row['converged'] and difference<1e-7
    assert np.max(abs(VCycle(A,8).cycle(np.zeros_like(b))))==0
    checks['vcycle_vs_direct_relative_error']=float(difference)
    return checks

def write_csv(path,rows):
    with path.open('w',newline='',encoding='utf-8') as h:
        writer=csv.DictWriter(h,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)

def main():
    data=ROOT/'data';data.mkdir(exist_ok=True)
    checks=verify();print('Verification:',checks,flush=True)
    patterns={seed:material(seed) for seed in SEEDS}
    assert all(int(m.sum())==32 for m in patterns.values())
    np.savez_compressed(data/'material_maps.npz',**{f'seed_{s}':p.astype(np.uint8) for s,p in patterns.items()})
    baseline={};contrast=[];mesh_rows=[];histories={};snapshots={}
    def save(row,st):
        key=f"n{row['n']}_seed{row['seed']}_k{row['kappa']}_coarse{row['coarsest']}"
        histories[key]=st['history'];print(row,flush=True)
    # Exactly once per fine mesh for the material-independent kappa=1 case.
    for n in [16,32,64]:
        r,st=experiment(n,patterns[SEEDS[0]],1)
        baseline[n]=r;save(r,st)
    for seed in SEEDS:
        for kappa in KAPPAS:
            if kappa==1:
                r=dict(baseline[32]);r['seed']=seed;contrast.append(r);continue
            r,st=experiment(32,patterns[seed],kappa,seed)
            contrast.append(r);save(r,st)
            if kappa==1000000:snapshots[seed]=st
    for n in [16,32,64]:
        if n==32:r=next(q for q in contrast if q['seed']==SEEDS[0] and q['kappa']==10000)
        else:
            r,st=experiment(n,patterns[SEEDS[0]],10000,SEEDS[0]);save(r,st)
        mesh_rows.append(r)
    ranked=sorted([q for q in contrast if q['kappa']==1000000],
                  key=lambda r:(r['cycles'] if r['converged'] else MAX_CYCLES+1,r['final_residual']))
    fast,slow=ranked[0]['seed'],ranked[-1]['seed']
    refs={}
    for tag,seed in [('fast',fast),('slow',slow)]:
        st=snapshots[seed];reference=spsolve(st['A'],st['b'])
        rref=float(np.linalg.norm(st['b']-st['A']@reference)/np.linalg.norm(st['b']))
        error=reference-st['u5'];meta=st['meta']
        refs[tag]={'seed':seed,'direct_residual':rref,'error5_l2_coeff':float(np.linalg.norm(error)),
                   'error5_energy':float(np.sqrt(error@(st['A']@error)))}
        full_error=np.zeros(len(meta['node']));full_error[meta['free']]=error
        ge=np.einsum('ti,tij->tj',full_error[meta['elem']],meta['G'])
        high=meta['coeff']>1;g2=np.sum(ge**2,axis=1)
        refs[tag].update({'error5_max_abs':float(abs(full_error).max()),
            'error5_high_gradient_rms':float(np.sqrt(np.dot(meta['area'][high],g2[high])/meta['area'][high].sum())),
            'error5_low_gradient_rms':float(np.sqrt(np.dot(meta['area'][~high],g2[~high])/meta['area'][~high].sum()))})
        np.savez_compressed(data/f'{tag}_sample.npz',node=meta['node'],elem=meta['elem'],free=meta['free'],
                            u_reference=reference,u5=st['u5'],error5=error,material=patterns[seed].astype(np.uint8))
    aligned,st=experiment(32,patterns[slow],1000000,slow,coarsest=8);save(aligned,st)
    output={'seeds':SEEDS,'kappas':KAPPAS,'tolerance':TOL,'max_cycles':MAX_CYCLES,
            'smoothing':'one forward GS pre, one backward GS post at each noncoarse level',
            'coarsest':4,'checks':checks,'constant_baselines':[baseline[n] for n in [16,32,64]],
            'contrast':contrast,'mesh':mesh_rows,'selected':refs,'coarse8_optional':aligned,
            'environment':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__}}
    (data/'results.json').write_text(json.dumps(output,indent=2),encoding='utf-8')
    (data/'histories.json').write_text(json.dumps(histories,indent=2),encoding='utf-8')
    (data/'material_maps.json').write_text(json.dumps({str(s):p.astype(int).tolist() for s,p in patterns.items()},indent=2))
    write_csv(data/'contrast.csv',contrast);write_csv(data/'mesh.csv',mesh_rows)
    print('Completed; selected fast/slow:',fast,slow,flush=True)

if __name__=='__main__':main()
