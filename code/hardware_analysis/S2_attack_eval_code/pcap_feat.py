import dpkt, sys, struct, collections, csv, glob
# per-second x (src_mac, msgtype) counts + per-packet records for non-GM sources
files=sorted(glob.glob('/tmp/alz/attack_logs/capture_attack_logs/logs/ptp_*.pcap'))
files=[f for f in files if True or any(h in f for h in ['20261208_160054','20261208_170054','20261208_180054','20261208_190054','20261208_200054','20261208_210054'])]
agg=collections.Counter(); odd=[]; ann=collections.Counter(); srcs=collections.Counter()
MT={0:'Sync',1:'Delay_Req',8:'Follow_Up',9:'Delay_Resp',11:'Announce',12:'Signaling',13:'Mgmt'}
for f in files:
    with open(f,'rb') as fh:
        pc=dpkt.pcap.Reader(fh) if open(f,'rb').read(4) in (b'\xd4\xc3\xb2\xa1',b'\xa1\xb2\xc3\xd4',b'M<\xb2\xa1',b'\xa1\xb2<M') else dpkt.pcapng.Reader(fh)
        for ts,buf in pc:
            if len(buf)<14: continue
            et=struct.unpack('!H',buf[12:14])[0]; off=14
            if et==0x8100: et=struct.unpack('!H',buf[16:18])[0]; off=18
            src=buf[6:12].hex(':')
            if et!=0x88f7:
                agg[(int(ts),src,'nonPTP_%04x'%et)]+=1; continue
            p=buf[off:]
            if len(p)<34:
                agg[(int(ts),src,'short')]+=1; continue
            mt=p[0]&0x0f; ver=p[1]&0x0f; mlen=struct.unpack('!H',p[2:4])[0]; dom=p[4]; flags=struct.unpack('!H',p[6:8])[0]
            cid=p[20:28].hex(); seq=struct.unpack('!H',p[30:32])[0]
            bad = ver!=2 or mlen>len(p) or dom!=24 or mt not in MT
            name=MT.get(mt,'mt%d'%mt)+('_BAD' if bad else '')
            agg[(int(ts),src,name)]+=1
            srcs[(src,cid,name)]+=1
            if mt==11 and len(p)>=64 and not bad:
                utco=struct.unpack('!h',p[44:46])[0]; pr1=p[47]; cc=p[48]; gmid=p[53:61].hex(); sr=struct.unpack('!H',p[61:63])[0]
                ann[(int(ts),src,gmid,pr1,cc,utco,flags&0x0f,(flags>>8)&0xff)]+=1
            if mt in (0,8) and len(p)>=44 and not bad:
                secs=int.from_bytes(p[34:40],'big')
                agg[(int(ts),src,'ts_sec_'+('S' if mt==0 else 'F'))]=secs  # last value per sec
    print('done',f,file=sys.stderr)
with open('/home/claude/s2an/out/pcap_persec_all.csv','w',newline='') as o:
    w=csv.writer(o); w.writerow(['sec','src','kind','count'])
    for k,v in sorted(agg.items()): w.writerow([*k,v])
with open('/home/claude/s2an/out/pcap_announce_all.csv','w',newline='') as o:
    w=csv.writer(o); w.writerow(['sec','src','gm_id','prio1','cclass','utc_off','flags_lo','flags_hi','count'])
    for k,v in sorted(ann.items()): w.writerow([*k,v])
for k,v in srcs.most_common(40): print(k,v)
