import numpy as np, pandas as pd, glob, os
from tstf import *
CAP='/home/claude/bench/data/software_detection_168runs/corrected_final/cap'
II=pd.read_csv(A+'data/injection_intervals.csv').set_index('run_id')
d1=load_d1()
runs={}
for rid in d1.run_id.unique():
    import glob as _g; d=load_deep(_g.glob(f'{CAP}/{rid}/*.dn.deep.csv')[0]); t0=d.capture_ts_ns.iloc[0]; rel=(d.capture_ts_ns-t0)/1e9
    w=(rel//6).astype(int).to_numpy(); r=II.loc[rid]
    mal=((r.truth_label=='ATTACK')&(rel>=r.t_inj_start_s)&(rel<=r.t_inj_end_s)).to_numpy(float) if r.truth_label=='ATTACK' else np.zeros(len(d))
    runs[rid]=(d,mal,w)
print('loaded',len(runs),flush=True)
rows=[]
scen=d1.groupby('run_id').scenario.first(); truth=d1.groupby('run_id').truth_label.first()
for nomac in [False,True]:
  name='TS-TF'+('-noMAC' if nomac else '')
  for held in sorted(scen.unique()):
    trn=[r for r in runs if scen[r]!=held and truth[r]!='UNKNOWN']; tst=[r for r in runs if scen[r]==held]
    vs=Vocab().fit(pd.concat([runs[r][0].src for r in trn]).unique()); vd=Vocab().fit(pd.concat([runs[r][0].dst for r in trn]).unique())
    Xs,ys=[],[]
    for r in trn:
        d,mal,w=runs[r]; F=feats(d,vs,vd)
        if nomac: F[:,:2]=0
        X,y,_=windows(F,mal,w,4); Xs.append(X); ys.append(y)
    m=train(np.concatenate(Xs),np.concatenate(ys),epochs=3,maxn=120000)
    U=[]
    for r in tst:
        d,mal,w=runs[r]; F=feats(d,vs,vd)
        if nomac: F[:,:2]=0
        X,_,wi=windows(F,mal,w,4); p=predict(m,X)>=0.5
        K=pd.DataFrame({'w':wi,'p':p}); K=K[K.w<5]; wv=K.groupby('w').p.mean().ge(0.5)
        U.append(dict(unit=r,grp=held,truth_label=truth[r],pred=agg(np.where(wv.values,'ATTACK','BENIGN'))))
    rows+=summarize(pd.DataFrame(U),name,'P1'); print(name,held,flush=True)
pd.DataFrame(rows).to_csv('out/p1_tstf.csv',index=False)
