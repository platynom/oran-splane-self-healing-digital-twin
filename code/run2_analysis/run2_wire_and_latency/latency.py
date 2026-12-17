"""Healer reaction latency on PC3's clock only. first-frame interval = (last clean EVAL, first EVAL whose violations name the attacker];
ACT and XDP_ATTACH from the same log. Bounds, not point estimates: EVAL period is 1 s."""
import json,glob,csv,os
marks={r[2]:float(r[0]) for r in csv.reader(open('/tmp/r2/logs/events.csv'))}
rows=[]
for f in sorted(glob.glob('/tmp/r2/logs/healer_*_ON.jsonl')):
    lab=os.path.basename(f)[7:-6]
    L=[json.loads(l) for l in open(f)]
    inj=marks.get(lab+'_inj_start')
    ev=[x for x in L if x['kind']=='EVAL']
    det=next((x for x in ev if x['violations'] or x['verdict']!='BENIGN'),None)
    prev=None
    if det:
        i=ev.index(det); prev=ev[i-1]['t_epoch'] if i else None
    act=next((x for x in L if x['kind']=='ACT'),None)
    att=next((x for x in L if x['kind']=='XDP_ATTACH'),None)
    kinds=sorted({x['kind'] for x in L})
    r=dict(trial=lab,inj_mark=inj,
        first_alarm_minus_inj=round(det['t_epoch']-inj,3) if det and inj else None,
        first_alarm_verdict=det['verdict'] if det else None, first_alarm_reason=(det['reason'][:70] if det else None),
        act_minus_first_alarm=round(act['t_epoch']-det['t_epoch'],3) if act and det else None,
        act_after_frame_lo=round(act['t_epoch']-det['t_epoch'],3) if act and det else None,
        act_after_frame_hi=round(act['t_epoch']-prev,3) if act and prev else None,
        attach_minus_act_ms=round((att['t_epoch']-act['t_epoch'])*1000,1) if att and act else None,
        act_minus_inj=round(act['t_epoch']-inj,3) if act and inj else None,
        target=act['target'] if act else None, kinds=' '.join(k for k in kinds if k not in('EVAL',)))
    rows.append(r)
w=csv.DictWriter(open('/home/claude/r2an/latency_pc3clock.csv','w'),fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
for r in rows: print({k:v for k,v in r.items() if k not in('inj_mark',)})
