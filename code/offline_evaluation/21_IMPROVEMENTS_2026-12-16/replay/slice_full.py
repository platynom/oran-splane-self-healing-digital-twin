import dpkt, glob, csv, re, os, json
B='/tmp/r2/pc1/logs'; M={r[2]:float(r[0]) for r in csv.reader(open(f'{B}/events.csv'))}
W=json.load(open('/home/claude/r2an/wire_check.json'))
S=[(t,M[t+'_start'],M[t+'_end']) for t in W]
os.makedirs('slices',exist_ok=True); Wr={n:dpkt.pcap.Writer(open(f'slices/{n}.pcap','wb')) for n,_,_ in S}
for f in sorted(glob.glob(f'{B}/ptp_*.pcap')):
    for ts,buf in dpkt.pcap.Reader(open(f,'rb')):
        ts=float(ts)
        for n,a,b in S:
            if a<=ts<b: Wr[n].writepkt(buf,ts)
for w in Wr.values(): w.close()
json.dump({n:dict(start=a,inj=M[n+'_inj_start'],first_frame=M[n+'_inj_start']+W[n]['first_rel_s'] if W[n]['first_rel_s'] is not None else None,last_frame=M[n+'_inj_start']+W[n]['last_rel_s'] if W[n]['last_rel_s'] is not None else None,end=b) for n,a,b in S},open('trials.json','w'),indent=1)
print(len(S))
