import numpy as np, pandas as pd, json, sys
sys.path.insert(0,'/home/claude/ai2/run2')
from ptp_features_v2 import CORE_FEATURES_V2, CONTEXT_FEATURES_V2
FEAT=CORE_FEATURES_V2+CONTEXT_FEATURES_V2
A='/home/claude/bench/data/ai_layer_v2/12_AI_LAYER_V2_2026-11-22/'
def agg(s):
    s=np.asarray(s)
    return 'ATTACK' if (s=='ATTACK').sum()>=2 else ('UNKNOWN' if (s=='UNKNOWN').any() else 'BENIGN')
def wilson(k,n,z=1.96):
    if n==0: return (np.nan,np.nan)
    p=k/n; d=1+z*z/n; c=p+z*z/(2*n); h=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n)); return ((c-h)/d,(c+h)/d)
def load_d1():
    W=pd.read_parquet(A+'data/windows_d1.parquet'); W['unit']=W.run_id; W['cls']=W.scenario; return W
def load_hw(path,session):
    W=pd.read_parquet(path); W=W[~((W.cls=='null_switch')&W.part.isin(['pre','inj']))].reset_index(drop=True)
    W['unit']=W.run_id; W['session']=session; W['grp']=np.where(W.truth_label=='ATTACK',W.cls,np.where(W.part=='pre','pre-event',W.cls)); return W
def load_s2(): return load_hw('/mnt/user-data/uploads/Downloads/S2_attack_eval_2026-12-11/frozen_AI_replay/windows_v2.parquet','S2')
def load_r2(): return load_hw('/home/claude/ai2/run2/windows_v2.parquet','R2')
def load_s1():
    W=pd.read_parquet(A+'data/windows_d3_hw.parquet'); W['cls']='s1_baseline'; W['grp']='s1_baseline'; W['part']='full'; W['unit']=W.run_id+'#'+(W.win_idx//7).astype(str); return W
def summarize(U,method,protocol,unit_col='grp'):
    """U: unit-level frame with columns grp, truth_label, pred"""
    rows=[]
    for g,x in U.groupby(unit_col):
        t=x.truth_label.iloc[0]; n=len(x); a=(x.pred=='ATTACK').sum(); u=(x.pred=='UNKNOWN').sum()
        lo,hi=wilson(a,n); rows.append(dict(protocol=protocol,method=method,group=g,truth=t,n=n,attack=a,unknown=u,rate=a/n,lo=lo,hi=hi))
    return rows
