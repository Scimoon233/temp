"""Generate vector PDF figures from the recorded experiments; no solver rerun."""
from pathlib import Path
import json,os
os.environ.setdefault('MPLCONFIGDIR',str(Path(__file__).resolve().parent.parent/'.plot-cache'))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
from matplotlib.colors import ListedColormap,BoundaryNorm
from matplotlib.font_manager import fontManager,FontProperties
ROOT=Path(__file__).resolve().parent.parent
S=json.loads((ROOT/'data/results.json').read_text())
H=json.loads((ROOT/'data/histories.json').read_text())
MAPS=np.load(ROOT/'data/material_maps.npz')
OUT=ROOT/'figures';OUT.mkdir(exist_ok=True)
font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
if Path(font).exists():
    fontManager.addfont(font)
    plt.rcParams['font.family']=FontProperties(fname=font).get_name()
plt.rcParams.update({'font.size':11,'axes.unicode_minus':False,'savefig.dpi':190,
                     'axes.spines.top':False,'axes.spines.right':False})
COLORS=['#CE6B39','#397C98','#3C8B66','#7F68A3','#AD8A2C']
def finish(fig,name):
    fig.savefig(OUT/(name+'.pdf'),bbox_inches='tight')
    fig.savefig(OUT/(name+'.png'),bbox_inches='tight',dpi=190)
    plt.close(fig)
def history(n,seed,kappa,coarse=4):
    return H[f'n{n}_seed{seed}_k{kappa}_coarse{coarse}']
def materials(ax,seed,coarse=True):
    image=MAPS[f'seed_{seed}']
    ax.imshow(image.T,origin='lower',extent=[0,1,0,1],cmap=ListedColormap(['#EFF3F5','#007F82']),vmin=0,vmax=1,interpolation='nearest')
    for x in np.linspace(0,1,9):
        ax.axvline(x,color='white',lw=.5);ax.axhline(x,color='white',lw=.5)
    if coarse:
        x,y=np.meshgrid(np.linspace(0,1,5),np.linspace(0,1,5));ax.scatter(x,y,c='#152D45',s=9,zorder=5)
    ax.set_xticks([0,.5,1]);ax.set_yticks([0,.5,1]);ax.set_aspect('equal')
    ax.set_title(f'seed = {seed}',fontsize=12)
