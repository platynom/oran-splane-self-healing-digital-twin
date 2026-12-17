"""Slice Run 2 PC1 captures for the pre-registered secondary AI analysis (addendum v3).
Slicing choices (fixed before any model output on Run 2 was seen):
 - lead-in: PC1 marks leadin_run2_start..end (15 min) -> commissioning only.
 - attack trials: __pre = trial start .. start+300 s (PC1 marks); __inj = first injected frame on the wire
   (measured in wire_check.json) .. +120 s. The __full slice of an attack trial is MIXED and is not scored (as on 8 Dec).
 - benign trials (null_switch, b2_cpu_stress): __full = trial start..end only (as on 8 Dec).
 - names: ON repeats r1-r3 keep rN; OFF repeats r1-r3 become r4-r6 so that the frozen build_windows.py labels them unchanged.
"""
import dpkt, glob, csv, re, os, json
B='/tmp/r2/pc1/logs'
W=json.load(open('/home/claude/r2an/wire_check.json'))
M={r[2]:float(r[0]) for r in csv.reader(open(f'{B}/events.csv'))}
S=[('leadin__full',M['leadin_run2_start'],M['leadin_run2_end'])]; mapping=[]
for t in sorted(W):
    base,rep,arm=re.match(r'(.+)_r(\d)_(ON|OFF)$',t).groups(); k=int(rep)+(3 if arm=='OFF' else 0)
    name=f'{base}_r{k}'; mapping.append((t,name))
    st,en=M[t+'_start'],M[t+'_end']
    if base in('null_switch','b2_cpu_stress'): S.append((f'{name}__full',st,en))
    else:
        S.append((f'{name}__pre',st,st+300)); i0=M[t+'_inj_start']+W[t]['first_rel_s']; S.append((f'{name}__inj',i0,i0+120))
os.makedirs('slices',exist_ok=True)
json.dump({'slices':S,'mapping':mapping},open('slices.json','w'),indent=1)
Wr={n:dpkt.pcap.Writer(open(f'slices/{n}.pcap','wb')) for n,_,_ in S}
for f in sorted(glob.glob(f'{B}/ptp_*.pcap')):
    for ts,buf in dpkt.pcap.Reader(open(f,'rb')):
        ts=float(ts)
        for n,a,b in S:
            if a<=ts<b: Wr[n].writepkt(buf,ts)
for w in Wr.values(): w.close()
print(len(S),'slices')
