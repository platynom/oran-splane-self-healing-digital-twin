import sys, json, glob, os, argparse
sys.path.insert(0,'/home/claude/improve/healer_v2'); import healer_v2 as V; H=V.H
class Mem:
    def __init__(s): s.ev=[]
    def __call__(s,kind,t_epoch=None,**kw): s.ev.append(dict(kind=kind,t=t_epoch,**kw))
T=json.load(open('/home/claude/improve/replay/trials.json')); out=[]
for f in sorted(glob.glob('full/*/*.csv')):
    v=f.split('/')[1]; tr=os.path.basename(f)[:-4]; t=T[tr]
    for ver,cls in [('v1',H.Healer),('v2',V.HealerV2)]:
        log=Mem(); h=cls(argparse.Namespace(mode='act',run='run2',iface='lo',label=tr),log,actions_mock=True); h.run_replay(f)
        act=[e for e in log.ev if e['kind']=='ACT']; esc=[e for e in log.ev if e['kind']=='ESCALATE']; sb=[e for e in log.ev if e['kind']=='SHIELD_BLOCKED']
        out.append(dict(variant=v,trial=tr,healer=ver,acted=len(act)>0,targets=sorted({e['target'] for e in act}),
            act_after_inj_mark=round(act[0]['t']-t['inj'],2) if act else None,escalations=[e['reason'][:70] for e in esc][:3],shield_alerts=len(sb)))
        print(out[-1],flush=True)
json.dump(out,open('healer_variants.json','w'),indent=1)