def main():
    for seed in S['seeds']:
        fig,ax=plt.subplots(figsize=(4.3,4.3))
        materials(ax,seed)
        ax.set_xlabel('x');ax.set_ylabel('y')
        fig.text(.5,.015,'青色：高导；浅灰：低导；点：最粗层节点',ha='center',fontsize=9)
        finish(fig,f'material_seed_{seed}')
    fig,axs=plt.subplots(1,5,figsize=(12.6,2.7),layout='constrained')
    for ax,seed in zip(axs,S['seeds']):materials(ax,seed)
    finish(fig,'five_materials')
    fig,ax=plt.subplots(figsize=(8.4,4.0))
    for row,c in zip(S['constant_baselines'],['#697D89','#007F82','#CE6B39']):
        y=history(row['n'],None,1);ax.semilogy(range(len(y)),y,'o-',ms=3,color=c,label=f"n={row['n']}, N={row['N']}")
    ax.axhline(1e-8,color='#8796A1',ls='--',lw=1)
    ax.set_xlabel('V 循环次数');ax.set_ylabel('相对残量');ax.legend(frameon=False);ax.grid(alpha=.18,which='both')
    finish(fig,'constant_baseline')
    fig,ax=plt.subplots(figsize=(8.5,3.9))
    for seed,color in zip(S['seeds'],COLORS):
        rows=[r for r in S['contrast'] if r['seed']==seed]
        ax.plot(range(4),[r['cycles'] for r in rows],color=color,lw=1.8,label=str(seed),marker='o',ms=4)
        for i,r in enumerate(rows):
            if not r['converged']:ax.plot(i,r['cycles'],marker='x',ms=10,mew=2,color=color)
    ax.set_xticks(range(4),['1',r'$10^2$',r'$10^4$',r'$10^6$']);ax.set_ylim(0,108)
    ax.set_xlabel('对比度 κ');ax.set_ylabel('V 循环次数（×：到 100 步仍未达标）')
    ax.legend(title='随机种子',ncol=5,frameon=False,loc='lower center',bbox_to_anchor=(.5,1.01));ax.grid(alpha=.18)
    finish(fig,'contrast_cycles')
    fig,ax=plt.subplots(figsize=(8.3,4.1))
    for r,color in zip(S['mesh'],['#397C98','#007F82','#CE6B39']):
        y=history(r['n'],r['seed'],r['kappa'])
        ax.semilogy(range(len(y)),y,color=color,lw=2,label=f"n={r['n']}, N={r['N']}; R100={y[-1]:.3f}")
    ax.axhline(1e-8,color='#8796A1',ls='--',lw=1);ax.set_xlabel('V 循环次数');ax.set_ylabel('相对残量')
    ax.set_ylim(1e-9,3);ax.legend(frameon=False,loc='lower left');ax.grid(alpha=.18,which='both')
    finish(fig,'mesh_dependence')
    fast=S['selected']['fast']['seed'];slow=S['selected']['slow']['seed']
    fig,axs=plt.subplots(1,3,figsize=(12.2,3.8),gridspec_kw={'width_ratios':[1,1,1.7]},layout='constrained')
    materials(axs[0],fast);materials(axs[1],slow)
    for seed,color,label in [(fast,COLORS[S['seeds'].index(fast)],'较快'),(slow,COLORS[S['seeds'].index(slow)],'较慢')]:
        y=history(32,seed,1000000);axs[2].semilogy(range(len(y)),y,lw=2,color=color,label=f'{label}：seed={seed}')
    axs[2].axhline(1e-8,color='#8796A1',ls='--',lw=1);axs[2].set_xlabel('V 循环次数');axs[2].set_ylabel('相对残量');axs[2].legend(frameon=False);axs[2].grid(alpha=.18,which='both')
    finish(fig,'fast_slow')
    samples={tag:np.load(ROOT/f'data/{tag}_sample.npz') for tag in ['fast','slow']}
    vmax=max(abs(z['error5']).max() for z in samples.values())
    for normalized,name in [(False,'error5_absolute'),(True,'error5_normalized')]:
        fig,axs=plt.subplots(1,2,figsize=(9,4),layout='constrained')
        for ax,(tag,z) in zip(axs,samples.items()):
            error=np.zeros(len(z['node']));error[z['free']]=z['error5'];maximum=abs(error).max()
            if normalized:error/=maximum
            limit=1 if normalized else vmax
            tri=mtri.Triangulation(z['node'][:,0],z['node'][:,1],z['elem'])
            im=ax.tripcolor(tri,error,shading='gouraud',cmap='RdBu_r',vmin=-limit,vmax=limit,rasterized=True)
            pattern=z['material'];xs=np.linspace(0,1,9)
            # Draw only coefficient interfaces, not an unrelated smooth contour.
            for i in range(1,8):
                for j in range(8):
                    if pattern[i-1,j]!=pattern[i,j]:ax.plot([xs[i],xs[i]],[xs[j],xs[j+1]],color='#333333',lw=.7)
                    if pattern[j,i-1]!=pattern[j,i]:ax.plot([xs[j],xs[j+1]],[xs[i],xs[i]],color='#333333',lw=.7)
            qx,qy=np.meshgrid(np.linspace(0,1,5),np.linspace(0,1,5));ax.scatter(qx,qy,c='#152D45',s=11)
            ax.set_aspect('equal');ax.set_xticks([0,.5,1]);ax.set_yticks([0,.5,1]);ax.set_xlabel('x');ax.set_ylabel('y')
            seed=S['selected'][tag]['seed'];ax.set_title(f"seed={seed}; max|e5|={maximum:.2e}")
        fig.colorbar(im,ax=axs,shrink=.82,format='%.1e' if not normalized else '%.1f')
        finish(fig,name)
    fig,ax=plt.subplots(figsize=(8.4,4.1))
    for coarse,color in [(4,'#CE6B39'),(8,'#007F82')]:
        y=history(32,slow,1000000,coarse)
        ax.semilogy(range(len(y)),y,lw=2,color=color,label=f'最粗每边 {coarse} 等分；内部未知量 {(coarse-1)**2}')
    ax.axhline(1e-8,color='#8796A1',ls='--',lw=1);ax.set_xlabel('V 循环次数');ax.set_ylabel('相对残量')
    ax.legend(frameon=False);ax.grid(alpha=.18,which='both')
    finish(fig,'coarse_alignment')
    # A single material map with both the material and coarse scales marked.
    fig,ax=plt.subplots(figsize=(4.5,4.2));materials(ax,slow)
    for x in np.linspace(0,1,5):ax.axvline(x,color='#D9843A',lw=1.2,ls='--');ax.axhline(x,color='#D9843A',lw=1.2,ls='--')
    ax.set_xlabel('材料块边长 1/8；橙虚线为最粗网格尺度 1/4')
    finish(fig,'material_coarse_grid')
    print('Generated',len(list(OUT.glob('*.pdf'))),'PDF figures.')

if __name__=='__main__':main()
