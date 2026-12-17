# P5: external TIMESAFE captures, window level (197 windows). Truth from windows_d4_ts.truth_label.
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
from common import *
from bench_win import gbt_fit, OneClass
T=pd.read_parquet(A+'data/windows_d4_ts.parquet'); X=T[FEAT].to_numpy(float); y=T.truth_label
rows=[]
def add(name,pred):
    pred=np.asarray(pred); a=y=='ATTACK'; b=y=='BENIGN'
    rows.append(dict(method=name,attack_recall=f"{(pred[a]=='ATTACK').sum()}/{a.sum()}",benign_FA=f"{(pred[b]=='ATTACK').sum()}/{b.sum()}",benign_UNK=f"{(pred[b]=='UNKNOWN').sum()}/{b.sum()}"))
R=pd.read_csv(A+'results/rule_d4_windows.csv'); M=T.merge(R,on=['run_id','win_idx'],how='left'); add('RULE(v3)',M.v3_verdict.fillna('BENIGN')); add('RULE(v4)',M.v4_raw_verdict.fillna('BENIGN'))
for mn,cm in [(a,b) for a in ['M_GBT_ctx','M_TF_ctx'] for b in ['','comm_']]:
    P=pd.read_csv(A+f'results/predictions_s_ts_{cm}{mn}_win.csv')
    if mn=='M_TF_ctx':
        q=P.groupby(['run_id','win_idx']).pred_a05.apply(lambda s:'ATTACK' if (s=='ATTACK').sum()>=3 else ('UNKNOWN' if (s=='UNKNOWN').sum()>=3 else 'BENIGN')).rename('p').reset_index()
    else: q=P[P.seed==0][['run_id','win_idx','pred_a05']].rename(columns={'pred_a05':'p'})
    add('OURS-'+mn+('(comm)' if cm else '(as trained)'),T.merge(q,on=['run_id','win_idx'],how='left').p.fillna('BENIGN'))
d1=load_d1(); s2=load_s2(); r2=load_r2()
tr=pd.concat([d1[d1.truth_label.isin(['ATTACK','BENIGN'])&d1.train_eligible],s2,r2]); ytr=np.where(tr.truth_label.eq('ATTACK')&(tr.get('y_train',pd.Series(1,index=tr.index)).fillna(1)!=-1),1,0)
m=gbt_fit(tr[FEAT].to_numpy(float),ytr); add('GBT',np.where(m.predict_proba(X)[:,1]>=0.5,'ATTACK','BENIGN'))
ben=tr[tr.truth_label=='BENIGN'][FEAT].to_numpy(float)
for k in ['IF','kNN','ENV']: add('ONECLASS-'+k,OneClass(k).fit(ben).pred(X))
D=pd.DataFrame(rows); D.to_csv('out/p5_timesafe.csv',index=False); print(D.to_string(index=False))
