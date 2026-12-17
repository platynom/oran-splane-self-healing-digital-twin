import pandas as pd,numpy as np,json,re
from statsmodels.stats.contingency_tables import mcnemar
def wilson(k,n):
    if n==0: return (0,0,0)
    z=1.96; p=k/n; d=1+z*z/n; c=(p+z*z/2/n)/d; h=z*np.sqrt(p*(1-p)/n+z*z/4/n/n)/d; return p,max(0,c-h),min(1,c+h)
D=pd.read_csv('wp1_segments.csv')
def A(x): return (x=='ATTACK').astype(int)
print("=== H1: hybrid_blind vs rule_blind, paired per attack segment (McNemar), by class and pooled ===")
rows=[];pool=D[(D.arm=='blind')&(D.variant!='BENIGN')]
for cls in list(D.cls.unique())+['POOLED']:
    X=pool if cls=='POOLED' else pool[pool.cls==cls]
    if len(X)==0: continue
    h=A(X.hybrid_blind); r=A(X.rule_blind)
    b=int(((h==1)&(r==0)).sum()); c=int(((h==0)&(r==1)).sum())
    tb=mcnemar([[0,b],[c,0]],exact=True) if (b+c)>0 else None
    # cluster bootstrap by trial-file for detection diff
    files=X.file.unique(); rng=np.random.default_rng(0); diffs=[]
    g={f:X[X.file==f] for f in files}
    for _ in range(10000):
        s=rng.choice(files,len(files),replace=True); xs=pd.concat([g[f] for f in s])
        diffs.append(A(xs.hybrid_blind).mean()-A(xs.rule_blind).mean())
    lo,hi=np.percentile(diffs,[2.5,97.5])
    rows.append(dict(cls=cls,n=len(X),rule_blind=round(r.mean(),3),hybrid_blind=round(h.mean(),3),
        hyb_gt_rule=b,rule_gt_hyb=c,mcnemar_p=round(tb.pvalue,4) if tb else None,diff_CI=f"[{lo:+.2f},{hi:+.2f}]"))
S=pd.DataFrame(rows);import sys;pd.set_option('display.width',200);print(S.to_string(index=False))
# Holm across the 5 class hypotheses
cl=S[S.cls!='POOLED'].dropna(subset=['mcnemar_p']).sort_values('mcnemar_p'); m=len(cl)
cl['holm_p']=[min(1,(m-i)*p) for i,p in enumerate(cl.mcnemar_p)]; print('\nHolm-adjusted:'); print(cl[['cls','mcnemar_p','holm_p']].to_string(index=False))
# WP2 false-action rate: see wp2_benign_hours.py
