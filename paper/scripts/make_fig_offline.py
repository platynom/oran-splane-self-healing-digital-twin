"""Paper v2.1 Fig. 6 (fig_offline_ml.pdf/.png). Input: results.json (WP1 rates) and wp2_healer_summary.csv (healer v3 replays)."""
import json,sys,os,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, numpy as np, pandas as pd
here=os.path.dirname(os.path.abspath(__file__)); out=sys.argv[1] if len(sys.argv)>1 else os.path.join(here,'fig_offline_ml')
r=json.load(open(os.path.join(here,'results.json')))['wp1']
H=pd.read_csv(os.path.join(here,'wp2_healer_summary.csv')); S=H[H.variant.isin(['spoofmac','spoofid','worst'])]
n=len(S); v2=int(S.v2.sum()); ag=int(S['v3-agree'].sum()); an=int(S['v3-any'].sum())
cls=['a3_flood','a1_forged_sync','a2_fake_gm','c3_wholesecond']; lab=['a3 flood','a1 forged\nSync','a2 rogue\nGM','c3 whole-\nsecond']
V=[[r[c][k] for c in cls] for k in ['rule_full','rule_blind','mtf_blind','hybrid_blind']]
plt.rcParams.update({'pdf.fonttype':42,'ps.fonttype':42,'font.size':8,'font.family':'serif'})
fig,ax=plt.subplots(1,2,figsize=(7.16,2.7),gridspec_kw={'width_ratios':[1.6,1]})
x=np.arange(4); w=0.2; cols=['#9aa0a6','#c5221f','#1967d2','#188038']
labs=['rule v5 (full)','rule, own clause removed','M-TF retrained w/o class','hybrid (blind)']
for k in range(4):
    ax[0].bar(x+(k-1.5)*w,V[k],w,label=labs[k],color=cols[k])
    for i,v in enumerate(V[k]):
        if v==0: ax[0].text(x[i]+(k-1.5)*w,0.02,'0',ha='center',fontsize=7,color=cols[k],weight='bold')
ax[0].set_xticks(x); ax[0].set_xticklabels(lab); ax[0].set_ylim(0,1.42); ax[0].set_yticks([0,.2,.4,.6,.8,1.0]); ax[0].set_ylabel('attack segments flagged')
ax[0].legend(fontsize=6.5,ncol=2,loc='upper center',frameon=False,bbox_to_anchor=(0.5,1.0))
ax[0].set_title('(a) Leave-one-attack-out (orig. + 14 variants)',fontsize=8)
b=ax[1].bar(['healer v2\n(rule)','v3\nagree','v3\nany'],[v2,ag,an],color=['#9aa0a6','#188038','#188038'])
for rect,v in zip(b,[v2,ag,an]): ax[1].text(rect.get_x()+rect.get_width()/2,v+0.6,f'{v}/{n}',ha='center',fontsize=7)
ax[1].set_ylim(0,42); ax[1].set_ylabel('trials with an action')
ax[1].set_title(f'(b) Attacker forges GM MAC ({n} replays)',fontsize=8)
ax[1].text(1.0,38,'false holdovers: 0 (v2), 5 in 13.8 h (v3)',ha='center',fontsize=6.5)
fig.tight_layout(); fig.savefig(out+'.pdf'); fig.savefig(out+'.png',dpi=160); print('wrote',out)
