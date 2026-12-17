"""Run 2 wire verification from PC1 pcaps. Window per trial = PC1 marks (inj_start..inj_end) +/- 30 s.
Attacker MAC 8c:dc:d4:54:1d:1f; GM MAC 2c:58:b9:94:3f:ba; GM clockIdentity 2c58b9fffe943fba."""
import dpkt, glob, struct, csv, sys, collections, json
EV='/tmp/r2/pc1/logs/events.csv'
marks={}
for r in csv.reader(open(EV)):
    ep,_,name=float(r[0]),r[1],r[2]
    marks[name]=ep
trials=sorted({n.rsplit('_',1)[0].replace('_inj','') for n in marks if n.endswith('_inj_start')})
win={t:(marks[t+'_inj_start'],marks[t+'_inj_end']) for t in trials}
ATT=bytes.fromhex('8cdcd4541d1f'); GM=bytes.fromhex('2c58b9943fba'); GMID=bytes.fromhex('2c58b9fffe943fba')
stats={t:collections.Counter() for t in trials}; first={}; last={}
def which(ts):
    for t,(a,b) in win.items():
        if a-30<=ts<=b+30: return t
for f in sorted(glob.glob('/tmp/r2/pc1/logs/ptp_*.pcap')):
    for ts,buf in dpkt.pcap.Reader(open(f,"rb")):
        ts=float(ts)
        t=which(ts)
        if t is None or len(buf)<14+34: continue
        src=buf[6:12]; et=struct.unpack('!H',buf[12:14])[0]
        if et!=0x88F7: continue
        p=buf[14:]; mt=p[0]&0x0F; cid=p[20:28]; rel=ts-win[t][0]; inwin= 0<=rel<=win[t][1]-win[t][0]+1
        s=stats[t]
        if src==ATT:
            s['att_total']+=1; s['att_in_window']+=inwin; s[f'att_mt{mt}']+=1
            if cid==GMID: s['att_claims_GM_id']+=1
            if mt==0xB and len(p)>=61: s[f'att_announce_prio1_{p[47]}']+=1
            first.setdefault(t,rel); last[t]=rel
        elif src==GM and mt==0xB and len(p)>=61:
            off=struct.unpack('!h',p[44:46])[0]; fl=p[7]
            if off!=37 or (fl&0x01) or (fl&0x08):
                s['forged_GM_announce']+=1; s[f'forged_off{off}_leap61{fl&1}_ptpts{(fl>>3)&1}']+=1
                first.setdefault(t,rel); last[t]=rel
            else: s['gm_announce_ok']+=1
        elif src==GM: s['gm_other']+=1
out={t:{'first_rel_s':round(first[t],3) if t in first else None,'last_rel_s':round(last[t],3) if t in last else None,**stats[t]} for t in trials}
json.dump(out,open('/home/claude/r2an/wire_check.json','w'),indent=1)
for t in trials:
    o=out[t]; keep={k:v for k,v in o.items() if k in('first_rel_s','last_rel_s','att_total','att_claims_GM_id','forged_GM_announce') or k.startswith('att_mt') or k.startswith('att_announce') or k.startswith('forged_off')}
    print(t, keep)
