# Reproduces frozen slice.py (8 Dec) + the lead-in slice; path changed only.
import dpkt, glob, csv, re, os
B='/home/claude/bench/data/session2_attacks_2026-12-08/attack_logs/capture_attack_logs/logs'
cap={}; lead={}
for r in csv.reader(open(f'{B}/events.csv')):
    m=re.match(r'(.+_r\d|b2_cpu_stress)_(start|inj_start|inj_end|end)$',r[2])
    if m: cap.setdefault(m.group(1),{})[m.group(2)]=float(r[0])
    if r[2] in('leadin_start','leadin_end'): lead[r[2]]=float(r[0])
S=[('leadin__full',lead['leadin_start'],lead['leadin_end'])]
for n,m in cap.items():
    S.append((f'{n}__full',m['start'],m['end']))
    if n!='b2_cpu_stress':
        S.append((f'{n}__pre',m['start'],m['start']+300)); S.append((f'{n}__inj',m['start']+306.25,m['start']+426.25))
t=1796743537+120; k=0
while t+600<=1796785400:
    S.append((f'overnight_{k:02d}__full',t,t+600)); t+=600; k+=1
os.makedirs('slices',exist_ok=True)
W={n:dpkt.pcap.Writer(open(f'slices/{n}.pcap','wb')) for n,_,_ in S}
S.sort(key=lambda x:x[1]); starts=[s[1] for s in S]
import bisect
for f in sorted(glob.glob(f'{B}/ptp_*.pcap')):
    for ts,buf in dpkt.pcap.Reader(open(f,'rb')):
        ts=float(ts)
        for n,a,b in S:
            if a<=ts<b: W[n].writepkt(buf,ts)
for w in W.values(): w.close()
print(len(S),'slices')
