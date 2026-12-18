import sys, numpy as np, pandas as pd, joblib, __main__
sys.path.insert(0,'.'); from ai_helpers import *; __main__.IDVocabEncoder=IDVocabEncoder
MD='/tmp/s2in/C_project/12_AI_LAYER_V2_2026-11-22/models/'
W=pd.read_parquet('windows_v2.parquet'); W=W[~((W.cls=='null_switch')&W.part.isin(['pre','inj']))].reset_index(drop=True)
on=W.slice.str.extract(r'overnight_(\d+)')[0].astype(float)
for label,comm in [('lead-in 15 min',W.cls=='leadin'),('lead-in + 2 h overnight',(W.cls=='leadin')|(on<12)),('lead-in + 6 h overnight',(W.cls=='leadin')|(on<36))]:
    ev=~comm
    for model in ['M-GBT_ctx']:
        out=[]
        for seed in range(5):
            m=joblib.load(f'{MD}{model}_rot0_seed{seed}.joblib'); cal=joblib.load(f'{MD}{model}_rot0_seed{seed}_cal.joblib')
            X=W[m['cols']].to_numpy(float); p=m['model'].predict_proba(X)[:,1]
            c=make_comm_calibrator(cal,X[comm.values],p[comm.values],W.loc[comm,'run_id'].to_numpy())
            conf=apply_conformal(X[ev.values],p[ev.values],c)
            D=W.loc[ev,['run_id','cls','truth_label']].copy(); D['pred']=conf['pred_a05']
            g=D.groupby(['run_id','cls','truth_label']).pred.agg(lambda s:'ATTACK' if (s=='ATTACK').sum()>=2 else ('UNKNOWN' if (s=='UNKNOWN').any() else 'BENIGN')).reset_index(); out.append(g)
        g=pd.concat(out); b=g[g.truth_label=='BENIGN']; a=g[g.truth_label=='ATTACK']
        print(label,'| benign segs',len(b)//5,'UNKNOWN %.2f ATTACK %.3f'%((b.pred=='UNKNOWN').mean(),(b.pred=='ATTACK').mean()),'|',
              {c:f"A{(x.pred=='ATTACK').mean():.2f}/U{(x.pred=='UNKNOWN').mean():.2f}" for c,x in a.groupby('cls')})
