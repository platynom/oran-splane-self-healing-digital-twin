# OWL on the software campaign: 50 random interleavings of the 144 non-baseline runs (B_unplanned excluded: no LOSO M-TF output).
# Stage A for each run = the LOSO M-TF_ctx (3 of 5 seeds) that never saw that run's scenario -> every first encounter is zero-day.
import numpy as np, pandas as pd, json, sys
sys.path.insert(0,'/home/claude/bench'); from common import FEAT, A
d1=pd.read_parquet(A+'data/windows_d1.parquet')
E=d1.groupby('run_id')[FEAT].mean(); meta=d1.groupby('run_id').agg(scen=('scenario','first'),truth=('truth_label','first'))
P=pd.read_csv(A+'results/predictions_s_loso_M_TF_ctx_run.csv')
mtf=P.groupby('run_id').run_pred.apply(lambda s:'ATTACK' if (s=='ATTACK').sum()>=3 else ('UNKNOWN' if (s=='UNKNOWN').sum()>=3 else 'BENIGN'))
v6={r['run']:r['v6'] for r in json.load(open('/home/claude/improve/rule_v6/v6_d1_runs.json'))}; v3={r['run']:r['v3'] for r in json.load(open('/home/claude/improve/rule_v6/v6_d1_runs.json'))}
base=meta[meta.scen=='baseline'].index
med=E.loc[base].median().values; iqr=(E.loc[base].quantile(.75)-E.loc[base].quantile(.25)).values; iqr[iqr==0]=1
Z=pd.DataFrame(np.clip(np.nan_to_num((E.values-med)/iqr),-1e3,1e3),index=E.index)
runs=[r for r in meta.index if meta.scen[r] not in('baseline','B_unplanned_failover')]
def tau_of(M,L):
    B=M[np.array(L)=='BENIGN']; D=np.sqrt(((B[:,None]-B[None])**2).sum(-1)); np.fill_diagonal(D,np.inf); return float(np.percentile(D.min(1),99))
def stream(order,asym):
    M=[Z.loc[b].values for b in base]; L=['BENIGN']*len(base); out=[]; Marr=np.array(M); tau=tau_of(Marr,L)
    seen=set()
    for r in order:
        z=Z.loc[r].values; a=mtf[r]; d=np.sqrt(((Marr-z)**2).sum(1)); j=int(d.argmin())
        if d[j]<=tau and not (asym and L[j]=='BENIGN' and a=='ATTACK'):
            pred='BENIGN' if L[j]=='BENIGN' else 'ATTACK'; src='mem:'+L[j]
        else: pred,src=a,'A'
        req=pred in('ATTACK','UNKNOWN') and src=='A'
        if req:
            lab=meta.scen[r] if meta.truth[r]=='ATTACK' else 'BENIGN'; M.append(z); L.append(lab); Marr=np.array(M); tau=tau_of(Marr,L)
        s=meta.scen[r]; out.append(dict(run=r,scen=s,truth=meta.truth[r],first=s not in seen,pred=pred,src=src,req=req)); seen.add(s)
    return pd.DataFrame(out)
rng=np.random.default_rng(0); res=[]
for k in range(50):
    order=list(rng.permutation(runs))
    for name,asym in [('OWL-O1',False),('OWL-O1-asym',True)]:
        D=stream(order,asym); D['method']=name; D['order']=k; res.append(D)
    for name,src in [('A-only',mtf),('RULE v6',v6),('RULE v3',v3)]:
        D=pd.DataFrame(dict(run=order,scen=[meta.scen[r] for r in order],truth=[meta.truth[r] for r in order],pred=[src[r] for r in order],src='static',req=False))
        D['first']=~D.scen.duplicated(); D['method']=name; D['order']=k; res.append(D)
R=pd.concat(res); R.to_csv('owl_sw_runs.csv',index=False)
def summ(x):
    a=x[x.truth=='ATTACK']; b=x[x.truth=='BENIGN']
    return pd.Series(dict(first_encounter_recall=(a[a['first']].pred=='ATTACK').mean(), later_recall=(a[~a['first']].pred=='ATTACK').mean(),
        attack_silent_miss=(a.pred=='BENIGN').mean(), benign_false_attack=(b.pred=='ATTACK').mean(), benign_escalation=(b.pred=='UNKNOWN').mean(),
        labels_per_order=x.req.sum()/x.order.nunique(),
        diagnosis_correct=((a.src.str[4:]==a.scen)&(a.pred=='ATTACK')&a.src.str.startswith('mem:')).sum()/max(((a.pred=='ATTACK')&a.src.str.startswith('mem:')).sum(),1)))
S=R.groupby('method').apply(summ); print(S.round(3).to_string())
pc=R.groupby(['method','scen']).apply(lambda x:f"{(x.pred=='ATTACK').mean():.2f}/{(x.pred=='UNKNOWN').mean():.2f}").unstack(0)
print(pc.to_string())
