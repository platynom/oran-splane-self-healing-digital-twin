import dpkt, struct, collections, csv, glob, re, json, statistics as st
B='/tmp/alz/attack_logs'
cap={}
for r in csv.reader(open(f'{B}/capture_attack_logs/logs/events.csv')):
    m=re.match(r'(.+_r\d)_(start|inj_start|inj_end|end)$',r[2])
    if m: cap.setdefault(m.group(1),{})[m.group(2)]=float(r[0])
tr=sorted(cap.items(), key=lambda kv: kv[1]['start'])
def where(ts):
    for name,m in tr:
        if m['start']<=ts<m['end']:
            ph='pre' if ts<m['inj_start'] else ('inj' if ts<m['inj_end'] else 'post')
            return name,ph,m
    return None,None,None
GM='2c:58:b9:94:3f:ba'; GMID='2c58b9fffe943fba'
cnt=collections.Counter(); first={}; last={}; ann=collections.Counter(); tsdev=collections.defaultdict(list)
files=[f for f in sorted(glob.glob(f'{B}/capture_attack_logs/logs/ptp_*.pcap')) if re.search(r'20261208_(17|18|19|20|21)',f)]
for f in files:
  with open(f,'rb') as fh:
    for ts,buf in dpkt.pcap.Reader(fh):
        ts=float(ts)
        name,ph,m=where(ts)
        if not name: continue
        et=struct.unpack('!H',buf[12:14])[0]; off=14
        if et==0x8100: et=struct.unpack('!H',buf[16:18])[0]; off=18
        src=buf[6:12].hex(':')
        if et!=0x88f7: k=(name,ph,src,'nonPTP'); cnt[k]+=1; continue
        p=buf[off:]
        if len(p)<34: kind='short'; cid='?'
        else:
            mt=p[0]&15; ver=p[1]&15; dom=p[4]; flags=struct.unpack('!H',p[6:8])[0]; cid=p[20:28].hex()
            bad= ver!=2 or dom!=24 or mt not in (0,1,8,9,11,12,13)
            kind={0:'Sync',1:'DReq',8:'FUp',9:'DResp',11:'Ann',12:'Sig',13:'Mgmt'}.get(mt,'mt%d'%mt)+('_BAD' if bad else '')
            if mt==11 and not bad and len(p)>=64:
                ann[(name,ph,src,p[53:61].hex(),p[47],p[48],struct.unpack('!h',p[44:46])[0],hex(flags))]+=1
            if mt in (0,8) and not bad and len(p)>=44 and src==GM:
                secs=int.from_bytes(p[34:40],'big'); ns=struct.unpack('!I',p[40:44])[0]
                if mt==8 or secs: tsdev[(name,ph,mt)].append(secs+ns*1e-9-ts)
        idc='GMID' if cid==GMID else ('rnd' if kind.startswith('DReq') and src!='1c:69:7a:cb:dc:d4' else cid[:6])
        k=(name,ph,src,idc,kind); cnt[k]+=1
        first.setdefault(k,ts); last[k]=ts
out=[]
for k,v in sorted(cnt.items()):
    name=k[0]; m=cap[name]
    out.append(dict(trial=name,phase=k[1],src=k[2],cid=k[3] if len(k)>4 else '',kind=k[-1],count=v,
        first_rel=round(first.get(k,0)-m['start'],2) if k in first else '',last_rel=round(last.get(k,0)-m['start'],2) if k in last else ''))
w=csv.DictWriter(open(f'/home/claude/s2an/out/pcap_trial_phase_counts.csv','w',newline=''),fieldnames=out[0].keys()); w.writeheader(); w.writerows(out)
with open('/home/claude/s2an/out/pcap_trial_announce.csv','w',newline='') as o:
    w=csv.writer(o); w.writerow(['trial','phase','src','gm_id','prio1','cclass','utc_off','flags','count'])
    for k,v in sorted(ann.items()): w.writerow([*k,v])
with open('/home/claude/s2an/out/pcap_gm_ts_offset.csv','w',newline='') as o:
    w=csv.writer(o); w.writerow(['trial','phase','msg','n','median_s','min_s','max_s','n_off_by_ge_0.5s'])
    for (n,ph,mt),L in sorted(tsdev.items()):
        md=st.median(L); w.writerow([n,ph,'Sync' if mt==0 else 'FUp',len(L),round(md,6),round(min(L),6),round(max(L),6),sum(abs(x-md)>=0.5 for x in L)])
print('ok')
