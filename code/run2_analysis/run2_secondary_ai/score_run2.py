"""Secondary AI analysis, Run 2 (pre-registered in PREREG_HEALER_ADDENDUM_v3.md / FREEZE_v3.json).
Frozen inputs (hash-checked): ai_helpers.py, ptp_features_v2.py, build_windows.py, ptp_deep_extract.py, decision_rule_v4.py,
step4b_train_eval.py (model classes), M-GBT_ctx / M-TF_ctx rot0 seeds 0-4 + calibrators, context_run2_attack_v3.json.
Calibration: S-HW-COMM from this run's own 15-min lead-in only; alpha 0.05 (pred_a05). Segment rule: >=2 ATTACK windows -> ATTACK,
else any UNKNOWN -> UNKNOWN, else BENIGN. M-GBT_ctx reported as ONE model (seeds bit-identical). M-TF_ctx fused by 3-of-5 seeds."""
import sys, json, ast, hashlib, csv, os, bisect, tempfile, importlib.util
import numpy as np, pandas as pd, joblib, torch, __main__
from pathlib import Path
HERE=Path(__file__).resolve().parent; GATE=Path('/home/claude/ai2/gate'); MD=GATE/'RUN12/models'
FZ=json.load(open('/mnt/user-data/uploads/AI-Native Self-Healing O-RAN Network using a Digital Twin/16_HEALER_PREREG_2026-12-11/FREEZE_v3.json'))
want={os.path.basename(e['path'].replace('\\','/')):e['sha256'] for e in FZ['files']}
def sha(p): return hashlib.sha256(open(p,'rb').read()).hexdigest()
chk=[HERE/f for f in ['ai_helpers.py','ptp_features_v2.py','build_windows.py','ptp_deep_extract.py','decision_rule_v4.py','decision_rule.py']]
chk+=[GATE/'RUN12/work/step4b_train_eval.py']+[MD/f'{m}_rot0_seed{s}{e}' for m,e in [('M-GBT_ctx','.joblib'),('M-TF_ctx','.pt')] for s in range(5)]+[MD/f'{m}_rot0_seed{s}_cal.joblib' for m in ['M-GBT_ctx','M-TF_ctx'] for s in range(5)]
for p in chk: assert sha(p)==want[p.name],p
assert sha(HERE/'context_b.json')=='365ad5f029eac46d905e61870d0c78d2fb352ba05bf3443d8b3242fed9a3f0ba'
print('hash check: all',len(chk)+1,'frozen inputs match FREEZE_v3.json')
torch.set_num_threads(2)
sys.path.insert(0,str(GATE/'RUN12/work')); import step4b_train_eval as training
sys.path.insert(0,str(HERE)); import ai_helpers as scoring; __main__.IDVocabEncoder=scoring.IDVocabEncoder
src=(GATE/'MTF_eval/evaluate_mtf.py').read_text()
node=next(n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name=='rebuild_tf'); g={'torch':torch,'np':np}
exec(compile(ast.Module(body=[node],type_ignores=[]),'evaluate_mtf.py','exec'),g); rebuild_tf=g['rebuild_tf']
def verdict(s): return 'ATTACK' if (s=='ATTACK').sum()>=2 else ('UNKNOWN' if (s=='UNKNOWN').any() else 'BENIGN')
W=pd.read_parquet(HERE/'windows_v2.parquet'); seq=np.load(HERE/'seq_v2.npz')['seq']; assert len(seq)==len(W)
comm=(W.cls=='leadin').values; ev=~comm; grp=['run_id','slice','cls','part','truth_label','seg']
rows=[]
# M-GBT_ctx (one model; verify seed identity on this data too)
P=[]
for s in range(5):
    m=joblib.load(MD/f'M-GBT_ctx_rot0_seed{s}.joblib'); X=W[m['cols']].to_numpy(float); P.append(m['model'].predict_proba(X)[:,1])
gbt_seed_maxdiff=float(max(np.abs(P[0]-p).max() for p in P))
for s in [0]:
    m=joblib.load(MD/f'M-GBT_ctx_rot0_seed{s}.joblib'); cal=joblib.load(MD/f'M-GBT_ctx_rot0_seed{s}_cal.joblib'); X=W[m['cols']].to_numpy(float); p=P[s]
    for cm,c in [('as_trained',cal),('lead-in',scoring.make_comm_calibrator(cal,X[comm],p[comm],W.loc[comm,'run_id'].to_numpy()))]:
        D=W.loc[ev,grp].copy(); D['pred']=scoring.apply_conformal(X[ev],p[ev],c)['pred_a05']
        r=D.groupby(grp).pred.agg(verdict).reset_index(); r['model'],r['seed'],r['cal']='M-GBT_ctx',s,cm; rows.append(r)
