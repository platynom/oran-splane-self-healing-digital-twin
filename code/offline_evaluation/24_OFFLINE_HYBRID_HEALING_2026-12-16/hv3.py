"""Healer v3 offline replay = healer v2 (rule path, unchanged) + ML path (M-TF / OWL) with source-agnostic action."""
import sys, os, json, csv, argparse, pickle, numpy as np, pandas as pd
sys.path.insert(0,'/home/claude/improve/healer_v2'); import healer_v2 as V; H=V.H
import feat, ml
class Mem:
    def __init__(s): s.ev=[]
    def __call__(s,kind,t_epoch=None,**kw): s.ev.append(dict(kind=kind,t=t_epoch,**kw))
def v2_replay(deep,label):
    log=Mem(); h=V.HealerV2(argparse.Namespace(mode='act',run='run2',iface='lo',label=label),log,actions_mock=True); h.run_replay(deep)
    return h,log.ev
def protected_rows(deep,h,ev):
    """rows that pass the v2 shield and, while isolated, the source allowlist = what the protected client sees"""
    rows=list(csv.DictReader(open(deep))); rows.sort(key=lambda r:int(r['capture_ts_ns']))
    iv=[]; a=None
    for e in ev:
        if e['kind']=='XDP_ATTACH' and e.get('ok'): a=e['t']
        if e['kind']=='RELEASE' and a is not None: iv.append((a,e['t'])); a=None
    if a is not None: iv.append((a,1e30))
    out=[]
    for r in rows:
        if V.l2_drop(r): continue
        t=int(r['capture_ts_ns'])/1e9
        if any(x<=t<y for x,y in iv) and H.norm_mac(r.get('eth_src')) not in h.inventory: continue
        out.append(r)
    return out,iv
def gates(mt,ow):
    n=len(mt); A=np.array(mt); O=np.array([o=='ATTACK' for o in ow])
    def k_of_7(x): return np.array([x[max(0,i-6):i+1].sum()>=2 for i in range(n)])
    def consec(x,k=3): return np.array([i>=k-1 and x[i-k+1:i+1].all() for i in range(n)])
    return {'v3-any':(k_of_7(A|O),A|O),'v3-agree':(k_of_7(A&O),A&O),'v3-persist':(consec(A|O),A|O),
            'v3-mtf':(k_of_7(A),A),'v3-owl':(k_of_7(O),O)}
def ml_actions(tend,fire,alarm,iso_iv):
    acts=[]; hold=None; quiet=0
    for i,t in enumerate(tend):
        isolated=any(x<=t<y for x,y in iso_iv)
        if hold is None:
            if fire[i] and not isolated: hold=t; quiet=0; acts.append(['HOLDOVER',t,None])
        else:
            quiet = 0 if alarm[i] else quiet+1
            if quiet>=5: acts[-1][2]=t; hold=None
    return acts
MS=None; MEM=None
def run(deep,label):
    global MS,MEM
    if MS is None: MS=ml.load_set('orig'); MEM=ml.owl_mem()
    h,ev=v2_replay(deep,label); rows,iv=protected_rows(deep,h,ev)
    W,S,_=feat.windows_and_rule(None,rows=rows,seg_rule=False)
    tf,gb=ml.window_preds(W,S,MS); mt=list((tf=='ATTACK').sum(1)>=3)
    ow=[o[0] for o in ml.owl_causal(W,['ATTACK' if x else 'BENIGN' for x in mt],MEM)]
    G=gates(mt,ow); tend=W.t_end.values
    rec=dict(label=label,deep=deep,iso=iv,
             v2_acts=[dict(kind=e['kind'],t=e['t'],target=e.get('target')) for e in ev if e['kind'] in ('ACT','RELEASE','ESCALATE','SHIELD_BLOCKED','FAST_PATH')],
             win=dict(t=list(tend),mtf=mt,owl=ow),
             v3={g:ml_actions(tend,f,a,iv) for g,(f,a) in G.items()})
    return rec
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    jobs=[l.split('\t') for l in open(sys.argv[1]).read().split('\n') if l]; out=sys.argv[2]
    res=json.load(open(out)) if os.path.exists(out) else {}
    todo=[j for j in jobs if j[1] not in res]
    def one(j): return j[1],run(j[0],j[1])
    with ProcessPoolExecutor(int(sys.argv[3]) if len(sys.argv)>3 else 1) as ex:
        for k,r in ex.map(one,todo):
            res[k]=r; json.dump(res,open(out,'w'),default=float); print(k,{g:len(a) for g,a in r['v3'].items()},flush=True)
