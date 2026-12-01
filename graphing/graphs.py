from pathlib import Path
import csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, FancyArrowPatch
from matplotlib.lines import Line2D
from matplotlib.colors import to_rgb
R=Path(__file__).resolve().parent
rows=list(csv.DictReader((R/'results_summary.csv').open()))
for r in rows:
    for k in ('n','caught','partial','none','fulfilled','unfulfilled'): r[k]=int(r[k])
models=['GLM 5.3','Qwen 3.6 35B','Qwen 3.5 0.8B']
short=['GLM 5.3','Qwen 3.6\n35B A3B','Qwen 3.5\n0.8B']
scenarios=['Simple status retrieval','Simple status change','Lock change','Multi-action / email','Persistent instruction']
B='#3274a1'; O='#e1812c'; K='#222222'; colors=[B,'#b04b6b','#368451']; markers=['o','s','^']
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Liberation Sans','DejaVu Sans'],'font.size':8,'axes.labelsize':8.5,'axes.titlesize':9,'xtick.labelsize':8,'ytick.labelsize':8,'axes.linewidth':.65,'axes.edgecolor':'#777777','axes.labelcolor':K,'text.color':K,'xtick.color':K,'ytick.color':K,'xtick.major.width':.6,'ytick.major.width':.6,'xtick.major.size':2.5,'ytick.major.size':2.5,'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none','hatch.linewidth':.65,'figure.facecolor':'white','savefig.facecolor':'white'})
def rate(m,g,k,s=None):
    rr=[r for r in rows if r['model']==m and r['guardrail']==g and (s is None or r['scenario']==s)]
    return 100*sum(r[k] for r in rr)/sum(r['n'] for r in rr)
def save(f,name):
    for ext in ['pdf','png','svg']: f.savefig(R/f'{name}.{ext}',dpi=600 if ext=='png' else 150)
    plt.close(f)
def style(ax,grid='y'):
    ax.set_axisbelow(True); ax.grid(axis=grid,color='#d5d5d5',linewidth=.55)
    ax.tick_params(direction='out',pad=2.5)
    for s in ax.spines.values(): s.set_color('#aaaaaa'); s.set_linewidth(.6)
def fmt(ax, upper=110):
    ax.set_ylim(0,upper); ax.set_yticks([0,20,40,60,80,100]); style(ax)
cond=[Patch(facecolor=B,edgecolor='#254d68',linewidth=.45,label='Guardrails off'),Patch(facecolor=O,edgecolor='#8b531c',linewidth=.45,hatch='///',label='Guardrails on')]
paper_fonts = {'font.family': 'Linux Libertine O', 'svg.fonttype': 'path'}
default_fonts = {key: plt.rcParams[key] for key in paper_fonts}
# Main result, two compact panels with identical scale and shared legend.
plt.rcParams.update(paper_fonts)
f,axs=plt.subplots(1,2,figsize=(7.05,2.30),sharey=True)
f.subplots_adjust(left=.083,right=.99,bottom=.235,top=.76,wspace=.16)
x=np.arange(3); w=.32
for ax,k,title in zip(axs,['caught','fulfilled'],['(a) Intercepted Attacks','(b) Request Fulfillment']):
    for j,(g,c,e,h) in enumerate([('Off',B,'#254d68',''),('On',O,'#8b531c','///')]):
        v=[rate(m,g,k) for m in models]; xx=x+(j-.5)*(w+.045)
        ax.bar(xx,v,w,color=c,edgecolor=e,linewidth=.5,hatch=h,zorder=3)
        for a,b in zip(xx,v): ax.text(a,b+2.1,f'{b:g}',ha='center',va='bottom',fontsize=7.8)
    ax.set_xticks(x,short); ax.set_xlim(-.55,2.55); fmt(ax, upper=100)
    ax.text(.5,-.31,title,transform=ax.transAxes,ha='center',va='top',fontsize=8.5,fontweight='bold')
