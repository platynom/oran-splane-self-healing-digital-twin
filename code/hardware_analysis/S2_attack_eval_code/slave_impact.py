import pandas as pd, numpy as np
pd.set_option('display.width',250,'display.max_rows',300,'display.max_columns',40)
s=pd.read_csv('out/slave_pmc.csv'); m=pd.read_csv('out/run_manifest.csv')
for c in ['rx_sync','rx_ann','rx_dreq','rx_dresp','tx_dreq','offset','mpd']: s[c]=pd.to_numeric(s[c],errors='coerce')
s=s.sort_values('t').reset_index(drop=True)
dt=s.t.diff()
for c in ['rx_sync','rx_ann','rx_dreq']: s[c+'_rate']=s[c].diff()/dt
rows=[]
for _,r in m.iterrows():
    w=s[(s.t>=r.t0-5)&(s.t<=r.end+5)].copy(); w['rel']=w.t-r.t0
    pre=w[(w.rel>=10)&(w.rel<300)]
    # attack-on detection in slave clock: first sample after 290 with any rx-rate > pre max*1.5 (sync/ann/dreq)
    on=None
    for c in ['rx_sync_rate','rx_ann_rate','rx_dreq_rate']:
        thr=max(pre[c].quantile(0.99)*1.5, pre[c].max()+3)
        hit=w[(w.rel>290)&(w[c]>thr)]
        if len(hit): on=hit.rel.iloc[0] if on is None else min(on,hit.rel.iloc[0])
    rows.append(dict(trial=r.trial,pre_rate_sync=round(pre.rx_sync_rate.median(),1),
        inj_rate_sync=round(w[(w.rel>315)&(w.rel<415)].rx_sync_rate.median(),1),
        inj_rate_ann=round(w[(w.rel>315)&(w.rel<415)].rx_ann_rate.median(),1),
        inj_rate_dreq=round(w[(w.rel>315)&(w.rel<415)].rx_dreq_rate.median(),1),
        slave_rx_onset_rel=None if on is None else round(on,1)))
print(pd.DataFrame(rows).to_string())
