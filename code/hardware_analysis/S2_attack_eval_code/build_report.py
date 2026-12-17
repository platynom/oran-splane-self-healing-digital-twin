import pandas as pd, numpy as np, json
I=pd.read_csv('out/slave_impact_per_trial.csv'); M=pd.read_csv('out/run_manifest.csv'); C=pd.read_csv('out/pcap_trial_phase_counts.csv')
D=json.load(open('out/detection_results.json')); E=json.load(open('out/benign_envelope.json'))
def rng(s,f=lambda x:x): 
    s=s.dropna(); return '' if s.empty else (f(s.min()) if s.min()==s.max() else f'{f(s.min())} – {f(s.max())}')
def ns(x):
    x=float(x); return f'{x/1e9:.2f} s' if x>=1e9 else (f'{x/1e6:.2f} ms' if x>=1e6 else f'{x/1e3:.1f} µs')
# attack-frame volume per class from pcap (non-legit sources/kinds), whole attack window = inj+post-bleed
legit=((C.src=='2c:58:b9:94:3f:ba')&(C.cid=='GMID')&C.kind.isin(['Sync','FUp','DResp','Ann']))|((C.src=='1c:69:7a:cb:dc:d4')&(C.kind=='DReq'))
A=C[~legit].copy(); A['cls']=A.trial.str.replace(r'_r\d$','',regex=True)
desc={'a1_forged_sync':'Forged Sync+Follow_Up from attacker MAC carrying the real GM clockIdentity (MAC/ID mismatch), ~16/s',
 'a2_fake_gm':'Rogue GM: Announce prio1=1 (vs 128) + Sync/Follow_Up under its own identity 8cdcd4.fffe.541d1f',
 'a3_flood':'Delay_Req flood, random clockIdentities from attacker MAC (configured 2000 pps)',
 'c2_malformed':'Invalid PTP frames (messageType 15) spoofing the GM source MAC + clockIdentity',
 'c3_wholesecond':'Forged Announce spoofing GM MAC+ID: currentUtcOffset 0 + leap61 + ptpTimescale (genuine: 37, flags 0), interleaved with genuine Announce',
 'null_switch':'No action (matched control)'}
rows=[]
for cls,g in I.groupby('cls',sort=False):
    a=A[A.cls==cls]; frames=a['count'].sum()/3
    if cls=='c3_wholesecond':
        T=pd.read_csv('out/pcap_trial_announce.csv'); frames=T[T.trial.str.startswith('c3')&(T.utc_off!=37)]['count'].sum()/3
    rows.append({'Class':cls,'Runs':len(g),'Injected condition (measured on wire)':desc[cls],
     'Attack frames per run (pcap)':int(round(frames)) if cls!='null_switch' else 0,
     'Victim max |offset| during window':rng(g.inj_max_ns,ns),
     'Victim median |offset| during window':rng(g.inj_p50_ns,ns),
     'Pre-window median |offset|':rng(g.pre_med_ns,ns),
     'Share of window outside benign envelope':rng(g.inj_frac_bad,lambda x:f'{x:.0%}'),
     'Victim on rogue GM (share of window)':rng(g.inj_frac_foreign_gm,lambda x:f'{x:.0%}'),
     'Non-SLAVE samples (of ~109)':rng(g.inj_nonslave,lambda x:str(int(x))),
     'Mean path delay pre → during':f"{ns(g.pre_mpd_med.median())} → {ns(g.inj_mpd_med.median())}",
     'Onset after injection start':rng(g.onset_s,lambda x:f'{x:.1f} s') or 'no victim-state effect',
     'Recovery after injection end':rng(g.recovery_s,lambda x:f'{x:.1f} s') if g.onset_s.notna().any() else 'n/a (no deviation)',
     'Peak residual |offset| in 180 s after':rng(g.post_max_ns,ns)})
K=pd.DataFrame(rows)
cov=pd.DataFrame([
 ['a1_forged_sync','attack','3 runs','Measured: strong victim impact'],
 ['a2_fake_gm','attack','3 runs','Measured: BMCA takeover of victim in 3/3'],
 ['a3_flood','attack','3 runs','Measured: GM load + path-delay shift, offset within benign envelope'],
 ['a4_replay','attack','0','Not run (baseline_slice.pcap not prepared)'],
 ['a5_selective_drop','attack','0','Not run (needs inline bridge recabling)'],
 ['a6_inline_delay','attack','0','Not run (needs inline bridge recabling)'],
 ['c2_malformed','attack','3 runs','Measured: no victim effect (dropped by ptp4l)'],
 ['c3_wholesecond','attack','3 runs','Measured: victim offset excursions 3.4 ms – 373 ms'],
 ['b1_network_load','benign fault','0','Not run (no IPs on the L2 lab segment)'],
 ['b2_cpu_stress','benign fault','1 valid run (+1 collapsed 0.1 s run, excluded)','Measured: stress-ng on GM; victim path delay shifts like a3'],
 ['b3_gm_failover','benign fault','0','Pending (backup GM)'],
 ['b3b_unplanned_failover','benign fault','0','Pending (backup GM)'],
 ['b4_cable_pull','benign fault','0','Pending'],
 ['null_switch','control','3 runs','Measured: no deviation'],
 ['overnight idle (unlabelled bonus)','benign','~11.6 h continuous','Used as long-run benign false-alarm test'],
],columns=['Scenario','Type','Runs in this dataset','Status'])
det=[]
names={'E1b_oneclass_envelope':'One-class learned envelope (benign-only training)','E1c_oneclass_kNN':'One-class kNN distance (benign-only training)',
       'E1_oneclass_IF':'Isolation Forest (benign-only training)'}
for k,v in D.items():
    det.append({'Experiment':k, **v})
Dt=pd.DataFrame(det)
M['Status']=np.where(M.attack_rc.eq('rc=0')|M.cls.eq('null_switch'),'valid','check')
with pd.ExcelWriter('out/S2_attack_dataset_evaluation.xlsx') as xw:
    pd.DataFrame({'Item':['Dataset','Benign envelope (victim |offset|)','Alignment','Detectors from earlier phase','Prepared'],
      'Value':['attack_logs.zip — 4 PCs, 2026-12-08 07:23 UTC → 2026-12-09 03:09 UTC',
        f"median {ns(E['benign_median'])}, p99 {ns(E['benign_p99'])}, p99.9 {ns(E['T_ns'])}, max {ns(E['benign_max_ns'])} over {E['benign_n']} pmc samples (pre-windows + null runs)",
        'Injection start fixed from attack frames in pcap (capture-relative 306.21–306.29 s) and slave rx counters (slave-relative 300.1–301.4 s); host wall clocks are not mutually synchronised',
        'decision_rule.py v3/v4, ptp_deep_extract.py, M-GBT/M-TF/M-ID artifacts were not available in this session — not run',
        '2026-12-11']}).to_excel(xw,'Read me',index=False)
    M.to_excel(xw,'Run manifest',index=False); K.to_excel(xw,'KPI per class vs null',index=False)
    I.to_excel(xw,'Victim impact per run',index=False); cov.to_excel(xw,'Scenario coverage',index=False)
    Dt.to_excel(xw,'Detection results',index=False)
K.to_csv('out/kpi_per_class_vs_null.csv',index=False); cov.to_csv('out/scenario_coverage.csv',index=False)
pd.set_option('display.width',300,'display.max_colwidth',60)
print(K.drop(columns=['Injected condition (measured on wire)']).to_string())
