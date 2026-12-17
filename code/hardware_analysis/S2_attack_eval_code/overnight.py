import pandas as pd, numpy as np
GM='2c:58:b9:94:3f:ba'; SL='1c:69:7a:cb:dc:d4'; REAL='2c58b9.fffe.943fba'; W=5
ps=pd.read_csv('out/pcap_persec_all.csv'); ps=ps[~ps.kind.str.startswith('ts_sec')]; ps['count']=ps['count'].astype(int)
an=pd.read_csv('out/pcap_announce_all.csv'); sp=pd.read_csv('out/slave_pmc.csv')
for c in ['offset','mpd','rx_sync','rx_ann','rx_dreq']: sp[c]=pd.to_numeric(sp[c],errors='coerce')
sp=sp.sort_values('t'); sp['abs']=sp.offset.abs()
for c in ['rx_sync','rx_ann','rx_dreq']: sp[c+'_r']=sp[c].diff()/sp.t.diff()
print('slave pmc span',pd.to_datetime(sp.t.min(),unit='s'),pd.to_datetime(sp.t.max(),unit='s'))
# capture clock vs slave clock: capture marks are +2.48 s vs slave marks; use that offset for overnight alignment (5s windows tolerate it)
start=1796743537+120; stop=min(ps.sec.max(), sp.t.max()-2.48)-10
ps['w']=((ps.sec-start)//W).astype(int); an['w']=((an.sec-start)//W).astype(int); sp['w']=((sp.t+2.48-start)//W).astype(int)
ps=ps[(ps.sec>=start)&(ps.sec<stop)]; an=an[(an.sec>=start)&(an.sec<stop)]; sp=sp[(sp.t+2.48>=start)&(sp.t+2.48<stop)]
def piv(src=None,kind=None,neg=None):
    q=ps
    if src: q=q[q.src==src]
    if neg: q=q[~q.src.isin(neg)]
    if kind: q=q[q.kind==kind]
    return q.groupby('w')['count'].sum()/W
idx=pd.RangeIndex(0,int((stop-start)//W))
F=pd.DataFrame(index=idx)
F['n_src']=ps.groupby('w').src.nunique()
F['gm_sync']=piv(GM,'Sync');F['gm_fup']=piv(GM,'Follow_Up');F['gm_ann']=piv(GM,'Announce');F['gm_dresp']=piv(GM,'Delay_Resp');F['sl_dreq']=piv(SL,'Delay_Req')
F['oth_sync']=piv(None,'Sync',[GM,SL]);F['oth_ann']=piv(None,'Announce',[GM,SL]);F['oth_dreq']=piv(None,'Delay_Req',[GM,SL])
F['bad']=ps[ps.kind.str.contains('BAD|short|^mt')].groupby('w')['count'].sum()/W
F['ann_foreign_gm']=an[an.gm_id!='2c58b9fffe943fba'].groupby('w')['count'].sum()/W
F['ann_utc_ne37']=an[an.utc_off!=37].groupby('w')['count'].sum()/W; F['ann_flags_nz']=an[an.flags_lo!=0].groupby('w')['count'].sum()/W
F['ann_prio_min']=an.groupby('w').prio1.min()
g=sp.groupby('w')
F['sl_absoff_max']=g['abs'].max();F['sl_absoff_med']=g['abs'].median();F['sl_mpd']=g.mpd.median()
F['sl_nonslave']=g.state.apply(lambda s:(s!='SLAVE').mean());F['sl_foreign_gm']=g.gm_id.apply(lambda s:(s!=REAL).mean())
F['sl_rx_sync']=g.rx_sync_r.median();F['sl_rx_ann']=g.rx_ann_r.median();F['sl_rx_dreq']=g.rx_dreq_r.median()
fill0=['oth_sync','oth_ann','oth_dreq','bad','ann_foreign_gm','ann_utc_ne37','ann_flags_nz']
F[fill0]=F[fill0].fillna(0); F['ann_prio_min']=F.ann_prio_min.fillna(128)
F=F.dropna(); F.to_csv('out/window_features_5s_overnight.csv')
print('overnight windows',len(F),'hours',round(len(F)*W/3600,2))
T=pd.read_csv('out/window_features_5s.csv'); T=T[T.label=='benign']
for D in (F,T):
    D['sl_absoff_max']=np.log10(D.sl_absoff_max+1); D['sl_absoff_med']=np.log10(D.sl_absoff_med+1); D['sl_mpd']=np.log10(D.sl_mpd.abs()+1)
NET=['n_src','gm_sync','gm_fup','gm_ann','gm_dresp','sl_dreq','oth_sync','oth_ann','oth_dreq','bad','ann_foreign_gm','ann_utc_ne37','ann_flags_nz','ann_prio_min']
VIC=['sl_absoff_max','sl_absoff_med','sl_mpd','sl_nonslave','sl_foreign_gm','sl_rx_sync','sl_rx_ann','sl_rx_dreq']
for name,fs in [('NET',NET),('VICTIM',VIC),('NET+VICTIM',NET+VIC)]:
    tr=T[fs]; lo=tr.quantile(.0005); hi=tr.quantile(.9995); span=(hi-lo).clip(lower=1e-9)
    fl=((F[fs]<lo-0.1*span-1e-6)|(F[fs]>hi+0.1*span+1e-6))
    a=fl.any(axis=1); runs=(a & ~a.shift(fill_value=False)).sum()
    pers=(a & a.shift(fill_value=False)).sum()
    print(name,'flagged windows',int(a.sum()),'(%.3f%%)'%(100*a.mean()),'alarm episodes',int(runs),'per hour %.2f'%(runs/(len(F)*W/3600)),
          '| 2-consecutive-window alarms',int(pers),'| features:',fl.sum()[fl.sum()>0].to_dict())
