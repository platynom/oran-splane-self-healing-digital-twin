import pandas as pd, numpy as np, json
pd.set_option('display.width',260,'display.max_rows',300,'display.max_columns',40)
s=pd.read_csv('out/slave_pmc.csv'); m=pd.read_csv('out/run_manifest.csv')
for c in ['offset','mpd','rx_sync','rx_ann','rx_dreq']: s[c]=pd.to_numeric(s[c],errors='coerce')
s=s.sort_values('t').reset_index(drop=True)
REAL='2c58b9.fffe.943fba'
s['abs']=s.offset.abs()
# global benign envelope: pre-periods of all runs (rel 10..299) + whole null runs
ben=[]
for _,r in m.iterrows():
    w=s[(s.t>=r.t0)&(s.t<=r.end)]; rel=w.t-r.t0
    ben.append(w[(rel>=10)&(rel<299)])
    if r.cls=='null_switch': ben.append(w[rel>=299])
B=pd.concat(ben)
T=B['abs'].quantile(0.999); Tmax=B['abs'].max()
print('benign samples',len(B),'median|off| ns',B['abs'].median(),'p99',B['abs'].quantile(.99),'p99.9 (T)',T,'max',Tmax,
      'non-SLAVE frac',(B.state!='SLAVE').mean(),'foreign gm frac',(B.gm_id!=REAL).mean())
rows=[]; per={}
for _,r in m.iterrows():
    w=s[(s.t>=r.t0)&(s.t<=r.end+30)].copy(); w['rel']=w.t-r.t0
    pre=w[(w.rel>=10)&(w.rel<299)]; inj=w[(w.rel>=300)&(w.rel<421)]; post=w[w.rel>=421]
    bad=lambda x:(x['abs']>T)|(x.gm_id!=REAL)|(x.state!='SLAVE')
    ib=inj[bad(inj)]
    onset= round(ib.rel.iloc[0]-300,1) if len(ib) else None
    # recovery: after 421, first time from which >=30s of continuous good samples
    rec=None; pb=w[w.rel>=421].copy(); pb['b']=bad(pb).values
    for i in range(len(pb)):
        t0=pb.rel.iloc[i]; win=pb[(pb.rel>=t0)&(pb.rel<t0+30)]
        if len(win)>=20 and not win.b.any(): rec=round(t0-421,1); break
    fin=w[(w.rel>=421)&(w.rel<=r.end-r.t0)]
    rows.append(dict(trial=r.trial,cls=r.cls,
      pre_med_ns=int(pre['abs'].median()),pre_max_ns=int(pre['abs'].max()),
      inj_max_ns=int(inj['abs'].max()), inj_p50_ns=int(inj['abs'].median()),
      inj_frac_bad=round(bad(inj).mean(),2), inj_frac_foreign_gm=round((inj.gm_id!=REAL).mean(),2),
      inj_nonslave=int((inj.state!='SLAVE').sum()), foreign_ids=';'.join(sorted(set(inj.gm_id.dropna())-{REAL})),
      inj_mpd_med=int(inj.mpd.median()), pre_mpd_med=int(pre.mpd.median()),
      onset_s=onset, post_max_ns=int(post['abs'].max()) if len(post) else None,
      post_frac_bad=round(bad(fin).mean(),2), recovery_s=rec, states=';'.join(sorted(set(inj.state.dropna())))))
R=pd.DataFrame(rows); R.to_csv('out/slave_impact_per_trial.csv',index=False)
print(R.drop(columns=['cls']).to_string())
json.dump(dict(T_ns=float(T),benign_max_ns=float(Tmax),benign_n=int(len(B)),benign_median=float(B['abs'].median()),benign_p99=float(B['abs'].quantile(.99))),open('out/benign_envelope.json','w'))
