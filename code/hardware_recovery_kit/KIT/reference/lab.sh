#!/usr/bin/env bash
# S-plane lab helper for Ubuntu PCs.   Usage:  sudo ./lab.sh <command> [args]
#   install                 install the packages
#   check [IF]              pre-flight: time, tools, interfaces, hardware timestamping
#   gm IF | gm2 IF          start main / backup grandmaster on interface IF
#   slave IF                start a PTP slave (also use this on the 5G box; ptp4l only)
#   capture IF              record PTP packets (capture PC)
#   capture5g               record 5G core/gNB packet headers (5G box, optional)
#   pmclog                  log PTP state once a second (run on slaves and grandmasters)
#   hostlog IF              log CPU, temperature, NIC errors, clock sync every 5 s
#   status                  show current PTP state once
#   mark LABEL TYPE [NOTE]  write a line to the events log (TYPE: baseline|benign|attack|ambiguous)
#   monitor [MINUTES]       live status line: elapsed, time left (if MINUTES given), log MB, ptp4l state (run in a 2nd terminal)
#   stop                    stop everything this script started
#   pack                    bundle logs into a .tar.gz with a checksum
set -u
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo:  sudo $0 $*"; exit 1; }
OWNER="${SUDO_USER:-root}"
if [ -n "${ORAN_DIR:-}" ]; then DIR="$ORAN_DIR"
elif [ "$OWNER" = root ]; then DIR=/root/oran_lab; else DIR="/home/$OWNER/oran_lab"; fi
LOGS="$DIR/logs"; mkdir -p "$LOGS"
DOMAIN="${DOMAIN:-24}"
SELF="$(readlink -f "$0")"
CMD="${1:-help}"; shift || true

ts_flag() {  # -H = hardware timestamping if the NIC supports it, else -S = software
  if ethtool -T "$1" 2>/dev/null | grep -q "hardware-transmit"; then echo -H; else echo -S; fi
}

write_cfg() {  # role clockClass priority2 extra-global extra-port
  local role=$1 cls=$2 p2=$3 gl=$4 pt=$5 ifc=$6
  cat > "$DIR/$role.cfg" <<CFG
[global]
domainNumber $DOMAIN
priority1 128
priority2 $p2
clockClass $cls
network_transport L2
ptp_dst_mac 01:1B:19:00:00:00
delay_mechanism E2E
dataset_comparison G.8275.x
G.8275.defaultDS.localPriority 128
maxStepsRemoved 255
logAnnounceInterval -3
logSyncInterval -4
logMinDelayReqInterval -4
announceReceiptTimeout 3
twoStepFlag 1
step_threshold 0.1
$gl
[$ifc]
$pt
CFG
}

pick_ts() {  # role ifc -> -H or -S.  TS=H or TS=S overrides.  Grandmasters default to software (-S).
  local role=$1 ifc=$2
  case "${TS:-}" in
    H|h) echo -H; return ;;
    S|s) echo -S; return ;;
  esac
  case "$role" in
    gm|gm2) echo -S ;;
    *)      ts_flag "$ifc" ;;
  esac
}

start_ptp() {  # role ifc
  local role=$1 ifc=$2 tsf
  [ -n "$ifc" ] || { echo "Give the interface name, e.g.  sudo $0 $role enp108s0  (see: ip -br link)"; exit 1; }
  case "$role" in
    gm)    write_cfg gm    6   128 ""            "masterOnly 1" "$ifc" ;;
    gm2)   write_cfg gm2   6   129 ""            "masterOnly 1" "$ifc" ;;
    slave) write_cfg slave 255 128 "slaveOnly 1" ""             "$ifc" ;;
  esac
  tsf=$(pick_ts "$role" "$ifc")
  pkill -x ptp4l 2>/dev/null; sleep 1
  echo "# $(date -u +%FT%TZ) role=$role if=$ifc mode=$tsf" >> "$LOGS/ptp4l_$role.log"
  ip link set "$ifc" up
  nohup ptp4l -i "$ifc" $tsf -f "$DIR/$role.cfg" -m >> "$LOGS/ptp4l_$role.log" 2>&1 &
  sleep 3
  echo "ptp4l started as $role on $ifc ($tsf timestamping). Log: $LOGS/ptp4l_$role.log"
  tail -n 5 "$LOGS/ptp4l_$role.log"
}

_pmcloop() {
  while true; do
    echo "### $(date +%s.%N)"
    pmc -u -b 0 -d "$DOMAIN" 'GET PARENT_DATA_SET' 'GET CURRENT_DATA_SET' 'GET TIME_STATUS_NP' \
        'GET PORT_DATA_SET' 'GET TIME_PROPERTIES_DATA_SET' 'GET PORT_STATS_NP' 2>&1
    sleep 1
  done >> "$LOGS/pmc_$(hostname).log"
}

_hostloop() {
  local ifc=$1
  while true; do
    echo "### $(date +%s.%N)"
    echo "cpu_mhz_avg: $(awk '/MHz/{s+=$4;n++} END{if(n) printf "%.0f", s/n}' /proc/cpuinfo)"
    echo "loadavg: $(cut -d' ' -f1-3 /proc/loadavg)"
    command -v sensors >/dev/null && sensors 2>/dev/null | grep -E 'Core|Package|temp' | head -12
    ethtool -S "$ifc" 2>/dev/null | grep -E -i 'err|drop|miss|crc'
    echo "link: $(cat /sys/class/net/$ifc/operstate 2>/dev/null)"
    timedatectl timesync-status 2>/dev/null | grep -E 'Offset|Delay|Jitter'
    sleep 5
  done >> "$LOGS/host_$(hostname).log"
}