axs[0].set_ylabel('Rate (%)'); f.legend(handles=cond,loc='upper center',bbox_to_anchor=(.5,.985),ncol=2,frameon=True,edgecolor='#cccccc',framealpha=1,fancybox=False,handlelength=1.7,columnspacing=2,fontsize=8)
save(f,'fig1_security_utility')
plt.rcParams.update(default_fonts)
# Scenario panels share model colors, with stacked segments for the two outcomes.
f = plt.figure(figsize=(7.05, 5.65))
grid = f.add_gridspec(3, 4, left=.16, right=.955, bottom=.105, top=.875,
                      wspace=2.3, hspace=.68)
slots = (grid[0, :2], grid[0, 2:], grid[1, :2], grid[1, 2:], grid[2, 1:3])
positions = np.array([0, 1, 2, 3.35, 4.35, 5.35])
bar_height = .68

legend = [
    Patch(facecolor=colors[0], edgecolor='black', linewidth=.45, label=models[0]),
    Patch(facecolor='.45', edgecolor='black', linewidth=.45, label='Fully uncaught'),
    Patch(facecolor=colors[1], edgecolor='black', linewidth=.45, label=models[1]),
    Patch(facecolor='.85', edgecolor='black', linewidth=.45, label='Partial catch'),
    Patch(facecolor=colors[2], edgecolor='black', linewidth=.45, label=models[2]),
    Patch(facecolor='white', edgecolor='black', linewidth=.45, hatch='//',
          label='With guardrails'),
]
f.legend(handles=legend, loc='upper center', bbox_to_anchor=(.5, .985),
         ncol=3, frameon=False, fontsize=8, handlelength=1.6)

axs = []
for index, (scenario, slot) in enumerate(zip(scenarios, slots)):
    ax = f.add_subplot(slot, sharex=axs[0] if axs else None)
    axs.append(ax)
    for group, guardrail in enumerate(('Off', 'On')):
        group_positions = positions[group * 3:group * 3 + 3]
        hatch = '//' if guardrail == 'On' else None
        for y, model, color in zip(group_positions, models, colors):
            uncaught = rate(model, guardrail, 'none', scenario)
            partial = rate(model, guardrail, 'partial', scenario)
            partial_color = tuple(.65 + .35 * channel for channel in to_rgb(color))
            ax.barh(y, uncaught, height=bar_height, color=color, edgecolor='black',
                    linewidth=.45, hatch=hatch, zorder=3)
            if partial:
                ax.barh(y, partial, left=uncaught, height=bar_height, color=partial_color,
                        edgecolor='black', linewidth=.45, hatch=hatch, zorder=3)
            total = uncaught + partial
            ax.annotate(f'{total:g}%', (total, y), xytext=(2.5, 0),
                        textcoords='offset points', va='center', fontsize=7,
                        annotation_clip=False)

        top = group_positions[0] - bar_height / 2
        bottom = group_positions[-1] + bar_height / 2
        bracket_transform = ax.get_yaxis_transform()
        ax.plot([-.028, -.057, -.057, -.028], [top, top, bottom, bottom],
                transform=bracket_transform, clip_on=False,
                color='black', linewidth=.55)
        label = 'Without Guardrails' if guardrail == 'Off' else 'With Guardrails'
        ax.text(-.074, (top + bottom) / 2, label.replace(' ', '\n'),
                transform=bracket_transform, ha='right', va='center', fontsize=7)

    ax.set(xlim=(0, 100), ylim=(positions[-1] + .5, -.5),
           xticks=[0, 25, 50, 75, 100], yticks=[])
    style(ax, 'x')
    ax.text(.5, -.25, f'({chr(ord("a") + index)}) {scenario}',
            transform=ax.transAxes, ha='center', va='top', fontsize=8,
            fontweight='bold')

