import pandas as pd, numpy as np, json
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest
from sklearn.preprocessing import RobustScaler
F=pd.read_csv('out/window_features_5s.csv'); F=F[F.label!='exclude'].reset_index(drop=True)
NET=['n_src','gm_sync','gm_fup','gm_ann','gm_dresp','sl_dreq','oth_sync','oth_ann','oth_dreq','bad','ann_foreign_gm','ann_utc_ne37','ann_flags_nz','ann_prio_min']
VIC=['sl_absoff_max','sl_absoff_med','sl_mpd','sl_nonslave','sl_foreign_gm','sl_rx_sync','sl_rx_ann','sl_rx_dreq']
# victim features: log-scale offsets
F['sl_absoff_max']=np.log10(F.sl_absoff_max+1); F['sl_absoff_med']=np.log10(F.sl_absoff_med+1); F['sl_mpd']=np.log10(F.sl_mpd.abs()+1)
CLS=['a1_forged_sync','a2_fake_gm','a3_flood','c2_malformed','c3_wholesecond']
res={}
def summarize(name,y_true_lab,flag,F_):
    out={}
    for c in CLS: out[c]=round(float(flag[(y_true_lab==c).values].mean()),3)
    b=(y_true_lab=='benign').values
    out['benign_FPR']=round(float(flag[b].mean()),4); out['n_benign']=int(b.sum())
    # run-level: an attack run detected if any inj window flagged; benign null run false alarm if any window flagged
    res[name]=out; print(name,out)
# E1 one-class anomaly detector (trained on benign only), leave-one-repeat-out
for fs_name,fs in [('NET',NET),('VICTIM',VIC),('NET+VICTIM',NET+VIC)]:
    flag=np.zeros(len(F),bool)
    for rep in ['r1','r2','r3']:
        tr=F[(F.rep!=rep)&(F.label=='benign')]; te=F.rep==rep
        sc=RobustScaler().fit(tr[fs]); 
        iso=IsolationForest(n_estimators=300,random_state=0).fit(sc.transform(tr[fs]))
        s_tr=-iso.score_samples(sc.transform(tr[fs])); thr=np.quantile(s_tr,0.995)
        flag[te.values]=(-iso.score_samples(sc.transform(F.loc[te,fs]))>thr)
    summarize(f'E1_oneclass_IF_{fs_name}',F.label,flag,F)
# E2 supervised multiclass HGB, leave-one-repeat-out
for fs_name,fs in [('NET',NET),('VICTIM',VIC),('NET+VICTIM',NET+VIC)]:
    pred=np.empty(len(F),object)
    for rep in ['r1','r2','r3']:
        tr=F[F.rep!=rep]; te=F.rep==rep
        clf=HistGradientBoostingClassifier(random_state=0).fit(tr[fs],tr.label); pred[te.values]=clf.predict(F.loc[te,fs])
    acc={c:round(float((pred[(F.label==c).values]==c).mean()),3) for c in CLS}
    acc['benign_FPR']=round(float((pred[(F.label=='benign').values]!='benign').mean()),4)
    res[f'E2_supervised_HGB_{fs_name}_exactclass']=acc; print('E2',fs_name,acc)
# E3 open-set: binary attack-vs-benign HGB trained without one class; test held-out class on held-out repeat
for fs_name,fs in [('NET',NET),('VICTIM',VIC),('NET+VICTIM',NET+VIC)]:
    out={}
    for hold in CLS:
        det=[];fp=[]
        for rep in ['r1','r2','r3']:
            tr=F[(F.rep!=rep)&(F.label!=hold)]; te=F[(F.rep==rep)&F.label.isin([hold,'benign'])]
            clf=HistGradientBoostingClassifier(random_state=0).fit(tr[fs],tr.label!='benign')
            p=clf.predict(te[fs]); det.append(p[(te.label==hold).values].mean()); fp.append(p[(te.label=='benign').values].mean())
        out[hold]=round(float(np.mean(det)),3); out['FPR_when_'+hold+'_held']=round(float(np.mean(fp)),4)
    res[f'E3_openset_HGB_{fs_name}']=out; print('E3',fs_name,out)
json.dump(res,open('out/detection_results.json','w'),indent=1)
# E1b one-class learned envelope (per-feature benign bounds), and kNN distance with floored scaling — leave-one-repeat-out
from sklearn.neighbors import NearestNeighbors
for fs_name,fs in [('NET',NET),('VICTIM',VIC),('NET+VICTIM',NET+VIC)]:
    fe=np.zeros(len(F),bool); fk=np.zeros(len(F),bool)
    for rep in ['r1','r2','r3']:
        tr=F[(F.rep!=rep)&(F.label=='benign')][fs]; te=(F.rep==rep).values
        lo=tr.quantile(0.0005); hi=tr.quantile(0.9995); span=(hi-lo).clip(lower=1e-9)
        X=F.loc[te,fs]
        fe[te]=((X<lo-0.1*span-1e-6)|(X>hi+0.1*span+1e-6)).any(axis=1).values
        mu=tr.median(); sd=(tr.quantile(.75)-tr.quantile(.25)).clip(lower=0.5)  # floor avoids zero-variance blindness
        Z=(tr-mu)/sd; nn=NearestNeighbors(n_neighbors=6).fit(Z.values)
        dtr=nn.kneighbors(Z.values)[0][:,-1]; thr=np.quantile(dtr,0.995)
        fk[te]=nn.kneighbors(((X-mu)/sd).values,n_neighbors=5)[0][:,-1]>thr
    summarize(f'E1b_oneclass_envelope_{fs_name}',F.label,fe,F)
    summarize(f'E1c_oneclass_kNN_{fs_name}',F.label,fk,F)
json.dump(res,open('out/detection_results.json','w'),indent=1)