case "$CMD" in
  install)
    apt update && apt install -y linuxptp tcpdump ethtool sysstat lm-sensors iperf3 python3-scapy stress-ng
    ;;
  check)
    ifc="${1:-}"
    echo "== time (all PCs must agree)"; date; timedatectl | grep -E 'System clock|NTP service'
    echo "== tools"; for t in ptp4l pmc tcpdump ethtool; do command -v $t >/dev/null && echo "ok      $t" || echo "MISSING $t"; done
    echo "== interfaces"; ip -br link
    if [ -n "$ifc" ]; then
      echo "== $ifc timestamping"; ethtool -T "$ifc" | grep -E 'hardware-transmit|hardware-receive|PTP Hardware Clock'
      echo "== $ifc link"; ethtool "$ifc" | grep -E 'Speed|Link detected'
    fi
    echo "== disk"; df -h "$DIR" | tail -1
    ;;
  gm|gm2|slave) start_ptp "$CMD" "${1:-}" ;;
  capture)
    ifc="${1:-}"; [ -n "$ifc" ] || { echo "Usage: sudo $0 capture <iface>"; exit 1; }
    ip link set "$ifc" up
    nohup tcpdump -i "$ifc" -s 0 -n -Z root --time-stamp-precision=nano -G 3600 \
      -w "$LOGS/ptp_%Y%m%d_%H%M%S.pcap" 'ether proto 0x88f7' >> "$LOGS/tcpdump_ptp.out" 2>&1 &
    echo "Recording PTP packets on $ifc into $LOGS (new file every hour)"
    ;;
  capture5g)
    nohup tcpdump -i any -s 128 -n -Z root -G 3600 \
      -w "$LOGS/core_%Y%m%d_%H%M%S.pcap" 'sctp or udp port 2152 or udp port 8805' >> "$LOGS/tcpdump_core.out" 2>&1 &
    echo "Recording 5G header-only capture (SCTP/NGAP, GTP-U, PFCP) into $LOGS"
    ;;
  pmclog)  nohup bash "$SELF" _pmcloop  >/dev/null 2>&1 & echo "PTP state logging started" ;;
  hostlog) nohup bash "$SELF" _hostloop "${1:-lo}" >/dev/null 2>&1 & echo "Host logging started" ;;
  _pmcloop)  _pmcloop ;;
  _hostloop) _hostloop "${1:-lo}" ;;
  status)
    tail -n 8 "$LOGS"/ptp4l_*.log 2>/dev/null
    pmc -u -b 0 -d "$DOMAIN" 'GET PORT_DATA_SET' 'GET PARENT_DATA_SET' 'GET TIME_STATUS_NP' 2>&1 | grep -E 'portState|grandmasterIdentity|parentPortIdentity|master_offset|gmPresent|clockClass'
    ;;
  mark)
    echo "$(date +%s.%N),$(date -u +%FT%T.%NZ),${1:-?},${2:-?},${3:-}" >> "$LOGS/events.csv"
    echo "logged: $*"
    ;;
  monitor)
    total="${1:-0}"; [[ "$total" =~ ^[0-9]+$ ]] || total=0
    hms() { printf '%d:%02d:%02d' $(($1/3600)) $((($1%3600)/60)) $(($1%60)); }
    mon_start=$(date +%s)
    trap 'echo; exit 0' INT TERM
    echo "monitor running (Ctrl-C closes only this display; logging continues)"
    while true; do
      t0=$(awk -F, '$3=="baseline_start"{t=$1} END{print t}' "$LOGS/events.csv" 2>/dev/null); t0=${t0%.*}
      [ -n "$t0" ] || t0=$mon_start
      now=$(date +%s); el=$((now-t0)); [ "$el" -ge 0 ] || el=0
      if [ "$total" -gt 0 ]; then
        left=$((total*60-el)); [ "$left" -ge 0 ] || left=0
        lefttxt="left $(hms $left) of ${total}min"
      else lefttxt="left n/a"; fi
      bytes=$(du -sb "$LOGS" 2>/dev/null | cut -f1)
      mb=$(awk -v b="${bytes:-0}" 'BEGIN{printf "%.1f", b/1048576}')
      nf=$(find "$LOGS" -type f 2>/dev/null | wc -l)
      free=$(df -BG --output=avail "$DIR" 2>/dev/null | tail -1 | tr -d ' ')
      pt=$(pgrep -x ptp4l >/dev/null && echo up || echo DOWN)
      td=$(pgrep -x tcpdump >/dev/null && echo up || echo -)
      lf=$(ls -t "$LOGS"/ptp4l_*.log 2>/dev/null | head -1)
      last=""
      [ -n "$lf" ] && last=$(grep -v '^#' "$lf" | tail -n1 | sed -E 's/^ptp4l\[[0-9.]+\]: //' | cut -c1-60)
      printf '\r\033[K elapsed %s | %s | logs %s files, %s MB | disk free %s | ptp4l %s tcpdump %s | %s' \
        "$(hms $el)" "$lefttxt" "$nf" "$mb" "${free:-?}" "$pt" "$td" "$last"
      sleep 2
    done
    ;;
  stop)
    pkill -x ptp4l; pkill -x tcpdump; pkill -f "lab.sh _pmcloop"; pkill -f "lab.sh _hostloop"
    echo "stopped"
    ;;
  pack)
    f="$DIR/run_$(hostname)_$(date +%Y%m%d_%H%M).tar.gz"
    tar -czf "$f" -C "$DIR" logs *.cfg && sha256sum "$f" | tee "$f.sha256"
    ;;
  *) sed -n '2,17p' "$0" ;;
esac
chown -R "$OWNER":"$OWNER" "$DIR" 2>/dev/null
