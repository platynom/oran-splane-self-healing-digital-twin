import sys, os, json, csv, bisect, tempfile, importlib.util, pickle, numpy as np, pandas as pd
sys.path.insert(0,'/home/claude/ai2/run2')
from ptp_features_v2 import extract_window_features_v2, CausalRunTracker, CORE_FEATURES_V2, CONTEXT_FEATURES_V2
import rule_all as RA
ctxw=json.load(open('/home/claude/ai2/run2/context_b.json')); ctxw['emulated_gm_identities']=[]
ctx4=json.load(open('/home/claude/ai2/run2/context_b.json'))
def load(n,p):
    s=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
v4=load('decision_rule_v4b','/home/claude/ai2/run2/decision_rule_v4.py'); ext=load('ptp_deep_extract','/home/claude/ai2/run2/ptp_deep_extract.py')
PROV={'2c58b9943fba','1c697acbdcd4'}
def d4(rows):
    dr=[r for r in rows if r['message_type']=='Delay_Req']; un=[r for r in dr if r['eth_src'].replace(':','').lower() not in PROV]
    return len(dr)>0 and len(un)/len(dr)>0.01 and len(un)>=10
def windows_and_rule(deep, rows=None, seg_rule=True):
    if rows is None: rows=list(csv.DictReader(open(deep)))
    rows.sort(key=lambda r:int(r['capture_ts_ns'])); ts=[int(r['capture_ts_ns']) for r in rows]
    t0,te=ts[0],ts[-1]; tr=CausalRunTracker(ctxw['gm_allowlist']); W=[]; S=[]
    for w in range(int((te-t0)/6e9)):
        a=t0+int(w*6e9); b=t0+int((w+1)*6e9); sub=rows[bisect.bisect_left(ts,a):bisect.bisect_left(ts,b)]
        f,seq,idm=extract_window_features_v2(sub,a,b,te,ctxw,tracker=tr); f['win_idx']=w; f['seg']=w//7; f['t_end']=b/1e9
        f['d4']=d4(sub); W.append(f); S.append(seq)
    W=pd.DataFrame(W); n=W.groupby('seg').win_idx.transform('count'); keep=(n>=5).values
    R=[]
    if seg_rule:
      for sg in sorted(W[keep].seg.unique()):
        a=t0+int(sg*42e9); b=a+int(42e9); sub=rows[bisect.bisect_left(ts,a):bisect.bisect_left(ts,b)]
        tmp=tempfile.NamedTemporaryFile('w',suffix='.csv',delete=False,newline=''); wr=csv.DictWriter(tmp,fieldnames=ext.COLUMNS,extrasaction='ignore'); wr.writeheader(); wr.writerows(sub); tmp.close()
        v,h,why,_=v4.decide_v2(tmp.name,ctx4); F,base=RA.fired(tmp.name,ctx4); os.unlink(tmp.name)
        nd=int(W[(W.seg==sg)].d4.sum())
        if nd>=2: F=set(F)|{'D4_flood'}
        R.append(dict(seg=sg,v4=v,v5='ATTACK' if (v=='ATTACK' or nd>=2) else v,fired=sorted(F),base=base,
                      srcs=sorted({r['eth_src'].lower() for r in sub})))
    return W[keep].reset_index(drop=True),np.stack(S)[keep],pd.DataFrame(R)
def cache(deep,out):
    if os.path.exists(out): return out
    W,S,R=windows_and_rule(deep); pickle.dump(dict(W=W,S=S,R=R),open(out,'wb')); return out
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    jobs=[l.split('\t') for l in open(sys.argv[1]).read().split('\n') if l]
    os.makedirs('cache',exist_ok=True)
    with ProcessPoolExecutor(int(sys.argv[2]) if len(sys.argv)>2 else 1) as ex:
        for o in ex.map(cache,[j[0] for j in jobs],[j[1] for j in jobs]): print(o,flush=True)
