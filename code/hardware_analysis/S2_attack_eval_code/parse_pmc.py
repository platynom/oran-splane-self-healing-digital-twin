import sys, re, csv
src, dst = sys.argv[1], sys.argv[2]
keys = {'master_offset':'offset','meanPathDelay':'mpd','gmIdentity':'gm_id','parentPortIdentity':'parent',
 'portState':'state','gmPresent':'gm_present','currentUtcOffset':'utc_off','leap61':'leap61','leap59':'leap59',
 'timeSource':'time_src','ptpTimescale':'ptp_ts','currentUtcOffsetValid':'utc_valid','rx_Sync':'rx_sync',
 'rx_Announce':'rx_ann','rx_Delay_Resp':'rx_dresp','tx_Delay_Req':'tx_dreq','rx_Delay_Req':'rx_dreq','tx_Sync':'tx_sync',
 'gm.ClockClass':'cclass','grandmasterPriority1':'prio1','stepsRemoved':'steps'}
cols=['t']+list(dict.fromkeys(keys.values()))
w=csv.DictWriter(open(dst,'w',newline=''),fieldnames=cols); w.writeheader()
row=None
for line in open(src,errors='replace'):
    if line.startswith('### '):
        if row: w.writerow(row)
        try: row={'t':float(line[4:].strip())}
        except: row=None
        continue
    if row is None: continue
    p=line.split()
    if len(p)>=2 and p[0] in keys and keys[p[0]] not in row:
        row[keys[p[0]]]=p[1]
if row: w.writerow(row)
