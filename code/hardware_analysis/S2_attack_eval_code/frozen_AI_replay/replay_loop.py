"""Offline replay of the recovery loop's DETECT->LOCALISE->DECIDE logic on recorded hardware captures.
Rule: frozen decision_rule_v4.decide_v2 (hash-checked) on 6 s windows every EVAL s; persistence 2-of-3;
localisation by SOURCE MAC/identity against hardware provisioning (no per-port ingress tagging in this capture).
No action is executed; outputs are the decisions the loop WOULD have taken and when."""
import csv, json, os, sys, io, collections, importlib.util, hashlib, bisect, tempfile
def load(n):
    s=importlib.util.spec_from_file_location(n,n+'.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
assert hashlib.sha256(open('decision_rule_v4.py','rb').read()).hexdigest().startswith('41a1c978')
v4=load('decision_rule_v4'); ext=load('ptp_deep_extract')
ctx=json.load(open('context_b_emul.json'))
PROV={'2c58b9943fba':('master',{'2c58b9fffe943fba'}),'1c697acbdcd4':('client',{'1c697afffecbdcd4'})}
MASTER_MSGS={'Sync','Follow_Up','Delay_Resp','Announce'}
def localise(rows):
    viol=collections.Counter()
    for r in rows:
        src=r.get('eth_src',''); sid=r.get('source_clock_identity','')
        if src not in PROV: viol[(src,'unprovisioned source')]+=1; continue
        role,ids=PROV[src]
        if role=='client' and r.get('message_type') in MASTER_MSGS: viol[(src,'client sends master msgs')]+=1
        elif sid and sid not in ids and r.get('message_type')!='Delay_Req': viol[(src,'identity not provisioned for source')]+=1
    return viol
def replay(name,eval_s,win_s=6.0):
    rows=list(csv.DictReader(open(f'deep/{name}.csv'))); rows.sort(key=lambda r:int(r['capture_ts_ns']))
    ts=[int(r['capture_ts_ns']) for r in rows]; t0=ts[0]; te=ts[-1]
    hist=collections.deque(maxlen=3); out=[]; acted=False
    tmp=tempfile.NamedTemporaryFile('w',suffix='.csv',delete=False); tmp.close()
    t=t0+int(win_s*1e9)
    while t<=te:
        sub=rows[bisect.bisect_left(ts,t-int(win_s*1e9)):bisect.bisect_left(ts,t)]
        with open(tmp.name,'w',newline='') as fh:
            w=csv.DictWriter(fh,fieldnames=ext.COLUMNS,extrasaction='ignore'); w.writeheader(); w.writerows(sub)
        v,h,why,ev=v4.decide_v2(tmp.name,ctx); hist.append(v)
        rel=(t-t0)/1e9; dec='TOLERATE' if v=='BENIGN' else ('ESCALATE' if v=='UNKNOWN' else 'pending')
        if v=='ATTACK' and sum(x=='ATTACK' for x in hist)>=2:
            vio=localise(sub); masters=[s for (s,_) in vio if s in PROV and PROV[s][0]=='master']
            nonprov=[s for (s,_) in vio if s not in PROV or PROV[s][0]!='master']
            dec=f"ISOLATE {sorted(set(nonprov))}" if nonprov else 'ESCALATE (safety guard: only provisioned master implicated)'
        out.append(dict(slice=name,t_rel=round(rel,1),verdict=v,hint=h,decision=dec))
        t+=int(eval_s*1e9)
    os.unlink(tmp.name); return out
if __name__=='__main__':
    name,eval_s=sys.argv[1],float(sys.argv[2])
    with open(f'replay/{name}.jsonl','w') as f:
        for r in replay(name,eval_s): f.write(json.dumps(r)+'\n')