core,ctxc=training.CORE_FEATURES_V2,training.CONTEXT_FEATURES_V2
X=W[core+ctxc].to_numpy(np.float64); C=W[ctxc].to_numpy(np.float32)
for s in range(5):
    mdl=rebuild_tf(MD/f'M-TF_ctx_rot0_seed{s}.pt',s,True,training); p=mdl.predict_proba(seq,C); assert np.isfinite(p).all()
    cal=joblib.load(MD/f'M-TF_ctx_rot0_seed{s}_cal.joblib')
    for cm,c in [('as_trained',cal),('lead-in',scoring.make_comm_calibrator(cal,X[comm],p[comm],W.loc[comm,'run_id'].to_numpy()))]:
        D=W.loc[ev,grp].copy(); D['pred']=scoring.apply_conformal(X[ev],p[ev],c)['pred_a05']
        r=D.groupby(grp).pred.agg(verdict).reset_index(); r['model'],r['seed'],r['cal']='M-TF_ctx',s,cm; rows.append(r)
R=pd.concat(rows,ignore_index=True); R.to_csv(HERE/'ai_segment_verdicts_run2.csv',index=False)
# v4 on each segment's nominal 42 s interval, frozen run-2 context (emulated GM identities kept for v4)
spec=importlib.util.spec_from_file_location('decision_rule_v4',HERE/'decision_rule_v4.py'); v4=importlib.util.module_from_spec(spec); spec.loader.exec_module(v4)
spec=importlib.util.spec_from_file_location('ptp_deep_extract',HERE/'ptp_deep_extract.py'); ext=importlib.util.module_from_spec(spec); spec.loader.exec_module(ext)
ctx=json.load(open(HERE/'context_b.json')); V=[]
segs=W.loc[ev,['slice','run_id','seg']].drop_duplicates()
cache={}
for sl,rid,sg in segs.itertuples(index=False):
    if sl not in cache:
        rr=list(csv.DictReader(open(HERE/f'deep/{sl}.csv'))); rr.sort(key=lambda r:int(r['capture_ts_ns'])); cache={sl:(rr,[int(r['capture_ts_ns']) for r in rr])}
    rr,ts=cache[sl]; a=ts[0]+int(sg*42e9); b=a+int(42e9); sub=rr[bisect.bisect_left(ts,a):bisect.bisect_left(ts,b)]
    tmp=tempfile.NamedTemporaryFile('w',suffix='.csv',delete=False,newline=''); w=csv.DictWriter(tmp,fieldnames=ext.COLUMNS,extrasaction='ignore'); w.writeheader(); w.writerows(sub); tmp.close()
    v,h,why,_=v4.decide_v2(tmp.name,ctx); os.unlink(tmp.name); V.append(dict(run_id=rid,v4=v,v4_hint=h))
V=pd.DataFrame(V); V.to_csv(HERE/'v4_segment_verdicts_run2.csv',index=False)
# fusion table (lead-in calibration)
L=R[R.cal=='lead-in']
tf=L[L.model=='M-TF_ctx'].groupby('run_id').pred.apply(lambda s:(s=='ATTACK').sum()>=3).rename('tf_attack')
gb=L[(L.model=='M-GBT_ctx')].set_index('run_id').pred.rename('gbt')
base=W.loc[ev,grp].drop_duplicates().set_index('run_id').join(V.set_index('run_id')).join(tf).join(gb).reset_index()
base['a_v4']=base.v4=='ATTACK'; base['b_or']=base.a_v4|base.tf_attack
base=base.sort_values(['slice','seg']); base['prev_or']=base.groupby('slice').b_or.shift(1).fillna(False).astype(bool); base['c_2seg']=base.b_or&base.prev_or
base.to_csv(HERE/'fusion_segments_run2.csv',index=False)
def grpname(r): return r.cls if r.truth_label=='ATTACK' else ('pre-event' if r.part=='pre' else r.cls)
base['group']=base.apply(grpname,axis=1)
out=[]
for gname,x in base.groupby('group'):
    t=x.truth_label.iloc[0]; n=len(x)
    o=dict(group=gname,truth=t,segments=n,v4_ATTACK=x.a_v4.mean(),v4_UNKNOWN=(x.v4=='UNKNOWN').mean(),
           MTF3of5_ATTACK=x.tf_attack.mean(),GBT_ATTACK=(x.gbt=='ATTACK').mean(),GBT_UNKNOWN=(x.gbt=='UNKNOWN').mean(),
           fusion_b=x.b_or.mean(),fusion_c=x.c_2seg.mean())
    for s in range(5):
        y=L[(L.model=='M-TF_ctx')&(L.seed==s)&(L.run_id.isin(x.run_id))]; o[f'tf{s}_A']=(y.pred=='ATTACK').mean(); o[f'tf{s}_U']=(y.pred=='UNKNOWN').mean()
    out.append(o)
S=pd.DataFrame(out); S.to_csv(HERE/'secondary_summary_run2.csv',index=False)
pd.set_option('display.width',250,'display.max_columns',40); print(S.round(3).to_string(index=False))
print('M-GBT_ctx seed max |p| difference on Run 2 windows:',gbt_seed_maxdiff)
print('commissioning windows:',int(comm.sum()),'evaluated windows:',int(ev.sum()),'segments:',len(base))
