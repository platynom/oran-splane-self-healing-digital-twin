import ctypes, dpkt, glob, os, collections
class XDP(ctypes.Structure): _fields_=[('data',ctypes.c_void_p),('data_end',ctypes.c_void_p)]
l=ctypes.CDLL(os.path.abspath('guard_l2.so')); l.xdp_ptp_guard.argtypes=[ctypes.POINTER(XDP)]
C=collections.Counter(); srcs=collections.Counter()
for f in sorted(glob.glob('/home/claude/bench/data/s1/**/logs_baseline/*.pcap',recursive=True)):
    for ts,buf in dpkt.pcap.Reader(open(f,'rb')):
        if len(buf)<14 or buf[12:14]!=b'\x88\xf7': continue
        b=ctypes.create_string_buffer(bytes(buf),len(buf)); x=XDP(ctypes.addressof(b),ctypes.addressof(b)+len(buf))
        C['frames']+=1; d=l.xdp_ptp_guard(ctypes.byref(x))==1; C['L2_drop']+=d
        if d: srcs[buf[6:12].hex()]+=1
print(dict(C),dict(srcs))
