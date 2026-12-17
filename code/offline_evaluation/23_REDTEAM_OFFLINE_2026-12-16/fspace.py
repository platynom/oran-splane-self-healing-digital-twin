# F1 black-box feature-space evasion of M-GBT_ctx (UPPER BOUND: feature edits may not be realisable as packets).
# Greedy: per attack segment, replace features (all 7 windows) by the lead-in median, largest |robust z| first; stop when the
# segment is no longer ATTACK (-> k_noattack) and when it is BENIGN (-> k_benign). M-TF is sequence-based and not attacked this way.
import numpy as np, pandas as pd
from score_variants import windows_of, G, Gc, scoring, LW, lm, segv
cols=G['cols']; L=LW.loc[lm,cols].to_numpy(float); med=np.median(L,0); iqr=np.percentile(L,75,0)-np.percentile(L,25,0); iqr[iqr==0]=1
def verdict(X): return segv(scoring.apply_conformal(X,G['model'].predict_proba(X)[:,1],Gc)['pred_a05'])
out=[]
for cls in ['a1_forged_sync','a2_fake_gm']:
    for r in ['r1','r2','r3']:
        W,S,R=windows_of(f'var/orig/{cls}_{r}__inj.csv')
        for sg in sorted(W.seg.unique()):
            X=W[W.seg==sg][cols].to_numpy(float).copy(); v0=verdict(X)
            order=np.argsort(-np.abs((X.mean(0)-med)/iqr)); k_na=k_b=None; changed=[]
            for k,j in enumerate(order,1):
                X[:,j]=med[j]; changed.append(cols[j]); v=verdict(X)
                if k_na is None and v!='ATTACK': k_na=k; first=list(changed)
                if v=='BENIGN': k_b=k; break
            out.append(dict(cls=cls,trial=r,seg=sg,start=v0,k_to_not_attack=k_na,k_to_benign=k_b,first_features=(first[:5] if k_na else None)))
D=pd.DataFrame(out); D.to_csv('fspace_results.csv',index=False); print(D.to_string())
