import os, sys, json, glob, types, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import healer_v2 as V
H = V.H
class Mem:
    def __init__(s): s.ev=[]
    def __call__(s, kind, t_epoch=None, **kw): s.ev.append(dict(kind=kind, t=t_epoch, **kw))
def run(cls, deep, label):
    args = argparse.Namespace(mode='act', run='run2', iface='lo', label=label)
    log = Mem(); h = cls(args, log, actions_mock=True); h.run_replay(deep); return log.ev, h
T = json.load(open('/home/claude/improve/replay/trials.json'))
out = []
jobs = [(n, f'/home/claude/improve/replay/deep/{n}.csv') for n in sorted(T)]
jobs += [(os.path.basename(f)[:-4], f) for f in sorted(glob.glob('/home/claude/bench/s2/deep/overnight_*__full.csv'))]
for name, deep in jobs:
    t = T.get(name, {})
    for ver, cls in [('v1', H.Healer), ('v2', V.HealerV2)]:
        ev, h = run(cls, deep, name)
        act = [e for e in ev if e['kind'] == 'ACT']; rel = [e for e in ev if e['kind'] == 'RELEASE']; esc = [e for e in ev if e['kind'] == 'ESCALATE']
        stop = [e for e in ev if e['kind'] == 'STOP'][-1]
        ff = t.get('first_frame'); lf = t.get('last_frame')
        out.append(dict(trial=name, ver=ver, n_act=len(act), targets=sorted({e['target'] for e in act}),
                        act_after_first_frame=round(act[0]['t'] - ff, 2) if act and ff else None,
                        release_after_last_frame=round(rel[0]['t'] - lf, 1) if rel and lf else None,
                        n_release=len(rel), n_escalate=len(esc), esc=[e['reason'][:60] for e in esc][:2],
                        fast=sum(e['kind'] == 'FAST_PATH' for e in ev), shield_drops=stop.get('shield_drops'), src_drops=stop.get('src_drops')))
        print(out[-1], flush=True)
json.dump(out, open('replay_compare.json', 'w'), indent=1)
