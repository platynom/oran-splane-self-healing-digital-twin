# Counterfactual context tests (same captures, edited context) - shows what v6 does outside its design point.
import importlib.util, json, glob, collections
s=importlib.util.spec_from_file_location('v6','sw/decision_rule_v3.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
CAP='/home/claude/bench/data/software_detection_168runs/corrected_final/cap'
def run(pattern,edit):
    C=collections.Counter()
    for d in sorted(glob.glob(CAP+'/'+pattern)):
        ctx=json.load(open(d+'/context.json')); edit(ctx); C[m.decide_v2(glob.glob(d+'/*.dn.deep.csv')[0],ctx)[0]]+=1
    return dict(C)
print('B_bc, maintenance window CLOSED     :',run('B_bc_replacement__r*',lambda c:c.update(maintenance_window_open=False)))
rogue='020000fffe0000a8'
import csv
# find A8 rogue identity from evidence
d=sorted(glob.glob(CAP+'/A8_rogue_bc__r1'))[0]; ev=json.load(open(d+'/decision_v3.json'))
print('A8 reasons:',ev['reasons'][:1])
def rogue_id(d):
    rows=list(csv.DictReader(open(glob.glob(d+'/*.dn.deep.csv')[0]))); ctx=json.load(open(d+'/context.json'))
    known=set(ctx['gm_allowlist'])|{ctx['expected_bc_identity']}|set(ctx['expected_client_identities'])
    c=collections.Counter(r['source_clock_identity'] for r in rows if r.get('message_type')=='Announce' and r['source_clock_identity'] not in known)
    return c.most_common(1)[0][0] if c else None
for maint in [False,True]:
    C=collections.Counter()
    for d in sorted(glob.glob(CAP+'/A8_rogue_bc__r*')):
        ctx=json.load(open(d+'/context.json')); rid=rogue_id(d)
        if not rid: C['no-rogue-announce']+=1; continue
        ctx['expected_bc_identity_secondary']=rid; ctx['maintenance_window_open']=maint
        C[m.decide_v2(glob.glob(d+'/*.dn.deep.csv')[0],ctx)[0]]+=1
    print(f'A8 rogue BC spoofing the PROVISIONED replacement id, maintenance {"OPEN" if maint else "CLOSED"}:',dict(C))
