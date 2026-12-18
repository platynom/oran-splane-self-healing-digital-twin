import pandas as pd, numpy as np, csv, re
GM='2c:58:b9:94:3f:ba'; SL='1c:69:7a:cb:dc:d4'; REAL='2c58b9.fffe.943fba'; W=5
m=pd.read_csv('out/run_manifest.csv')
import sys
B2=len(sys.argv)>1
if B2:
    m=pd.DataFrame([dict(trial='b2_cpu_stress',cls='b2_cpu_stress',rep='b2',t0=1796728532.6728)])
cap={}
for r in csv.reader(open('/tmp/alz/attack_logs/capture_attack_logs/logs/events.csv')):
    mm=re.match(r'(.+_r\d|b2_cpu_stress)_start$',r[2])
    if mm: cap[mm.group(1)]=float(r[0])
ps=pd.read_csv('out/pcap_persec.csv'); ps=ps[~ps.kind.str.startswith('ts_sec')]; ps['count']=ps['count'].astype(int)
an=pd.read_csv('out/pcap_announce.csv')
sp=pd.read_csv('out/slave_pmc.csv')
for c in ['offset','mpd','rx_sync','rx_ann','rx_dreq']: sp[c]=pd.to_numeric(sp[c],errors='coerce')
sp=sp.sort_values('t'); sp['abs']=sp.offset.abs()
for c in ['rx_sync','rx_ann','rx_dreq']: sp[c+'_r']=sp[c].diff()/sp.t.diff()
CAP_INJ=306.25; SL_INJ=300.5   # injection start in capture-relative / slave-relative time (derived from attack frames & slave rx counters)
rows=[]
for _,r in m.iterrows():
    c0=cap[r.trial]+CAP_INJ; s0=r.t0+SL_INJ
    P=ps[(ps.sec>=c0-300)&(ps.sec<c0+300)].copy(); P['tau']=P.sec-c0
    A=an[(an.sec>=c0-300)&(an.sec<c0+300)].copy(); A['tau']=A.sec-c0
    S=sp[(sp.t>=s0-300)&(sp.t<s0+300)].copy(); S['tau']=S.t-s0
    for w0 in range(-295,295,W):
        p=P[(P.tau>=w0)&(P.tau<w0+W)]; a=A[(A.tau>=w0)&(A.tau<w0+W)]; s=S[(S.tau>=w0)&(S.tau<w0+W)]
        def k(src=None,kind=None,neg_src=None):
            q=p
            if src is not None: q=q[q.src.isin(src) if isinstance(src,list) else q.src==src]
            if neg_src is not None: q=q[~q.src.isin(neg_src)]
            if kind is not None: q=q[q.kind.isin(kind) if isinstance(kind,list) else q.kind==kind]
            return q['count'].sum()/W
        f=dict(trial=r.trial,cls=r.cls,rep=r.rep,w0=w0,
          n_src=p.src.nunique(),
          gm_sync=k(GM,'Sync'),gm_fup=k(GM,'Follow_Up'),gm_ann=k(GM,'Announce'),gm_dresp=k(GM,'Delay_Resp'),
          sl_dreq=k(SL,'Delay_Req'),
          oth_sync=k(kind='Sync',neg_src=[GM,SL]),oth_ann=k(kind='Announce',neg_src=[GM,SL]),
          oth_dreq=k(kind='Delay_Req',neg_src=[GM,SL]),bad=p[p.kind.str.contains('BAD|short|^mt')]['count'].sum()/W,
          ann_foreign_gm=a[a.gm_id!='2c58b9fffe943fba']['count'].sum()/W,
          ann_utc_ne37=a[a.utc_off!=37]['count'].sum()/W, ann_flags_nz=a[(a.flags_lo!=0)]['count'].sum()/W,
          ann_prio_min=a.prio1.min() if len(a) else 128,
          sl_absoff_max=s['abs'].max(), sl_absoff_med=s['abs'].median(), sl_mpd=s.mpd.median(),
          sl_nonslave=(s.state!='SLAVE').mean(), sl_foreign_gm=(s.gm_id!=REAL).mean(),
          sl_rx_sync=s.rx_sync_r.median(), sl_rx_ann=s.rx_ann_r.median(), sl_rx_dreq=s.rx_dreq_r.median())
        if r.cls in ('null_switch','b2_cpu_stress'): lab='benign'
        elif w0+W<=-5: lab='benign'
        elif 0<=w0 and w0+W<=120: lab=r.cls
        else: lab='exclude'  # boundary or post-attack transient/recovery
        f['label']=lab; f['phase']='pre' if w0<0 else ('inj' if w0<120 else 'post')
        rows.append(f)
F=pd.DataFrame(rows); F.to_csv('out/window_features_5s_b2.csv' if B2 else 'out/window_features_5s.csv',index=False)
print(F.label.value_counts()); print(F.isna().sum()[F.isna().sum()>0])
