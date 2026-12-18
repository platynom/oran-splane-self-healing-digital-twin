# Userspace replay of xdp_ptp_guard.c (same C source, -DUSERSPACE_TEST) over every recorded frame.
import ctypes, dpkt, glob, os, sys, collections, json
class XDP(ctypes.Structure): _fields_=[('data',ctypes.c_void_p),('data_end',ctypes.c_void_p)]
L={k:ctypes.CDLL(os.path.abspath(f)) for k,f in [('L2','guard_l2.so'),('L1+L2','guard_l12.so')]}
for l in L.values(): l.xdp_ptp_guard.argtypes=[ctypes.POINTER(XDP)]; l.get_count.restype=ctypes.c_uint64
ATT=bytes.fromhex('8cdcd4541d1f')
def is_attack_frame(buf,cls,part):
    if part!='inj' or cls in('null_switch','b2_cpu_stress','leadin','overnight'): return False
    p=buf[14:]; 
    if buf[6:12]==ATT: return True
    if (p[0]&0x0F)==0x0F: return True                           # c2 malformed
    if (p[0]&0x0F)==0x0B and len(p)>=46 and int.from_bytes(p[44:46],'big')==0: return True   # c3 forged Announce
    return False
def cls_of(name):
    run,part=name.split('__'); base=run.rsplit('_r',1)[0] if run[-2]=='r' or run[-3:-1]=='_r' else run
    for k in ['overnight','leadin','b2_cpu_stress']:
        if run.startswith(k): base=k
    return base,part
R=collections.defaultdict(lambda:collections.Counter())
for sess,pat in [('S2','/home/claude/bench/s2/slices/*.pcap'),('R2','/home/claude/ai2/run2/slices/*.pcap')]:
    for f in sorted(glob.glob(pat)):
        name=os.path.basename(f)[:-5]; base,part=cls_of(name)
        if part=='full' and base not in('overnight','leadin','b2_cpu_stress','null_switch'): continue   # avoid double counting
        for ts,buf in dpkt.pcap.Reader(open(f,'rb')):
            if len(buf)<14 or buf[12:14]!=b'\x88\xf7': continue
            b=ctypes.create_string_buffer(bytes(buf),len(buf)); x=XDP(ctypes.addressof(b),ctypes.addressof(b)+len(buf))
            att=is_attack_frame(buf,base,part); key=(sess,base if part!='pre' else 'pre-event','attack' if att else 'legit')
            R[key]['frames']+=1
            for k,l in L.items(): R[key][k+'_drop']+= l.xdp_ptp_guard(ctypes.byref(x))==1
out=[dict(session=s,group=g,kind=t,**dict(c)) for (s,g,t),c in sorted(R.items())]
json.dump(out,open('replay_guard.json','w'),indent=1)
for o in out: print(o)
