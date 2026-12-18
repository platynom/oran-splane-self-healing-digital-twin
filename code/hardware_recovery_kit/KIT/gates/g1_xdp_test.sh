#!/usr/bin/env bash
# Gate G1 (Run 1, on PC3 the slave, as root): does the healer's XDP action stop ptp4l on PC3 from receiving
# frames from a source that is not provisioned? Uses ONLY legitimate traffic: PC4 on standby (port SLAVE)
# sends Delay_Req (~16/s, multicast), which PC3's ptp4l counts as rx_Delay_Req.
# The test attaches the RUN-2 allowlist program (PC2 + PC3 only) - the exact object the healer uses in Run 2 -
# so PC4's frames must disappear while it is attached.
# PASS: rx_Delay_Req >= 10/s before; <= 10% of that while attached; >= 80% after detaching; rx_Sync unaffected.
set -u
IF="${1:-enp108s0}"; SEC="${2:-30}"
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"; OBJ="$HERE/../healer/xdp/xdp_ptp_allowlist_run2.o"
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 2; }
[ -f "$OBJ" ] || { echo "FAIL: $OBJ missing"; exit 2; }
ctr(){ pmc -u -b 0 -d 24 'GET PORT_STATS_NP' 2>/dev/null | awk -v k="$1" '$1==k{print $2; exit}'; }
rate(){ local k="$1" a b t0 t1; a=$(ctr "$k"); t0=$(date +%s.%N); sleep "$SEC"; b=$(ctr "$k"); t1=$(date +%s.%N)
  awk -v a="$a" -v b="$b" -v t0="$t0" -v t1="$t1" 'BEGIN{ if(a==""||b==""){print "NA"} else printf "%.2f", (b-a)/(t1-t0) }'; }
both(){ local a1 s1 a2 s2 t0 t1; a1=$(ctr rx_Delay_Req); s1=$(ctr rx_Sync); t0=$(date +%s.%N); sleep "$SEC"
  a2=$(ctr rx_Delay_Req); s2=$(ctr rx_Sync); t1=$(date +%s.%N)
  awk -v a1="$a1" -v a2="$a2" -v s1="$s1" -v s2="$s2" -v t0="$t0" -v t1="$t1" 'BEGIN{ if(a1==""||a2=="") print "NA NA"; else printf "%.2f %.2f", (a2-a1)/(t1-t0), (s2-s1)/(t1-t0) }'; }
echo "G1 on $IF with $(basename "$OBJ"), ${SEC}s per phase - $(date -u +%FT%TZ)"
ip link set dev "$IF" xdpgeneric off 2>/dev/null
read R0 S0 <<< "$(both)"; echo "phase 0 (no XDP):        rx_Delay_Req/s=$R0  rx_Sync/s=$S0"
ip link set dev "$IF" xdpgeneric object "$OBJ" section xdp || { echo "RESULT: FAIL (XDP attach failed - send this output)"; exit 1; }
echo "--- ip -d link show (attached) ---"; ip -d link show dev "$IF" | grep -E "xdp|prog" || true
read R1 S1 <<< "$(both)"; echo "phase 1 (XDP attached):  rx_Delay_Req/s=$R1  rx_Sync/s=$S1"
ip link set dev "$IF" xdpgeneric off
read R2 S2 <<< "$(both)"; echo "phase 2 (XDP detached):  rx_Delay_Req/s=$R2  rx_Sync/s=$S2"
awk -v r0="$R0" -v r1="$R1" -v r2="$R2" -v s0="$S0" -v s1="$S1" 'BEGIN{
  if(r0=="NA"||r1=="NA"||r2=="NA"){print "RESULT: FAIL (pmc counters unavailable)"; exit 1}
  ok=(r0>=10 && r1<=0.1*r0 && r2>=0.8*r0 && s1>=0.8*s0);
  printf "RESULT: %s  (PC4 Delay_Req before %.2f/s, attached %.2f/s, after %.2f/s; GM Sync before %.2f/s, attached %.2f/s)\n", ok?"PASS":"FAIL", r0, r1, r2, s0, s1; exit ok?0:1}'
