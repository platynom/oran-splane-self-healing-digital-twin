import numpy as np, pandas as pd, sys
from tstf import *
s2=load_s2(); r2=load_r2()
def slice_pk(path,sl,cls,part):
    d=load_deep(path); t0=d.capture_ts_ns.iloc[0]; w=((d.capture_ts_ns-t0)//6_000_000_000).to_numpy(int)
    mal=np.zeros(len(d))
    if part=='inj' and cls not in('null_switch',):
        mal=((d.src==ATT)|((d.message_type=='Announce')&(pd.to_numeric(d.current_utc_offset,errors='coerce')==0))|(pd.to_numeric(d.message_type_raw,errors='coerce')==15)).to_numpy(float)
    return d,mal,w
def build(W,deepdir):
    P={}
    for sl,g in W.groupby('slice'):
        P[sl]=slice_pk(f'{deepdir}/{sl}.csv',sl,g.cls.iloc[0],g.part.iloc[0])
    return P
t=time.time(); PS2=build(s2,'/home/claude/bench/s2/deep'); PR2=build(r2,'/home/claude/ai2/run2/deep'); print('loaded',time.time()-t,flush=True)
vs=Vocab().fit(pd.concat([d.src for d,_,_ in PS2.values()]).unique()); vd=Vocab().fit(pd.concat([d.dst for d,_,_ in PS2.values()]).unique())
def mk(P,W,train,nomac,cls_excl=None):
    Xs,ys,keys=[],[],[]
    for sl,(d,mal,w) in P.items():
        g=W[W.slice==sl]
        if cls_excl and g.cls.iloc[0]==cls_excl: continue
        F=feats(d,vs,vd)
        if nomac: F[:,0]=0; F[:,1]=0
        stride=(4 if g.part.iloc[0]=='inj' else 32) if train else 16
        X,y,wi=windows(F,mal,w,stride); Xs.append(X); ys.append(y); keys.append(pd.DataFrame({'slice':sl,'win_idx':wi}))
    return np.concatenate(Xs),np.concatenate(ys),pd.concat(keys,ignore_index=True)
def unit_verdicts(m,P,W,nomac):
    X,_,K=mk(P,W,False,nomac); K['p']=predict(m,X)>=0.5
    wv=K.groupby(['slice','win_idx']).p.mean().ge(0.5).map({True:'ATTACK',False:'BENIGN'}).rename('wp').reset_index()
    D=W.merge(wv,on=['slice','win_idx'],how='left'); D['wp']=D.wp.fillna('BENIGN')
    return D.groupby(['unit','grp','truth_label']).wp.agg(agg).rename('pred').reset_index()
rows=[]
for nomac in [False,True]:
    name='TS-TF'+('-noMAC' if nomac else '')
    X,y,_=mk(PS2,s2,True,nomac); t=time.time(); m=train(X,y); print(name,'trained',len(X),int(y.sum()),round(time.time()-t),flush=True)
    U=unit_verdicts(m,PR2,r2[r2.grp!='leadin'],nomac); rows+=summarize(U,name,'P2')
    for k in ['a1_forged_sync','a2_fake_gm','a3_flood','c3_wholesecond']:
        X,y,_=mk(PS2,s2,True,nomac,cls_excl=k); m=train(X,y)
        Wt=r2[(r2.grp!='leadin')&((r2.cls==k)|(r2.truth_label=='BENIGN'))]
        rows+=[dict(r,heldout=k) for r in summarize(unit_verdicts(m,PR2,Wt,nomac),name,'P3')]
        print(name,'P3',k,flush=True)
pd.DataFrame(rows).to_csv('out/p23_tstf.csv',index=False)
d=pd.DataFrame(rows); d['cell']=d.attack.astype(str)+'/'+d.n.astype(str); print(d[['protocol','method','heldout','group','cell']].to_string() if 'heldout' in d else d.to_string())
