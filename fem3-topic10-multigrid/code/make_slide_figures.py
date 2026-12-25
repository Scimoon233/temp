"""Presentation-sized figures from saved data; never reruns the solver.

The originals from make_figures.py remain available for detailed inspection.
"""
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
from matplotlib.colors import ListedColormap
from matplotlib.ticker import FuncFormatter, NullLocator
from make_figures import ROOT, S, MAPS, history, finish

NAVY='#152D45';TEAL='#007F82';ORANGE='#CE6B39';MUTED='#63788A'
plt.rcParams.update({'font.size':13,'axes.labelsize':14,'axes.titlesize':15,
    'xtick.labelsize':12,'ytick.labelsize':12,'legend.fontsize':12,
    'axes.labelcolor':NAVY,'text.color':NAVY,'xtick.color':MUTED,'ytick.color':MUTED,
    'axes.edgecolor':'#AAB8C3','grid.color':'#D8E0E6','lines.linewidth':2.5})

def tile(ax,seed,points=False,title=True):
    p=MAPS[f'seed_{seed}']
    ax.imshow(p.T,origin='lower',extent=[0,1,0,1],
        cmap=ListedColormap(['#EDF2F5',TEAL]),vmin=0,vmax=1,interpolation='nearest')
    for v in np.linspace(0,1,9):
        ax.axvline(v,color='white',lw=.6);ax.axhline(v,color='white',lw=.6)
    if points:
        x,y=np.meshgrid(np.linspace(0,1,5),np.linspace(0,1,5))
        ax.scatter(x,y,c=NAVY,s=13,zorder=5,clip_on=False)
    ax.set_aspect('equal');ax.set_xticks([]);ax.set_yticks([])
    for sp in ax.spines.values():sp.set_visible(False)
    if title:ax.set_title(f'{seed}',pad=9,color=NAVY,fontweight='bold')

def residual_axes(ax,xmax=100):
    ax.set_yscale('log');ax.set_ylim(1.4e-9,2);ax.set_xlim(0,xmax)
    ax.set_yticks([1,1e-2,1e-4,1e-6,1e-8]);ax.yaxis.set_minor_locator(NullLocator())
    ax.grid(axis='y',alpha=.65,lw=.8);ax.set_axisbelow(True)
    ax.axhline(1e-8,color=MUTED,lw=1.2,ls=(0,(4,3)))
    ax.set_xlabel('V 循环次数');ax.set_ylabel('相对残量')

