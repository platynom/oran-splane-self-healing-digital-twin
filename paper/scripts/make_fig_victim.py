# Victim (slave) |offset| around the injection window, repeat r1 of each 8 Dec class. Source: slave pmc log (1.1 s sampling).
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
s=pd.read_csv('/home/claude/s2an/out/slave_pmc.csv'); m=pd.read_csv('/home/claude/s2an/out/run_manifest.csv')
s['offset']=pd.to_numeric(s.offset,errors='coerce'); s['abs_us']=s.offset.abs()/1e3
REAL='2c58b9.fffe.943fba'
order=[('a1_forged_sync','A: forged Sync (a1)'),('a2_fake_gm','B: rogue grandmaster (a2)'),('c3_wholesecond','C: forged Announce, whole-second (c3)'),
       ('a3_flood','D: Delay_Req flood (a3)'),('c2_malformed','E: malformed PTP (c2)'),('null_switch','F: no-attack control (null)')]
plt.rcParams.update({'pdf.fonttype':42,'ps.fonttype':42,'font.size':7.5,'font.family':'serif','axes.linewidth':0.6})
fig,axs=plt.subplots(3,2,figsize=(7.0,4.6),sharex=True)
for ax,(cls,title) in zip(axs.flat,order):
    r=m[(m.cls==cls)&(m.rep=='r1')].iloc[0]
    w=s[(s.t>=r.t0+200)&(s.t<=r.t0+540)].copy(); w['rel']=w.t-r.t0-300
    ax.axvspan(0,120.9,color='#e8e8e8',lw=0,zorder=0)
    ax.axhline(110,color='#6b6b6b',lw=0.7,ls='--',zorder=1)
    ok=w[w.state=='SLAVE']; bad=w[w.state!='SLAVE']
    ax.plot(w.rel,w.abs_us.clip(lower=0.1),color='#257de0',lw=0.8,zorder=2)
    if len(bad): ax.scatter(bad.rel,bad.abs_us.clip(lower=0.1),s=6,marker='x',color='#1b1b1b',lw=0.6,zorder=3)
    fg=w[w.gm_id!=REAL]
    if len(fg): ax.scatter(fg.rel,np.full(len(fg),3e7),s=4,marker='|',color='#f47230',lw=0.8,zorder=3)
    ax.set_yscale('log'); ax.set_ylim(0.5,1e8); ax.set_yticks([1,1e2,1e4,1e6,1e8]); ax.set_yticklabels(['1 µs','100 µs','10 ms','1 s','100 s'])
    ax.set_title(title,fontsize=7.5,loc='left'); ax.grid(axis='y',color='#dddddd',lw=0.4)
    for sp in ['top','right']: ax.spines[sp].set_visible(False)
for ax in axs[-1]: ax.set_xlabel('time from injection start (s)')
for ax in axs[:,0]: ax.set_ylabel('slave |offset|')
fig.tight_layout(); fig.savefig('/home/claude/paper/figs/fig_victim_impact.pdf'); fig.savefig('/home/claude/paper/figs/fig_victim_impact.png',dpi=300)
print('ok')
