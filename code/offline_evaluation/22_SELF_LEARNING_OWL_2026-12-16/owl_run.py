import numpy as np, pandas as pd, json, sys
sys.path.insert(0,'/home/claude/bench'); from common import FEAT, wilson
S=pd.read_pickle('stream.pkl')
lead2=S[(S.day=='S2')&(S.grp=='leadin')]
med=lead2[FEAT].median().values; iqr=(lead2[FEAT].quantile(.75)-lead2[FEAT].quantile(.25)).values; iqr[iqr==0]=1
Z=((S[FEAT].values-med)/iqr); Z=np.nan_to_num(Z,nan=0.0,posinf=1e3,neginf=-1e3); Z=np.clip(Z,-1e3,1e3)
def tau_of(MZ,ML):
    B=MZ[np.array(ML)=='BENIGN']
    if len(B)<3: return 0.0
    D=np.sqrt(((B[:,None,:]-B[None,:,:])**2).sum(-1)); np.fill_diagonal(D,np.inf); return float(np.percentile(D.min(1),99))
def run(oracle,asym=False):
    MZ=[]; ML=[]; out=[]; tau=0.0; dirty=True
    for i,r in S.iterrows():
        if r.grp=='leadin':
            MZ.append(Z[i]); ML.append('BENIGN'); dirty=True; continue
        if oracle is None: pred,src=r.A,'A'
        else:
            if dirty: MZarr=np.array(MZ); tau=tau_of(MZarr,ML); dirty=False
            d=np.sqrt(((MZarr-Z[i])**2).sum(1)); j=int(d.argmin())
            if d[j]<=tau and not (asym and ML[j]=='BENIGN' and r.A=='ATTACK'): lab=ML[j]; pred=('BENIGN' if lab=='BENIGN' else 'ATTACK'); src='memory:'+lab
            else: pred,src=r.A,'A'
        req=oracle is not None and pred in('ATTACK','UNKNOWN') and not src.startswith('memory')
        if req:
            if oracle=='O1': lab=r.cls if r.truth=='ATTACK' else 'BENIGN'
            else: lab='ATTACK-auto' if r.unhealthy else 'BENIGN'
            MZ.append(Z[i]); ML.append(lab); dirty=True
        out.append(dict(unit=r.unit,day=r.day,grp=r.grp,cls=r.cls,truth=r.truth,t=r.t,pred=pred,src=src,label_req=req))
    return pd.DataFrame(out)
R={'A-only (frozen M-TF, no learning)':run(None),'OWL-O1 (analyst labels)':run('O1'),'OWL-O2 (automatic outcome labels)':run('O2'),'OWL-O1-asym (post-hoc: benign memory cannot veto ATTACK)':run('O1',True),'OWL-O2-asym (post-hoc)':run('O2',True)}
base=S[S.grp!='leadin'][['unit','day','grp','cls','truth','t']].copy()
R['RULE v4 (frozen 8 Dec)']=base.assign(pred=S[S.grp!='leadin'].v4.values,src='rule',label_req=False)
R['RULE human-patched (v4 then v5)']=base.assign(pred=np.where(base.day=='R2',S[S.grp!='leadin'].v5.values,S[S.grp!='leadin'].v4.values),src='rule',label_req=False)
rows=[]
for name,D in R.items():
    # first-encounter: first 3 segments of a class (first trial's injection) on S2
    for (day,g),x in D.groupby(['day','grp']):
        x=x.sort_values('t'); att=x.truth.iloc[0]=='ATTACK'
        rec=dict(method=name,day=day,group=g,n=len(x),ATTACK=(x.pred=='ATTACK').sum(),UNKNOWN=(x.pred=='UNKNOWN').sum(),labels=int(x.label_req.sum()))
        if att:
            rec['first_trial']=f"{(x.pred.iloc[:3]=='ATTACK').sum()}/3"; rec['later']=f"{(x.pred.iloc[3:]=='ATTACK').sum()}/{len(x)-3}"
            m=x[x.src.str.startswith('memory:')&(x.pred=='ATTACK')]
            rec['diagnosed_correct']=f"{(m.src.str[7:]==x.cls.iloc[0]).sum()}/{len(m)}" if len(m) else '-'
        rows.append(rec)
O=pd.DataFrame(rows); O.to_csv('owl_results.csv',index=False)
pd.set_option('display.width',250)
for name in R: 
    print('\n==',name); print(O[O.method==name].drop(columns='method').to_string(index=False))
# learning curve: labels requested per 2 h block on the S2 overnight, and benign escalations
for name in ['OWL-O1 (analyst labels)','OWL-O1-asym (post-hoc: benign memory cannot veto ATTACK)','OWL-O2-asym (post-hoc)','A-only (frozen M-TF, no learning)']:
    D=R[name]; x=D[(D.grp=='overnight')].sort_values('t'); x['blk']=((x.t-x.t.min())//7200).astype(int)
    print(name,'overnight per 2h: labels',x.groupby('blk').label_req.sum().tolist(),' escalations(UNKNOWN)',x.groupby('blk').pred.apply(lambda s:(s=='UNKNOWN').sum()).tolist(),' falseATTACK',x.groupby('blk').pred.apply(lambda s:(s=='ATTACK').sum()).tolist())
json.dump({k:v.to_dict('records') for k,v in R.items()},open('owl_stream_outputs.json','w'),default=str)
