# VICTIM symptom detector on PC3 pmc (PC3 clock). Units: 42 s segments of pre-event (0-294 s) and event window (inj_start..+126 s).
import re, csv, numpy as np, pandas as pd
from common import *
def parse(path):
    R=[]
    for b in open(path).read().split('### ')[1:]:
        t=float(b.split('\n',1)[0]); ps=re.search(r'portState\s+(\S+)',b); gm=re.search(r'grandmasterIdentity\s+(\S+)',b); off=re.search(r'offsetFromMaster\s+(\S+)',b)
        R.append((t,ps.group(1) if ps else None,gm.group(1) if gm else None,float(off.group(1)) if off else np.nan))
    return pd.DataFrame(R,columns=['t','state','gm','off']).sort_values('t')
def run(logdir,prov,label):
    P=parse(f'{logdir}/pmc_glab-System-Product-Name.log'); ts=P.t.to_numpy()
    bad=((P.state!='SLAVE')|(~P.gm.isin(prov))|(P.off.abs()>110000)).to_numpy()
    M={r[2]:float(r[0]) for r in csv.reader(open(f'{logdir}/events.csv'))}
    trials=sorted({k[:-len('_inj_start')] for k in M if k.endswith('_inj_start') and 'leadin' not in k})
    out=[]
    for tr in trials:
        base=re.sub(r'_r\d_(ON|OFF)$','',tr); attack=base.split('_')[0] in('a1','a2','a3','c3','c2')
        for part,a0,n in [('pre',M[tr+'_start'],7),('inj',M[tr+'_inj_start'],3)]:
            for s in range(n):
                a=a0+42*s; nb=0
                for w in range(7):
                    i,j=np.searchsorted(ts,[a+6*w,a+6*w+6]); nb+= bad[i:j].sum()>=2
                pred='ATTACK' if nb>=2 else 'BENIGN'
                truth='ATTACK' if (attack and part=='inj') else 'BENIGN'
                grp=base if part=='inj' else 'pre-event'
                out.append(dict(run=label,unit=f'{tr}#{part}{s}',grp=grp,arm=tr[-3:].strip('_'),truth_label=truth,pred=pred))
    return pd.DataFrame(out)
R2=run('/tmp/r2/logs',{'2c58b9.fffe.943fba'},'R2'); R1=run('/tmp/r1/logs',{'2c58b9.fffe.943fba','8cdcd4.fffe.541d1f'},'R1')
D=pd.concat([R1,R2]); D.to_csv('out/victim_segments.csv',index=False)
for (r,arm),x in D.groupby(['run','arm']):
    print(r,arm); print(x.groupby('grp').pred.apply(lambda s:f"{(s=='ATTACK').sum()}/{len(s)}").to_string())
