# v4 per 42 s segment (frozen) and D4 per 6 s window -> v5 segment verdict; for S2 and R2.
import csv, json, bisect, os, tempfile, importlib.util, numpy as np, pandas as pd
from common import *
def load(n,p):
    s=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
v4=load('decision_rule_v4','/home/claude/ai2/run2/decision_rule_v4.py'); ext=load('ptp_deep_extract','/home/claude/ai2/run2/ptp_deep_extract.py')
PROV={'2c58b9943fba','1c697acbdcd4'}
def d4(rows):
    dr=[r for r in rows if r['message_type']=='Delay_Req']; un=[r for r in dr if r['eth_src'].replace(':','').lower() not in PROV]
    return len(dr)>0 and len(un)/len(dr)>0.01 and len(un)>=10
def run(W,deepdir,ctxfile):
    ctx=json.load(open(ctxfile)); out=[]
    for sl,g in W.groupby('slice'):
        rr=list(csv.DictReader(open(f'{deepdir}/{sl}.csv'))); rr.sort(key=lambda r:int(r['capture_ts_ns'])); ts=[int(r['capture_ts_ns']) for r in rr]
        for (unit,seg),x in g.groupby(['unit','seg']):
            a=ts[0]+int(seg*42e9); b=a+int(42e9); sub=rr[bisect.bisect_left(ts,a):bisect.bisect_left(ts,b)]
            tmp=tempfile.NamedTemporaryFile('w',suffix='.csv',delete=False,newline=''); w=csv.DictWriter(tmp,fieldnames=ext.COLUMNS,extrasaction='ignore'); w.writeheader(); w.writerows(sub); tmp.close()
            v,h,why,_=v4.decide_v2(tmp.name,ctx); os.unlink(tmp.name)
            nd=0
            for k in range(7):
                wa=a+int(k*6e9); wb=wa+int(6e9); nd+=d4(rr[bisect.bisect_left(ts,wa):bisect.bisect_left(ts,wb)])
            out.append(dict(unit=unit,grp=x.grp.iloc[0],truth_label=x.truth_label.iloc[0],v4=v,d4_windows=nd))
    D=pd.DataFrame(out); D['v5']=np.where((D.v4=='ATTACK')|(D.d4_windows>=2),'ATTACK',D.v4); return D
s2=load_s2(); r2=load_r2()
S=run(s2[s2.grp!='leadin'],'/home/claude/bench/s2/deep','/home/claude/ai2/run2/context_b.json'); S['session']='S2'
R=run(r2[r2.grp!='leadin'],'/home/claude/ai2/run2/deep','/home/claude/ai2/run2/context_b.json'); R['session']='R2'
pd.concat([S,R]).to_csv('out/rule_hw_segments.csv',index=False)
for nm,D in [('S2',S),('R2',R)]:
    print(nm); print(D.groupby('grp').agg(n=('unit','size'),v4=('v4',lambda s:(s=='ATTACK').sum()),v4U=('v4',lambda s:(s=='UNKNOWN').sum()),v5=('v5',lambda s:(s=='ATTACK').sum())).to_string())