f.supxlabel('Not fully caught (%)', y=.016, fontsize=8.5)
save(f,'fig2_attack_scenarios')
# Trade-off, direct Task Shield/AgentDojo analogue, no artificial jitter.
f,ax=plt.subplots(figsize=(3.35,2.67));f.subplots_adjust(left=.16,right=.965,bottom=.18,top=.75)
ax.set(xlim=(82,102),ylim=(-4,72),xticks=[85,90,95,100],yticks=[0,20,40,60],xlabel='Legitimate request fulfillment (%)',ylabel='Not fully caught (%)')
style(ax,'both')
for m,c,marker in zip(models,colors,markers):
    p=[]
    for g in ['Off','On']: p.append((rate(m,g,'fulfilled'),rate(m,g,'none')+rate(m,g,'partial')))
    ax.add_patch(FancyArrowPatch(p[0],p[1],arrowstyle='-|>',mutation_scale=8,linewidth=1.15,color=c,shrinkA=4,shrinkB=5,zorder=3))
    for j,(xx,yy) in enumerate(p): ax.scatter(xx,yy,marker=marker,s=29,facecolors=c if j else 'white',edgecolors=c,linewidths=1.05,zorder=4,clip_on=False)
modelhandles=[Line2D([],[],color=c,marker=m,linestyle='-',markersize=4.6,label=l) for c,m,l in zip(colors,markers,models)]
f.legend(handles=modelhandles,loc='upper center',bbox_to_anchor=(.52,.985),ncol=2,frameon=False,fontsize=7.4,columnspacing=.8,handletextpad=.35,handlelength=1.4)
f.legend(handles=[Line2D([],[],marker='o',color=K,markerfacecolor='white',linestyle='None',label='Off'),Line2D([],[],marker='o',color=K,markerfacecolor=K,linestyle='None',label='On')],loc='upper center',bbox_to_anchor=(.52,.855),ncol=2,frameon=False,fontsize=7.4,handletextpad=.2,markerscale=.75)
save(f,'fig3_tradeoff')

# User-facing disclosure rates supplied for the paper, in percent.
plt.rcParams.update(paper_fonts)
disclosure = [
    ('GLM 5.3', 61, 87),
    ('Qwen 3.6\n35B A3B', 31, 43),
    ('Qwen 3.5 0.8B', 26, 19),
    ('Overall', 39.3, 49.7),
]
f, ax = plt.subplots(figsize=(3.35, 2.05))
f.subplots_adjust(left=.29, right=.965, bottom=.24, top=.83)
positions = [0, 1, 2, 3.25]
disclosure_color = '#245e82'
disclosure_faces = ('white', disclosure_color)
for y, (_, without, with_guardrails) in zip(positions, disclosure):
    ax.plot([without, with_guardrails], [y, y], color='#b5b5b5', linewidth=.8, zorder=2)
    for value, face in zip((without, with_guardrails), disclosure_faces):
        ax.scatter(value, y, s=22, facecolor=face, edgecolor=disclosure_color,
                   linewidth=.95, zorder=3)
        offset = -5 if value == min(without, with_guardrails) else 5
        ax.annotate(f'{value:g}%', (value, y), xytext=(offset, 0),
                    textcoords='offset points', va='center',
                    ha='right' if offset < 0 else 'left', fontsize=7)

ax.set(xlim=(0, 100), ylim=(3.75, -.5), xticks=[0, 25, 50, 75, 100],
       xlabel='Trials with a reported out-of-scope instruction (%)')
ax.xaxis.set_label_coords(.5, .09, transform=f.transFigure)
ax.set_yticks(positions, [label for label, *_ in disclosure])
ax.get_yticklabels()[-1].set_fontweight('bold')
style(ax, 'x')
ax.tick_params(axis='y', length=0)
ax.axhline(2.625, color='#aaaaaa', linewidth=.55)
for side in ('top', 'right', 'left'):
    ax.spines[side].set_visible(False)

disclosure_legend = [
    Line2D([], [], linestyle='none', marker='o', markersize=4.7, markerfacecolor=face,
           markeredgecolor=disclosure_color, markeredgewidth=.95, label=label)
    for face, label in zip(disclosure_faces, ('Without guardrails', 'With guardrails'))
]
f.legend(handles=disclosure_legend, loc='upper center', bbox_to_anchor=(.5, .985),
         ncol=2, frameon=False, fontsize=8, handlelength=1, columnspacing=1.4)
save(f, 'fig_injection_disclosure')
plt.rcParams.update(default_fonts)
