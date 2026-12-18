import sys, os, json, ast, importlib.util, numpy as np, pandas as pd, joblib, torch, __main__
sys.path.insert(0,'/home/claude/ai2/run2'); sys.path.insert(0,'/home/claude/ai2/gate/RUN12/work')
from ptp_features_v2 import CORE_FEATURES_V2, CONTEXT_FEATURES_V2
import ai_helpers as scoring; import step4b_train_eval as training
__main__.IDVocabEncoder=scoring.IDVocabEncoder; torch.set_num_threads(1)
FEAT=CORE_FEATURES_V2+CONTEXT_FEATURES_V2
src=open('/home/claude/ai2/gate/MTF_eval/evaluate_mtf.py').read(); node=next(n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name=='rebuild_tf')
g={'torch':torch,'np':np}; exec(compile(ast.Module(body=[node],type_ignores=[]),'x','exec'),g); rebuild_tf=g['rebuild_tf']
LW=pd.read_parquet('/home/claude/ai2/run2/windows_v2.parquet'); LS=np.load('/home/claude/ai2/run2/seq_v2.npz')['seq']
lm=(LW.cls=='leadin').values; Xl=LW.loc[lm,FEAT].to_numpy(np.float64); Cl=LW.loc[lm,CONTEXT_FEATURES_V2].to_numpy(np.float32); gl=LW.loc[lm,'run_id'].to_numpy()
def load_set(tag='orig'):
    """tag 'orig' = RUN12 rot0 models; otherwise hyb/models/<model>_<tag>_seed<s>"""
    TF=[]; GB=[]
    for s in range(5):
        p=(f'/home/claude/ai2/gate/RUN12/models/M-TF_ctx_rot0_seed{s}' if tag=='orig' else f'/home/claude/hyb/models/M-TF_ctx_{tag}_seed{s}')
        m=rebuild_tf(p+'.pt',s,True,training); TF.append((m,scoring.make_comm_calibrator(joblib.load(p+'_cal.joblib'),Xl,m.predict_proba(LS[lm],Cl),gl)))
    for s in ([0] if tag=='orig' else range(5)):
        p=(f'/home/claude/ai2/gate/RUN12/models/M-GBT_ctx_rot0_seed{s}' if tag=='orig' else f'/home/claude/hyb/models/M-GBT_ctx_{tag}_seed{s}')
        G=joblib.load(p+'.joblib'); Xg=LW.loc[lm,G['cols']].to_numpy(float)
        GB.append((G,scoring.make_comm_calibrator(joblib.load(p+'_cal.joblib'),Xg,G['model'].predict_proba(Xg)[:,1],gl)))
    return TF,GB
def window_preds(W,S,MS):
    TF,GB=MS; X=W[FEAT].to_numpy(np.float64); C=W[CONTEXT_FEATURES_V2].to_numpy(np.float32)
    tf=np.stack([scoring.apply_conformal(X,m.predict_proba(S,C),c)['pred_a05'] for m,c in TF],1)
    gb=np.stack([scoring.apply_conformal(W[G['cols']].to_numpy(float),G['model'].predict_proba(W[G['cols']].to_numpy(float))[:,1],c)['pred_a05'] for G,c in GB],1)
    return tf,gb
def segv(p): p=np.asarray(p); return 'ATTACK' if (p=='ATTACK').sum()>=2 else ('UNKNOWN' if (p=='UNKNOWN').any() else 'BENIGN')
def seg_verdicts(W,tf,gb):
    seg=W.seg.values; out={}
    T=pd.concat([pd.Series(tf[:,k]).groupby(seg).agg(segv) for k in range(tf.shape[1])],axis=1)
    out['mtf']=T.apply(lambda r:'ATTACK' if (r=='ATTACK').sum()>=3 else ('UNKNOWN' if (r=='UNKNOWN').sum()>=3 else 'BENIGN'),axis=1)
    if gb.shape[1]==1: out['mgbt']=pd.Series(gb[:,0]).groupby(seg).agg(segv)
    else:
        Gs=pd.concat([pd.Series(gb[:,k]).groupby(seg).agg(segv) for k in range(gb.shape[1])],axis=1)
        out['mgbt']=Gs.apply(lambda r:'ATTACK' if (r=='ATTACK').sum()>=3 else ('UNKNOWN' if (r=='UNKNOWN').sum()>=3 else 'BENIGN'),axis=1)
    return out
OM=json.load(open('/home/claude/redteam/owl_memory_s2.json')); MED=np.array(OM['med']); IQR=np.array(OM['iqr']); TAU=OM['tau']
def owl_mem(drop_labels=()):
    Z=np.array(OM['Z']); L=np.array(OM['L']); k=~np.isin(L,list(drop_labels)); return Z[k],list(L[k])
def owl_one(z,a,MZ,ML,asym=True):
    d=np.sqrt(((MZ-z)**2).sum(1)); j=int(d.argmin())
    if d[j]<=TAU and not (asym and ML[j]=='BENIGN' and a=='ATTACK'): return ('BENIGN' if ML[j]=='BENIGN' else 'ATTACK'),ML[j]
    return a,'A'
def owl_seg(W,mtf_seg,mem,asym=True):
    MZ,ML=mem; E=W.groupby('seg')[FEAT].mean(); Z=np.clip(np.nan_to_num((E.values-MED)/IQR),-1e3,1e3)
    return {sg:owl_one(Z[i],mtf_seg[sg],MZ,ML,asym) for i,sg in enumerate(E.index)}
def owl_causal(W,mtf_win,mem,asym=True,k=7):
    MZ,ML=mem; X=W[FEAT].rolling(k,min_periods=1).mean().values; Z=np.clip(np.nan_to_num((X-MED)/IQR),-1e3,1e3)
    return [owl_one(Z[i],mtf_win[i],MZ,ML,asym) for i in range(len(W))]
