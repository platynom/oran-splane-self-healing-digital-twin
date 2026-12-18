"""WP4 insider / on-path transforms (no attacker host involved): only the GM's own Sync/Follow_Up timestamps change.
INS_RAMP: compromised GM - preciseOriginTimestamp += ramp 1 us/s for 120 s from the trial's event mark.
DELAY_ASYM: on-path asymmetric delay - client sees master time 50 us late, i.e. originTimestamp -= 50 us for 120 s."""
import dpkt, struct, json, os, sys, importlib.util
GM=bytes.fromhex('2c58b9943fba')
def shift_ts(b,p,dns):
    s=int.from_bytes(b[p+34:p+40],'big'); n=struct.unpack('!I',b[p+40:p+44])[0]; tot=s*10**9+n
    if tot==0: return                       # two-step Sync carries no real timestamp; leave it
    tot=max(0,tot+int(dns))
    b[p+34:p+40]=(tot//10**9).to_bytes(6,'big'); b[p+40:p+44]=struct.pack('!I',tot%10**9)
def transform(pin,pout,name,t_inj,dur=120.0):
    w=dpkt.pcap.Writer(open(pout,'wb'))
    for ts,buf in dpkt.pcap.Reader(open(pin,'rb')):
        ts=float(ts); b=bytearray(buf)
        # modify only the GM's Follow_Up (0x8) preciseOriginTimestamp - that is what sets the client's time
        if len(b)>=14+44 and b[12:14]==b'\x88\xf7' and b[6:12]==GM and (b[14]&0x0F)==0x8 and t_inj<=ts<t_inj+dur:
            dt=ts-t_inj
            if name=='INS_RAMP': shift_ts(b,14,1000.0*dt)
            elif name=='DELAY_ASYM': shift_ts(b,14,-50000.0)
        w.writepkt(bytes(b),ts)
    w.close()
if __name__=='__main__':
    T=json.load(open('/home/claude/improve/replay/trials.json'))
    s=importlib.util.spec_from_file_location('ptp_deep_extract','/home/claude/redteam/ptp_deep_extract.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
    for tr in ['null_switch_r1_ON','null_switch_r2_ON','null_switch_r3_ON','b2_cpu_stress_r1_ON','b2_cpu_stress_r2_ON']:
        for v in ['INS_RAMP','DELAY_ASYM']:
            d=f'/home/claude/hyb/wp4/{v}'; os.makedirs(d,exist_ok=True); p=f'{d}/{tr}.pcap'
            if not os.path.exists(p): transform(f'/home/claude/improve/replay/slices/{tr}.pcap',p,v,T[tr]['inj'])
            if not os.path.exists(p[:-5]+'.csv'): m.extract(p,p[:-5]+'.csv')
            print(p,flush=True)
