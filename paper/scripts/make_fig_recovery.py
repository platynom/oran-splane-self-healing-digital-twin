# Hardware recovery trials, Run 1 (14 Dec) and Run 2 (15 Dec): unhealthy time per trial, healer ON vs matched OFF.
# Source: analysis_run1/trials_run1.csv, analysis_run2/trials_run2.csv (pre-registered analyse_healer.py, PC3 pmc ~1 Hz, 1 ms primary threshold).
import pandas as pd, matplotlib, numpy as np
matplotlib.use("Agg"); import matplotlib.pyplot as plt
r1=pd.read_csv('/tmp/r1/analysis_run1/trials_run1.csv'); r2=pd.read_csv('/tmp/r2/logs/analysis_run2/trials_run2.csv')
d=pd.concat([r1,r2],ignore_index=True)
order=[('a1_forged_sync','a1 forged Sync'),('a2_fake_gm','a2 rogue GM'),('a3_flood','a3 Delay_Req flood'),('c3_wholesecond','c3 whole-second'),
       ('null_switch','null control'),('b2_cpu_stress','b2 CPU stress'),('b3_gm_failover','b3 planned failover'),('b3b_unplanned_failover','b3b unplanned failover'),('b4_cable_pull','b4 cable pull')]
plt.rcParams.update({'pdf.fonttype':42,'ps.fonttype':42,'font.size':7.5,'font.family':'serif','axes.linewidth':0.6})
fig,ax=plt.subplots(figsize=(3.45,2.8))
ON,OFF='#257de0','#f47230'
for i,(b,lab) in enumerate(order):
    x=d[d.base==b]
    for arm,c,dy,mk in [('ON',ON,-0.15,'o'),('OFF',OFF,0.15,'s')]:
        v=x[x.arm==arm].unhealthy_s_1ms.values
        jit=np.array([0.0,-0.09,0.09][:len(v)]) if len(v)<=3 else np.zeros(len(v))
        if len(v): ax.scatter(v+0.5,i+dy+jit,s=14,marker=mk,facecolor='none' if arm=='OFF' else c,edgecolor=c,lw=0.8,zorder=3,label=f'healer {arm}' if i==0 else None)
ax.set_yticks(range(len(order))); ax.set_yticklabels([l for _,l in order]); ax.invert_yaxis()
ax.set_xscale('log'); ax.set_xlim(0.4,300); ax.set_xticks([0.5,1.5,5.5,20.5,100.5]); ax.set_xticklabels(['0','1','5','20','100'])
ax.set_xlabel('unhealthy time after event (s, log scale)')
ax.axhline(3.5,color='#999999',lw=0.5)
ax.grid(axis='x',color='#dddddd',lw=0.4); [ax.spines[s].set_visible(False) for s in ['top','right']]
ax.legend(loc='lower left',bbox_to_anchor=(0,1.0),ncol=2,frameon=False,fontsize=7,handletextpad=0.2)
fig.tight_layout(); fig.savefig('figs/fig_hw_recovery.pdf'); fig.savefig('figs/fig_hw_recovery.png',dpi=300); print('ok')
