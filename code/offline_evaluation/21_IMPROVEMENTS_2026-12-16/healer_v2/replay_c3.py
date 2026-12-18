import json
exec(open('replay_compare.py').read().split("T = json.load")[0])
for n in ['c3_wholesecond_r1_ON','a2_fake_gm_r1_ON','null_switch_r1_ON']:
    ev,h=run(V.HealerV2,f'/home/claude/improve/replay/deep/{n}.csv',n)
    sb=[e for e in ev if e['kind']=='SHIELD_BLOCKED']; es=[e['reason'][:80] for e in ev if e['kind']=='ESCALATE']
    print(n,'SHIELD_BLOCKED events',len(sb),'first',(sb[0]['t'] if sb else None),'escalations',es)
