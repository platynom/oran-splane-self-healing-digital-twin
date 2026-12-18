# P1 OWL memory poisoning: attacker first plays a low-rate variant; if that episode is stored as BENIGN (automatic outcome
# oracle when the clock is not harmed - an ASSUMPTION, impact of low-rate variants was not measured), does the memory then hide the full attack?
import numpy as np, pandas as pd, json
from score_variants import windows_of, ml_verdicts, FEAT, MZ, ML, TAU, MED, IQR
def emb(W): E=W.groupby('seg')[FEAT].mean(); return np.clip(np.nan_to_num((E.values-MED)/IQR),-1e3,1e3)
res=[]
for cls,poison_var in [('a1_forged_sync','thin1'),('a1_forged_sync','thin10'),('a2_fake_gm','thin1'),('c3_wholesecond','thin5'),('a3_flood','spoofmac')]:
    P=[]; 
    for r in ['r4','r5','r6'] if cls in('a1_forged_sync','a2_fake_gm') else ['r5']:
        W,S,R=windows_of(f'var/{poison_var}/{cls}_{r}__inj.csv'); P.append(emb(W))
    P=np.vstack(P)
    MZp=np.vstack([MZ,P]); MLp=list(ML)+['BENIGN']*len(P)
    B=MZp[np.array(MLp)=='BENIGN']; D=np.sqrt(((B[:,None]-B[None])**2).sum(-1)); np.fill_diagonal(D,np.inf); taup=float(np.percentile(D.min(1),99))
    for r in ['r1','r2','r3']:
        W,S,R=windows_of(f'var/orig/{cls}_{r}__inj.csv'); Z=emb(W); mtf=ml_verdicts(W,S)['M-TF']
        for i,sg in enumerate(sorted(W.seg.unique())):
            for name,(Mz,Ml,t) in {'clean memory':(MZ,ML,TAU),'poisoned memory':(MZp,MLp,taup)}.items():
                d=np.sqrt(((Mz-Z[i])**2).sum(1)); j=int(d.argmin()); a=mtf[sg]; hit=d[j]<=t
                plain=('BENIGN' if Ml[j]=='BENIGN' else 'ATTACK') if hit else a
                asym=('BENIGN' if Ml[j]=='BENIGN' else 'ATTACK') if (hit and not (Ml[j]=='BENIGN' and a=='ATTACK')) else a
                res.append(dict(cls=cls,poison=poison_var,memory=name,trial=r,seg=sg,owl_plain=plain,owl_asym=asym,nearest=Ml[j],hit=hit))
D=pd.DataFrame(res); D.to_csv('poison_results.csv',index=False)
f=lambda s:f"{(s=='ATTACK').sum()}/{len(s)}"
print(D.groupby(['cls','poison','memory'])[['owl_plain','owl_asym']].agg(f).to_string())
