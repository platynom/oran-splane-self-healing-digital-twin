import numpy as np, pandas as pd, json, glob, os, warnings; warnings.filterwarnings('ignore')
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest
from sklearn.neighbors import NearestNeighbors
from common import *
rows=[]
def gbt_fit(X,y,seed=0):
    m=HistGradientBoostingClassifier(random_state=seed,max_iter=200); m.fit(X,y); return m
class OneClass:
    def __init__(s,kind): s.kind=kind
    def fit(s,X):
        s.mu=np.median(X,0); s.sd=np.percentile(X,75,0)-np.percentile(X,25,0); s.sd[s.sd==0]=1; Z=(X-s.mu)/s.sd
        if s.kind=='IF': s.m=IsolationForest(n_estimators=200,random_state=0).fit(Z); sc=-s.m.score_samples(Z)
        elif s.kind=='kNN': s.m=NearestNeighbors(n_neighbors=6).fit(Z); d,_=s.m.kneighbors(Z); sc=d[:,1:].mean(1)
        else:
            s.lo=np.percentile(X,0.05,0); s.hi=np.percentile(X,99.95,0); r=s.hi-s.lo; s.lo2=s.lo-0.1*r; s.hi2=s.hi+0.1*r; sc=s._env(X)
        s.th=np.percentile(sc,99.5) if s.kind!='ENV' else 0.5; return s
    def _env(s,X): return ((X<s.lo2)|(X>s.hi2)).any(1).astype(float)
    def score(s,X):
        Z=(X-s.mu)/s.sd
        if s.kind=='IF': return -s.m.score_samples(Z)
        if s.kind=='kNN': d,_=s.m.kneighbors(Z,n_neighbors=5); return d.mean(1)
        return s._env(X)
    def pred(s,X): return np.where(s.score(X)>s.th,'ATTACK','BENIGN')
def unitpred(W,winpred):
    D=W[['unit','grp','truth_label']].copy(); D['p']=winpred
    return D.groupby(['unit','grp','truth_label']).p.agg(agg).rename('pred').reset_index()
def main():
    # ---------- P1 software LOSO ----------
    d1=load_d1(); d1['grp']=d1.scenario; X=d1[FEAT].to_numpy(float)
    for held in sorted(d1.scenario.unique()):
        te=d1.scenario==held; tr=~te
        trl=tr&d1.train_eligible&d1.truth_label.isin(['ATTACK','BENIGN'])
        yl=(d1.y_train[trl]==1).astype(int)
        if yl.nunique()==2:
            m=gbt_fit(X[trl],yl); wp=np.where(m.predict_proba(X[te])[:,1]>=0.5,'ATTACK','BENIGN')
            rows+=summarize(unitpred(d1[te],wp),'GBT','P1')
        ben=tr&(d1.truth_label=='BENIGN')
        for k in ['IF','kNN','ENV']:
            oc=OneClass(k).fit(X[ben]); rows+=summarize(unitpred(d1[te],oc.pred(X[te])),'ONECLASS-'+k,'P1')
    # rule v3 on D1
    R=[]
    for f in glob.glob('data/software_detection_168runs/corrected_final/cap/*/decision_v3.json'):
        j=json.load(open(f)); rid=os.path.basename(os.path.dirname(f)); R.append(dict(unit=rid,grp=j['scenario'],pred=j['verdict']))
    R=pd.DataFrame(R).merge(d1.groupby('unit').truth_label.first().reset_index(),on='unit'); rows+=summarize(R,'RULE','P1')
    # ours LOSO (reuse, pooled over 5 seeds as reported)
    for mname in ['M_GBT_ctx','M_TF_ctx']:
        p=pd.read_csv(A+f'results/predictions_s_loso_{mname}_run.csv'); p['grp']=p.scenario; p['pred']=p.run_pred
        if mname=='M_TF_ctx':
            q=p.groupby(['run_id','grp','truth_label']).pred.apply(lambda s:'ATTACK' if (s=='ATTACK').sum()>=3 else ('UNKNOWN' if (s=='UNKNOWN').sum()>=3 else 'BENIGN')).rename('pred').reset_index()
            rows+=summarize(q,'OURS-MTF(3of5)','P1')
        else: rows+=summarize(p[p.seed==0],'OURS-MGBT','P1')
    pd.DataFrame(rows).to_csv('out/p1_window_methods.csv',index=False); print('P1 done',len(rows))
    # ---------- P2 / P3 hardware ----------
    s2=load_s2(); r2=load_r2(); s1=load_s1()
    rows=[]
    Xs2=s2[FEAT].to_numpy(float); Xr2=r2[FEAT].to_numpy(float); Xs1=s1[FEAT].to_numpy(float)
    lab=(s2.truth_label=='ATTACK').astype(int)
    m=gbt_fit(Xs2,lab); rows+=summarize(unitpred(r2,np.where(m.predict_proba(Xr2)[:,1]>=0.5,'ATTACK','BENIGN')),'GBT','P2')
    benX=np.vstack([Xs2[s2.truth_label=='BENIGN'],Xs1])
    for k in ['IF','kNN','ENV']:
        oc=OneClass(k).fit(benX); rows+=summarize(unitpred(r2,oc.pred(Xr2)),'ONECLASS-'+k,'P2')
        # commissioning variant: train on R2 lead-in only (15 min target benign)
    for k in ['IF','kNN','ENV']:
        pass
    # P3 open-set: drop class k from S2 training, test on R2 class k + R2 benign
    for k in ['a1_forged_sync','a2_fake_gm','a3_flood','c3_wholesecond']:
        keep=s2.cls!=k; m=gbt_fit(Xs2[keep],lab[keep])
        te=(r2.cls==k)|(r2.truth_label=='BENIGN')
        rows+=[dict(r,heldout=k) for r in summarize(unitpred(r2[te],np.where(m.predict_proba(Xr2[te])[:,1]>=0.5,'ATTACK','BENIGN')),'GBT','P3')]
    pd.DataFrame(rows).to_csv('out/p23_window_methods.csv',index=False); print('P2/P3 done')

if __name__=="__main__": main()
