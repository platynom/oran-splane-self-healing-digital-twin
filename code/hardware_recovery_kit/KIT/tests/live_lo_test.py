# Replays the 8 Dec a1 forged-sync capture (from 30 s before injection) onto 'lo' at real time,
# while healer_hw.py runs LIVE on 'lo' (act mode, stub ip/pmc). Tests the live capture path.
import dpkt, socket, time, sys
src = sys.argv[1]; start_off = float(sys.argv[2]); dur = float(sys.argv[3])
s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW); s.bind(("lo", 0))
pk = [(float(t), b) for t, b in dpkt.pcap.Reader(open(src, "rb"))]
t_first = pk[0][0] + start_off; pk = [(t, b) for t, b in pk if t_first <= t < t_first + dur]
t0 = time.time(); n = 0
for t, b in pk:
    d = (t - t_first) - (time.time() - t0)
    if d > 0: time.sleep(d)
    s.send(b); n += 1
print("sent", n, "frames")
