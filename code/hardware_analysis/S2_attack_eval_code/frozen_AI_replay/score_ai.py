import sys, json, numpy as np, pandas as pd, joblib, __main__
sys.path.insert(0,'.')
from ai_helpers import *
__main__.IDVocabEncoder=IDVocabEncoder
MD='/tmp/s2in/C_project/12_AI_LAYER_V2_2026-11-22/models/'
W=pd.read_parquet('windows_v2.parquet')
W=W[~((W.cls=='null_switch')&W.part.isin(['pre','inj']))].reset_index(drop=True)   # null counted once via full
comm=W.cls=='leadin'; ev=~comm
res=[]; winres=[]
for model in ['M-GBT_ctx','M-GBT_noctx','M-ID']:
  for seed in range(5):
    m=joblib.load(f'{MD}{model}_rot0_seed{seed}.joblib'); cal=joblib.load(f'{MD}{model}_rot0_seed{seed}_cal.joblib')
    if model=='M-ID': X=np.hstack([W[CORE_FEATURES_V2].to_numpy(float), m['id_enc'].transform(W)])
    else: X=W[m['cols']].to_numpy(float)
    p=m['model'].predict_proba(X)[:,1]
    for calmode in ['S-HW (as trained)','S-HW-COMM (lead-in recalibrated)']:
        if calmode.startswith('S-HW-COMM'): c=make_comm_calibrator(cal,X[comm.values],p[comm.values],W.loc[comm,'run_id'].to_numpy())
        else: c=cal
        conf=apply_conformal(X[ev.values],p[ev.values],c)
        D=W.loc[ev,['slice','run_id','cls','part','truth_label']].copy(); D['p']=p[ev.values]
        for pc in ['pred_a05','pred_a10','pred_argmax']:
            D['pred']=conf[pc]
            g=D.groupby(['run_id','cls','part','truth_label']).pred.agg(lambda s:'ATTACK' if (s=='ATTACK').sum()>=2 else ('UNKNOWN' if (s=='UNKNOWN').any() else 'BENIGN')).reset_index()
            g['model'],g['seed'],g['cal'],g['mode']=model,seed,calmode,pc; res.append(g)
            if pc=='pred_a10':
                dd=D.copy(); dd['model'],dd['seed'],dd['cal']=model,seed,calmode; winres.append(dd)
R=pd.concat(res); R.to_csv('ai_segment_verdicts.csv',index=False); pd.concat(winres).to_csv('ai_window_preds_a10.csv',index=False)
def summ(g):
    a=g[g.truth_label=='ATTACK']; b=g[g.truth_label=='BENIGN']
    out={'benign_segs':len(b),'benign_ATTACK_rate':(b.pred=='ATTACK').mean(),'benign_UNKNOWN_rate':(b.pred=='UNKNOWN').mean()}
    for c in ['a1_forged_sync','a2_fake_gm','a3_flood','c2_malformed','c3_wholesecond']:
        x=a[a.cls==c]; out[c]=f"{(x.pred=='ATTACK').mean():.2f}/{(x.pred=='UNKNOWN').mean():.2f}"
    return pd.Series(out)
pd.set_option('display.width',300,'display.max_columns',30)
S=R.groupby(['model','cal','mode']).apply(summ); print(S.to_string()); S.to_csv('ai_summary.csv')
B=R[(R.truth_label=='BENIGN')&(R['mode']=='pred_a10')]
print(B.groupby(['model','cal','cls']).pred.apply(lambda s:f"A{(s=='ATTACK').mean():.2f} U{(s=='UNKNOWN').mean():.2f}").unstack().to_string())
