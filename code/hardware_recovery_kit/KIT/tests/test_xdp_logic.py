"""Logic test of xdp_ptp_allowlist.c: the SAME C source compiled for userspace (-DUSERSPACE_TEST) and run on
every frame of 8 Dec capture slices. Checks: every PTP frame from an unprovisioned source -> DROP; every frame
from a provisioned source and every non-PTP frame -> PASS. (Kernel loading itself is tested by gate G1.)
Usage: test_xdp_logic.py <dir with 8 Dec slice pcaps>"""
import ctypes, glob, os, sys, collections, struct, subprocess, json
import dpkt
K = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
class XDP(ctypes.Structure): _fields_ = [("data", ctypes.c_void_p), ("data_end", ctypes.c_void_p)]
fails = 0
for run in ("run1", "run2"):
    lib = ctypes.CDLL(f"/tmp/xdp_logic_{run}.so"); f = lib.xdp_ptp_allowlist; f.argtypes = [ctypes.POINTER(XDP)]; f.restype = ctypes.c_int
    prov = {s["mac"].replace(":", "") for s in json.load(open(os.path.join(K, "healer", f"provisioning_{run}.json")))["sources"]}
    stats = collections.Counter()
    for p in sorted(glob.glob(os.path.join(sys.argv[1], "*__inj.pcap"))) + glob.glob(os.path.join(sys.argv[1], "null_switch_r1__full.pcap")):
        for ts, buf in dpkt.pcap.Reader(open(p, "rb")):
            b = ctypes.create_string_buffer(buf, len(buf)); x = XDP(ctypes.addressof(b), ctypes.addressof(b) + len(buf))
            v = f(ctypes.byref(x)); src = buf[6:12].hex(); et = struct.unpack("!H", buf[12:14])[0]
            want = 1 if (et == 0x88F7 and src not in prov) else 2
            key = ("PTP" if et == 0x88F7 else "other", "provisioned" if src in prov else "unprovisioned", "DROP" if v == 1 else "PASS")
            stats[key] += 1; fails += (v != want)
    print(run, dict(stats))
print("mismatches:", fails); sys.exit(1 if fails else 0)
