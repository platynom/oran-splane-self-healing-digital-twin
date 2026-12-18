import csv, glob, re, os, json, datetime as dt
B='/tmp/alz/attack_logs'
def iso2e(s): return dt.datetime.fromisoformat(s.rstrip('Z')[:26]).replace(tzinfo=dt.timezone.utc).timestamp()
ev={}
for pc in ['capture','gm','slave']:
    for r in csv.reader(open(f'{B}/{pc}_attack_logs/logs/events.csv')):
        m=re.match(r'(.+?)_(start|inj_start|inj_end|end)$',r[2])
        if m: ev.setdefault(m.group(1),{}).setdefault(pc,{})[m.group(2)]=float(r[0])  # last occurrence wins
# attacker from trial logs
att={}
for f in glob.glob(f'{B}/attacker_attack_logs/logs/s2_trial_*_r?_attacker.log'):
    tr=re.search(r's2_trial_(.+)_attacker',f).group(1); d={}
    for line in open(f):
        p=line.rstrip('\n').split(',',3)
        if len(p)<3: continue
        if p[2]=='MARK':
            k=re.sub('^'+tr+'_','',p[3]); d[k]=iso2e(p[0])
        if p[2]=='ATTACK_LAUNCH': d['launch']=iso2e(p[0]); d['cmd']=p[3]
        if p[2]=='ATTACK_DONE': d['done']=iso2e(p[0]); d['rc']=p[3]
    att[tr]=d
rows=[]
for tr in sorted(ev, key=lambda k: ev[k].get('slave',{}).get('start',0)):
    if not re.search(r'_r\d$',tr): continue
    s=ev[tr]['slave']; a=att.get(tr,{})
    sk={pc:round(ev[tr][pc]['start']-s['start'],2) for pc in ['capture','gm'] if pc in ev[tr]}
    sk['attacker']=round(a['start']-s['start'],2) if 'start' in a else None
    rows.append(dict(trial=tr,cls=tr.rsplit('_r',1)[0],rep=tr[-2:],
      slave_start_utc=dt.datetime.utcfromtimestamp(s['start']).isoformat()+'Z',
      t0=s['start'],inj=s['inj_start'],inj_end=s['inj_end'],end=s['end'],
      pre_s=round(s['inj_start']-s['start'],1),inj_s=round(s['inj_end']-s['inj_start'],1),post_s=round(s['end']-s['inj_end'],1),
      skew_capture=sk.get('capture'),skew_gm=sk.get('gm'),skew_attacker=sk['attacker'],
      attack_launch_rel=round(a['launch']-a['start'],1) if 'launch' in a else None,
      attack_rc=a.get('rc','n/a (control)'),cmd=a.get('cmd','')))
w=csv.DictWriter(open('/home/claude/s2an/out/run_manifest.csv','w',newline=''),fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
for r in rows: print(r['trial'].ljust(20),r['slave_start_utc'][:19],r['pre_s'],r['inj_s'],r['post_s'],'skew c/g/a',r['skew_capture'],r['skew_gm'],r['skew_attacker'],'launch',r['attack_launch_rel'],r['attack_rc'])