def main():
    fast=S['selected']['fast']['seed'];slow=S['selected']['slow']['seed']
    fig,axs=plt.subplots(1,2,figsize=(4.3,2.25),layout='constrained')
    tile(axs[0],fast);tile(axs[1],slow)
    finish(fig,'slide_title_materials')

    fig,axs=plt.subplots(1,5,figsize=(8.0,2.0),layout='constrained')
    for ax,seed in zip(axs,S['seeds']):tile(ax,seed,True)
    finish(fig,'slide_five_materials')

    fig,ax=plt.subplots(figsize=(3.5,3.5),layout='constrained');tile(ax,slow,True,False)
    for v in np.linspace(0,1,5):
        ax.axvline(v,color=ORANGE,lw=1.5,ls=(0,(4,3)))
        ax.axhline(v,color=ORANGE,lw=1.5,ls=(0,(4,3)))
    # The coarse squares are triangulated too, with the same SW-NE diagonals.
    for i in range(4):
        for j in range(4):
            ax.plot([i/4,(i+1)/4],[j/4,(j+1)/4],color=ORANGE,lw=.8,alpha=.7)
    finish(fig,'slide_material_coarse')

    fig,ax=plt.subplots(figsize=(5.3,2.85),layout='constrained')
    for row,c,ls in zip(S['constant_baselines'],[MUTED,TEAL,ORANGE],['--','-','-.']):
        y=history(row['n'],None,1)
        ax.plot(range(len(y)),y,ls=ls,color=c,marker='o',ms=3,label=f"n = {row['n']}")
    residual_axes(ax,16);ax.set_xticks([0,4,8,12,16])
    ax.legend(frameon=False,loc='upper right',ncol=1)
    finish(fig,'slide_constant')

    fig,axs=plt.subplots(1,2,figsize=(4.0,2.15),layout='constrained')
    tile(axs[0],fast,True);tile(axs[1],slow,True)
    finish(fig,'slide_fast_slow_maps')
    fig,ax=plt.subplots(figsize=(4.7,2.65),layout='constrained')
    fast_cycles=next(r['cycles'] for r in S['contrast'] if r['seed']==fast and r['kappa']==1000000)
    for seed,color,label,ls in [(fast,TEAL,f'种子 {fast} · {fast_cycles} 步','-'),
                                (slow,ORANGE,f'种子 {slow} · 未达标','--')]:
        y=history(32,seed,1000000)
        ax.plot(range(len(y)),y,color=color,label=label,ls=ls)
    residual_axes(ax);ax.set_xticks([0,25,50,75,100]);ax.legend(frameon=False,loc='center right')
    finish(fig,'slide_fast_slow_residual')

    samples={tag:np.load(ROOT/f'data/{tag}_sample.npz') for tag in ['fast','slow']}
    vmax=max(abs(z['error5']).max() for z in samples.values())
    fig,axs=plt.subplots(1,2,figsize=(7.4,3.05),layout='constrained')
    for ax,(tag,z) in zip(axs,samples.items()):
        e=np.zeros(len(z['node']));e[z['free']]=z['error5']
        tri=mtri.Triangulation(z['node'][:,0],z['node'][:,1],z['elem'])
        im=ax.tripcolor(tri,e,shading='gouraud',cmap='RdBu_r',vmin=-vmax,vmax=vmax,rasterized=True)
        p=z['material'];xx=np.linspace(0,1,9)
        for i in range(1,8):
            for j in range(8):
                if p[i-1,j]!=p[i,j]:ax.plot([xx[i]]*2,[xx[j],xx[j+1]],color='#525F69',lw=.6)
                if p[j,i-1]!=p[j,i]:ax.plot([xx[j],xx[j+1]],[xx[i]]*2,color='#525F69',lw=.6)
        x,y=np.meshgrid(np.linspace(0,1,5),np.linspace(0,1,5))
        ax.scatter(x,y,color=NAVY,s=13,zorder=5,clip_on=False)
        ax.set_aspect('equal');ax.set_xticks([0,.5,1]);ax.set_yticks([0,.5,1])
        ax.set_title(('较快' if tag=='fast' else '较慢')+f" · 种子 {S['selected'][tag]['seed']}",pad=8)
        for sp in ax.spines.values():sp.set_visible(False)
    cb=fig.colorbar(im,ax=axs,shrink=.87,pad=.03,ticks=[-.015,0,.015])
    cb.set_label(r'$e_5$',labelpad=8);cb.ax.tick_params(labelsize=11)
    finish(fig,'slide_error5')

    # A real nodal cross-section: y=9/16 is on the n=32 grid.
    z=samples['slow'];e=np.zeros(len(z['node']));e[z['free']]=z['error5']
    mask=np.isclose(z['node'][:,1],9/16);x=z['node'][mask,0];y=e[mask]
    order=np.argsort(x);x=x[order];y=y[order]
    assert len(x)==33
    fig,ax=plt.subplots(figsize=(4.7,2.30),layout='constrained')
    for i in range(8):
        if z['material'][i,4]:ax.axvspan(i/8,(i+1)/8,color=TEAL,alpha=.13,lw=0)
    ax.plot(x,y,color=ORANGE,marker='o',ms=3)
    ax.set_xlabel(r'$x$');ax.set_ylabel(r'$e_5(x,9/16)$');ax.set_xlim(0,1)
    ax.set_xticks([0,.25,.5,.75,1]);ax.set_yticks([0,.008,.016])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v,pos:f'{v:.3f}'))
    ax.grid(axis='y',alpha=.5);finish(fig,'slide_error_slice')

    fig,ax=plt.subplots(figsize=(5.3,2.85),layout='constrained')
    colors=['#397C98',TEAL,ORANGE];styles=['--','-','-.']
    for row,color,ls in zip(S['mesh'],colors,styles):
        y=history(row['n'],row['seed'],row['kappa'])
        ax.plot(range(len(y)),y,color=color,ls=ls,label=f"n = {row['n']}")
    residual_axes(ax);ax.set_xticks([0,25,50,75,100]);ax.legend(frameon=False,loc='lower left',bbox_to_anchor=(0,.06))
    zoom=ax.inset_axes([.37,.39,.59,.43])
    for row,color,ls in zip(S['mesh'],colors,styles):
        y=history(row['n'],row['seed'],row['kappa'])
        zoom.plot(range(len(y)),y,color=color,ls=ls,lw=1.8)
    zoom.set_xlim(5,100);zoom.set_ylim(.83,.98);zoom.set_xticks([10,50,100]);zoom.set_yticks([.85,.90,.95])
    zoom.tick_params(labelsize=9);zoom.grid(alpha=.5);zoom.set_title('平台局部放大 · 线性纵轴',fontsize=10,pad=5)
    finish(fig,'slide_mesh')

    fig,ax=plt.subplots(figsize=(5.3,2.85),layout='constrained')
    for coarse,color,ls in [(4,ORANGE,'--'),(8,TEAL,'-')]:
        y=history(32,slow,1000000,coarse)
        ax.plot(range(len(y)),y,color=color,ls=ls,label=rf'$n_0={coarse}$')
    residual_axes(ax);ax.set_xticks([0,25,50,75,100]);ax.legend(frameon=False,loc='center right')
    finish(fig,'slide_coarse_alignment')
    print('Generated presentation figures from saved data; solver unchanged.')

if __name__=='__main__':main()
