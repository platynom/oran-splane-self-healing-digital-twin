import csv, glob, json, os, sys, numpy as np, pandas as pd, bisect
sys.path.insert(0,'.')
from ptp_features_v2 import extract_window_features_v2, CausalRunTracker
ctx=json.load(open('context_b.json')); ctx['emulated_gm_identities']=[]   # = context_hw_raw used for S-HW
rows_out=[]; seqs=[]
def label(name):
    run,part=name.split('__'); cls=run.rsplit('_r',1)[0] if run[-3:-1]=='_r' else run.split('_')[0]
    if run.startswith('overnight'): cls='overnight'
    if run.startswith('b2'): cls='b2_cpu_stress'
    if run.startswith('leadin'): cls='leadin'
    truth='ATTACK' if (part=='inj' and cls not in ('null_switch',)) else 'BENIGN'
    if part=='full' and cls not in ('null_switch','overnight','b2_cpu_stress','leadin'): truth='MIXED'
    return run,part,cls,truth
for f in sorted(glob.glob('deep/*.csv')):
    name=os.path.basename(f)[:-4]; run,part,cls,truth=label(name)
    if truth=='MIXED': continue
    rows=list(csv.DictReader(open(f))); rows.sort(key=lambda r:int(r['capture_ts_ns'])); ts=[int(r['capture_ts_ns']) for r in rows]
    t0,te=ts[0],ts[-1]; tr=CausalRunTracker(ctx['gm_allowlist']); nwin=int((te-t0)/6e9)
    for w in range(nwin):
        a=t0+int(w*6e9); b=t0+int((w+1)*6e9)
        sub=rows[bisect.bisect_left(ts,a):bisect.bisect_left(ts,b)]
        feats,seq,idm=extract_window_features_v2(sub,a,b,te,ctx,tracker=tr)
        seg=w//7
        rec=dict(slice=name,run_id=f'{name}#seg{seg}',cls=cls,part=part,truth_label=truth,win_idx=w,seg=seg,id_meta_json=json.dumps(idm,separators=(',',':')))
        rec.update(feats); rows_out.append(rec); seqs.append(seq)
    print(name,nwin,flush=True)
df=pd.DataFrame(rows_out)
# keep segments with >=5 windows
n=df.groupby('run_id').win_idx.transform('count'); df=df[n>=5].reset_index(drop=True)
df.to_parquet('windows_v2.parquet',index=False); np.savez_compressed('seq_v2.npz',seq=np.stack(seqs)[n.values>=5])
print(df.groupby(['cls','part','truth_label']).run_id.nunique())
