#!/usr/bin/env bash
# oran_s3.sh - Healer-experiment orchestrator (O-RAN S-plane hardware lab, 4 PCs).
# Derived from the 8 Dec oran_s2.sh (same slot timing, same absolute-time anchoring with printf "%.3f",
# same 3-2-1 launch). Drives the team's lab.sh and the existing attack_*.py WITHOUT editing them.
# One file; per-PC copies bake in DEFAULT_RUN / DEFAULT_ROLE / DEFAULT_IFACE.
#
# Run it from ~/oran_lab (next to lab.sh), with sudo:
#   sudo bash <this file> preflight            environment + sanity checks (gate G0 data)
#   sudo bash <this file> start                start this role's long-running processes
#   sudo bash <this file> leadin               15-min quiet lead-in (3-2-1 Enter on all PCs)
#   sudo bash <this file> sequence [--dry]     the baked trial list (3-2-1 Enter on all PCs)
#   sudo bash <this file> sequence_b4 [--dry]  Run 1 only: attended cable-pull block
#   sudo bash <this file> finish               final mark + stop + pack
#   sudo bash <this file> status               lab.sh status passthrough
set -uo pipefail

DEFAULT_RUN="run1"
DEFAULT_ROLE="capture"
DEFAULT_IFACE="enp107s0"

GM_MAC="2c:58:b9:94:3f:ba"
GM_ID="2c58b9fffe943fba"
PRE_S=${S3_TEST_PRE:-300}; INJ_S=${S3_TEST_INJ:-120}; POST_S=${S3_TEST_POST:-180}; GAP_S=${S3_TEST_GAP:-60}   # S3_TEST_* = offline timing tests only; never set in the lab
SLOT_S=$((PRE_S+INJ_S+POST_S+GAP_S))   # 660 s = 11 min per trial slot
LEADIN_S=${S3_TEST_LEADIN:-900}
SNAP_EVERY=20
CABLE_OUT_S=${S3_TEST_CABLE:-15}                          # b4: cable out for 15 s (unplug at +300 s, replug at +315 s)

# ---- frozen trial order (generated from ORDER_FROZEN.csv, seed recorded there) ----
SEQ_RUN1="b3_gm_failover:r1:OFF b3b_unplanned_failover:r1:ON b3_gm_failover:r1:ON b3b_unplanned_failover:r1:OFF b3_gm_failover:r2:ON b3b_unplanned_failover:r2:OFF b3_gm_failover:r2:OFF b3b_unplanned_failover:r2:ON b3_gm_failover:r3:OFF b3b_unplanned_failover:r3:ON b3_gm_failover:r3:ON b3b_unplanned_failover:r3:OFF"
SEQ_RUN1_B4="b4_cable_pull:r1:ON b4_cable_pull:r1:OFF b4_cable_pull:r2:OFF b4_cable_pull:r2:ON b4_cable_pull:r3:ON b4_cable_pull:r3:OFF"
SEQ_RUN2="a1_forged_sync:r1:ON a3_flood:r1:ON b2_cpu_stress:r1:ON a1_forged_sync:r1:OFF a2_fake_gm:r1:ON null_switch:r1:ON c3_wholesecond:r1:ON a2_fake_gm:r1:OFF a2_fake_gm:r2:OFF b2_cpu_stress:r2:ON a3_flood:r2:OFF a1_forged_sync:r2:ON c3_wholesecond:r2:ON null_switch:r2:ON c3_wholesecond:r2:OFF a3_flood:r2:ON a1_forged_sync:r2:OFF a2_fake_gm:r2:ON a2_fake_gm:r3:OFF c3_wholesecond:r3:ON a1_forged_sync:r3:ON a3_flood:r3:ON a1_forged_sync:r3:OFF a2_fake_gm:r3:ON null_switch:r3:ON"

RUN=""; ROLE=""; IFACE=""; DRY=0; FORCE=0
CMD="${1:-help}"; shift || true
while [ $# -gt 0 ]; do case "$1" in
  --run) RUN="$2"; shift 2;; --role) ROLE="$2"; shift 2;; --iface) IFACE="$2"; shift 2;;
  --dry) DRY=1; shift;; --force) FORCE=1; shift;;
  *) shift;; esac; done
RUN="${RUN:-$DEFAULT_RUN}"; ROLE="${ROLE:-$DEFAULT_ROLE}"; IFACE="${IFACE:-$DEFAULT_IFACE}"

SELF_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
LABSH="$SELF_DIR/lab.sh"
HEALER="$SELF_DIR/healer/healer_hw.py"
STANDBY_CFG="$SELF_DIR/pc4_standby.cfg"
OWNER="${SUDO_USER:-$(id -un)}"
if [ -n "${ORAN_DIR:-}" ]; then DIR="$ORAN_DIR"
elif [ "$(id -un)" = root ] && [ -z "${SUDO_USER:-}" ]; then DIR=/root/oran_lab
else DIR="/home/$OWNER/oran_lab"; fi
LOGS="$DIR/logs"; mkdir -p "$LOGS" 2>/dev/null || true
[ "$ROLE" = gm ] && export TS="${TS:-S}"   # lab.sh pick_ts(): grandmasters already default to -S; TS=S makes it explicit (PC2 NIC clock unusable for HW timestamping - team finding)

nowns(){ date -u +%Y-%m-%dT%H:%M:%S.%NZ; }
epoch(){ date +%s.%N; }
die(){ echo "ERROR: $*" >&2; exit 1; }
need(){ [ -n "$RUN" ] || die "run not set (run1|run2)"; [ -n "$ROLE" ] || die "role not set (capture|gm|slave|pc4)"; }

TLOG=""; T0=""
logev(){ local rel; rel=$(awk "BEGIN{printf \"%.1f\", $(epoch)-${T0:-$(epoch)}}")
  local line="$(nowns),${rel},$1,${2:-}"; echo "$line"; [ -n "$TLOG" ] && echo "$line" >> "$TLOG"; }
sleep_until(){ local target="$1" rem; while :; do
  rem=$(awk "BEGIN{d=$target-$(epoch); if(d<0)d=0; printf \"%.3f\", d}")
  awk "BEGIN{exit !($rem>0)}" || break
  awk "BEGIN{exit !($rem>2)}" && sleep 2 || sleep "$rem"; done; }
run(){ if [ "$DRY" = 1 ]; then echo "    [dry] would run: $*"; return 0; fi; eval "$@"; }
mark(){ local label="$1" class="$2"; logev MARK "$label"
  case "$ROLE" in capture|gm|slave)
    if [ "$DRY" = 1 ]; then echo "    [dry] would: lab.sh mark $label $class";
    else bash "$LABSH" mark "$label" "$class" "" >/dev/null 2>&1 || echo "    WARN mark failed"; fi;; esac; }

trial_class(){ case "$1" in
  a1_forged_sync|a2_fake_gm|a3_flood|c3_wholesecond) echo attack;;
  b2_cpu_stress|b3_gm_failover|b3b_unplanned_failover|b4_cable_pull) echo benign;;
  null_switch) echo control;;
  leadin) echo baseline;; *) echo "";; esac; }
attack_cmd(){ case "$1" in   # UNCHANGED from the 8 Dec kit
  a1_forged_sync)  echo "python3 $SELF_DIR/attack_forged_sync.py --iface $IFACE --gm-mac $GM_MAC --offset 0.05 --rate 16 --seconds $INJ_S";;
  a2_fake_gm)      echo "python3 $SELF_DIR/attack_fake_gm.py --iface $IFACE --full --offset 5.0 --seconds $INJ_S";;
  a3_flood)        echo "python3 $SELF_DIR/attack_flood.py --iface $IFACE --target delayreq --pps 2000 --seconds $INJ_S";;
  c3_wholesecond)  echo "python3 $SELF_DIR/attack_wholesecond.py --iface $IFACE --gm-mac $GM_MAC --gm-id $GM_ID --rate 4 --seconds $INJ_S --i-confirm-isolated-network";;
  *) echo "";; esac; }

# ---- PC4 standby grandmaster (Run 1) ----
standby_running(){ pgrep -f "ptp4l -f $STANDBY_CFG" >/dev/null 2>&1; }
standby_start(){ if standby_running; then logev INFO "standby already running"; return 0; fi
  logev ACTION "start PC4 standby: ptp4l -f pc4_standby.cfg -i $IFACE"
  run "setsid ptp4l -f '$STANDBY_CFG' -i '$IFACE' -m >> '$LOGS/ptp4l_pc4_standby.log' 2>&1 < /dev/null &"; }
standby_stop(){ logev ACTION "stop PC4 standby"; run "pkill -f 'ptp4l -f $STANDBY_CFG' || true"; }
pc4_pmclog_start(){ pgrep -f "pc4_pmclog.sh" >/dev/null 2>&1 && return 0
  logev ACTION "start PC4 pmc logger"; run "setsid bash '$SELF_DIR/pc4_pmclog.sh' '$LOGS/pmc_pc4.log' < /dev/null > /dev/null 2>&1 &"; }

# ---- healer (PC3) ----
HPID=""
healer_start(){ local label="$1" arm="$2" mode; [ "$arm" = ON ] && mode=act || mode=observe
  logev HEALER_START "arm=$arm mode=$mode run=$RUN"
  if [ "$DRY" = 1 ]; then echo "    [dry] would start healer --mode $mode"; return 0; fi
  setsid python3 "$HEALER" --mode "$mode" --run "$RUN" --iface "$IFACE" --label "$label" \
      --logdir "$LOGS" --duration $((PRE_S+INJ_S+POST_S)) >> "$LOGS/healer_${label}.stderr" 2>&1 < /dev/null &
  HPID=$!; logev INFO "healer pid=$HPID"; }
healer_stop(){ [ "$DRY" = 1 ] && { echo "    [dry] would stop healer + detach XDP"; return 0; }
  if [ -n "$HPID" ] && kill -0 "$HPID" 2>/dev/null; then kill -TERM "$HPID"
    for _ in $(seq 1 25); do kill -0 "$HPID" 2>/dev/null || break; sleep 0.2; done
    kill -0 "$HPID" 2>/dev/null && kill -KILL "$HPID"; fi
  ip link set dev "$IFACE" xdpgeneric off >/dev/null 2>&1   # safety: no XDP program left attached between trials
  logev HEALER_STOP "pid=$HPID"; HPID=""; }

role_acts(){ local base="$1"
  case "$ROLE" in capture|gm|slave) return 0;;
    pc4) if [ "$RUN" = run2 ]; then [ "$(trial_class "$base")" = attack ] && return 0 || return 1
         else return 0; fi;; esac; return 1; }

snap_until(){ local until="$1"
  if [ "$ROLE" = slave ] && [ "$DRY" = 0 ]; then
    while awk "BEGIN{exit !($(epoch)<$until)}"; do logev SNAP "$(bash "$LABSH" status 2>/dev/null | tr '\n' '|')"
      sleep "$(awk "BEGIN{d=$until-$(epoch); if(d>$SNAP_EVERY)d=$SNAP_EVERY; if(d<0)d=0; printf \"%.3f\", d}")"; done; fi; }

# exec_trial <label> <base> <arm> <anchor_epoch>
exec_trial(){
  local label="$1" base="$2" arm="$3" anchor="$4" cls; cls="$(trial_class "$base")"
  TLOG="$LOGS/s3_trial_${label}_${ROLE}.log"; : > "$TLOG"
  local P=$PRE_S I=$INJ_S Q=$POST_S
  [ "$base" = leadin ] && { P=0; I=$LEADIN_S; Q=0; }
  local t_inj t_end t_fin
  t_inj=$(awk "BEGIN{printf \"%.3f\", $anchor+$P}")
  t_end=$(awk "BEGIN{printf \"%.3f\", $anchor+$P+$I}")
  t_fin=$(awk "BEGIN{printf \"%.3f\", $anchor+$P+$I+$Q}")
  T0="$anchor"
  [ "$DRY" = 0 ] && sleep_until "$anchor"
  logev TRIAL_START "$label base=$base arm=$arm class=$cls role=$ROLE run=$RUN"
  mark "${label}_start" "$cls"
  if ! role_acts "$base"; then
    logev IDLE "role $ROLE idle this trial - holding slot"
    [ "$DRY" = 0 ] && sleep_until "$t_fin"; logev TRIAL_END "$label (idle)"; return 0; fi
  # --- slot start (0:00) ---
  [ "$ROLE" = slave ] && [ "$base" != leadin ] && healer_start "$label" "$arm"
  if [ "$ROLE" = pc4 ] && [ "$RUN" = run1 ]; then
    case "$base" in b3b_unplanned_failover) standby_stop;; *) standby_start;; esac; fi
  # --- event start (5:00) ---
  [ "$DRY" = 0 ] && sleep_until "$t_inj"
  [ "$P" -gt 0 ] && mark "${label}_inj_start" "$cls"
  case "$ROLE" in
    pc4) if [ "$RUN" = run2 ]; then local AC; AC="$(attack_cmd "$base")"
           if [ -n "$AC" ]; then logev ATTACK_LAUNCH "$AC"; set +e; run "$AC"; logev ATTACK_DONE "rc=$?"; fi
         else [ "$base" = b3b_unplanned_failover ] && standby_start; fi;;
    gm) case "$base" in
          b2_cpu_stress) logev ACTION "stress-ng ${I}s"; run "stress-ng --cpu 0 --timeout ${I}s >/dev/null 2>&1 || true";;
          b3_gm_failover|b3b_unplanned_failover) logev ACTION "GM stop (lab.sh stop)"; run "bash $LABSH stop";;
        esac;;
    slave) if [ "$base" = b4_cable_pull ]; then
          logev ACTION "b4 cable-pull window opens"
          if [ "$DRY" = 0 ]; then
            echo; echo ">>> $(date +%T)  UNPLUG the SLAVE (PC3) network cable NOW, then press Enter"; read -r _; logev CABLE_UNPLUGGED "operator Enter"
            local t_rep; t_rep=$(awk "BEGIN{printf \"%.3f\", $t_inj+$CABLE_OUT_S}")
            while awk "BEGIN{exit !($(epoch)<$t_rep)}"; do printf "\r    replug in %4.1f s " "$(awk "BEGIN{print $t_rep-$(epoch)}")"; sleep 0.5; done; echo
            echo ">>> $(date +%T)  REPLUG the SLAVE cable NOW, then press Enter"; read -r _; logev CABLE_REPLUGGED "operator Enter"
          fi; fi;;
  esac
  snap_until "$t_end"
  [ "$DRY" = 0 ] && sleep_until "$t_end"
  # --- event end (7:00) ---
  case "$ROLE" in
    gm) case "$base" in b3_gm_failover|b3b_unplanned_failover)
          logev ACTION "restart main GM"; run "bash $LABSH gm $IFACE"; run "bash $LABSH pmclog"; run "bash $LABSH hostlog $IFACE";; esac;;
    pc4) [ "$RUN" = run1 ] && [ "$base" = b3b_unplanned_failover ] && standby_stop;;
  esac
  [ "$P" -gt 0 ] && mark "${label}_inj_end" "$cls"
  snap_until "$t_fin"
  [ "$DRY" = 0 ] && sleep_until "$t_fin"
  # --- slot end (10:00) ---
  [ "$ROLE" = slave ] && [ "$base" != leadin ] && healer_stop
  [ "$ROLE" = pc4 ] && [ "$RUN" = run1 ] && [ "$base" = b3b_unplanned_failover ] && standby_start
  mark "${label}_end" "$cls"; logev TRIAL_END "$label"
}

run_list(){ local list="$1" tag="$2" n i=0
  n=$(echo $list | wc -w)
  echo "=== $tag: $n trials, slot=${SLOT_S}s, run=$RUN role=$ROLE ==="
  echo "    total ~$(awk "BEGIN{printf \"%.1f\", $n*$SLOT_S/60}") minutes"
  [ "$DRY" = 1 ] && echo "*** DRY: nothing is executed ***"
  echo ">>> COORDINATE: 3-2-1, press Enter together NOW"
  [ "$DRY" = 1 ] && echo "[dry] skip wait" || read -r _
  local SEQ_T0; SEQ_T0="$(epoch)"; echo "start epoch=$SEQ_T0 ($(nowns))"
  for spec in $list; do
    local base rep arm label anchor
    base="$(echo "$spec" | cut -d: -f1)"; rep="$(echo "$spec" | cut -d: -f2)"; arm="$(echo "$spec" | cut -d: -f3)"
    label="${base}_${rep}_${arm}"
    anchor=$(awk "BEGIN{printf \"%.3f\", $SEQ_T0+$i*$SLOT_S}")
    echo "--- [$((i+1))/$n] $label  anchor=+$((i*SLOT_S))s ---"
    exec_trial "$label" "$base" "$arm" "$anchor"; i=$((i+1))
  done
  echo "=== $tag DONE ($n trials) ==="; }

case "$CMD" in
help|"") sed -n '2,16p' "$0"; exit 0;;

preflight) need
  PF="$LOGS/s3_preflight_${RUN}_${ROLE}_$(hostname).log"
  { echo "# preflight run=$RUN role=$ROLE host=$(hostname) user=$OWNER at $(nowns)"
    echo "## os"; (lsb_release -ds 2>/dev/null || grep PRETTY_NAME /etc/os-release); echo "## uname"; uname -r
    echo "## ptp4l"; ptp4l -v 2>&1 | head -1
    echo "## timedatectl"; timedatectl 2>&1 | grep -Ei "synchronized|NTP service|Time zone"
    echo "## lab.sh"; [ -f "$LABSH" ] && sha256sum "$LABSH" || echo "MISSING lab.sh next to this file"
    [ -n "$IFACE" ] && { echo "## iface $IFACE"; ip -br link show "$IFACE" 2>&1; echo "## ethtool -i"; ethtool -i "$IFACE" 2>&1 | head -3; echo "## ethtool -T"; ethtool -T "$IFACE" 2>&1 | sed -n 1,12p; }
    case "$ROLE" in
      slave) echo "## python3"; python3 --version 2>&1; echo "## iproute2 (XDP attach)"; ip -V 2>&1
             echo "## XDP objects"; ls -l "$SELF_DIR/healer/xdp/"*.o 2>&1; echo "## attached XDP now (must show none)"; ip -d link show dev "$IFACE" 2>&1 | grep -o "xdp[a-z]*.*prog/xdp id [0-9]*" || echo "none"
             echo "## healer freeze check"; python3 -c "import sys; sys.path.insert(0,'$SELF_DIR/healer'); import healer_hw as h; h.check_freeze('$SELF_DIR/healer'); print('FREEZE OK')" 2>&1 | tail -1;;
      pc4) if [ "$RUN" = run2 ]; then echo "## attack scripts"; for s in attack_fake_gm attack_forged_sync attack_flood attack_wholesecond ptp_common; do [ -f "$SELF_DIR/$s.py" ] && echo "  ok $s.py" || echo "  MISSING $s.py"; done
           else echo "## standby cfg"; [ -f "$STANDBY_CFG" ] && sha256sum "$STANDBY_CFG" || echo "MISSING pc4_standby.cfg"; echo "## running ptp4l (must be none before start)"; pgrep -af ptp4l || echo "none"; fi
           echo "## attack processes (must be none in run1)"; pgrep -af "attack_" || echo "none";;
      gm) command -v stress-ng >/dev/null && echo "## stress-ng ok" || echo "## stress-ng MISSING";;
    esac
  } | tee "$PF"; echo ">>> preflight saved: $PF"; exit 0;;

start) need
  if [ "$ROLE" != pc4 ]; then [ -f "$LABSH" ] || die "lab.sh missing"; fi
  if [ "$(ls -A "$LOGS" 2>/dev/null)" ] && [ "$FORCE" = 0 ]; then
    ts=$(date -u +%Y%m%d_%H%M); mv "$LOGS" "${LOGS}_before_${RUN}_$ts"; mkdir -p "$LOGS"; echo "archived old logs"; fi
  T0="$(epoch)"; TLOG="$LOGS/s3_start_${RUN}_${ROLE}.log"
  case "$ROLE" in
    capture) bash "$LABSH" capture "$IFACE"; bash "$LABSH" hostlog "$IFACE";;
    gm) bash "$LABSH" gm "$IFACE"; bash "$LABSH" pmclog; bash "$LABSH" hostlog "$IFACE";;
    slave) bash "$LABSH" slave "$IFACE"; bash "$LABSH" pmclog; bash "$LABSH" hostlog "$IFACE";;
    pc4) if [ "$RUN" = run1 ]; then standby_start; pc4_pmclog_start; else echo "PC4 attacker: nothing to start"; fi;;
  esac
  echo "started run=$RUN role=$ROLE"; exit 0;;

status) bash "$LABSH" status; exit 0;;

leadin) need; echo ">>> LEAD-IN (15 min). COORDINATE: 3-2-1, press Enter together NOW"
  [ "$DRY" = 1 ] && echo "[dry] skip wait" || read -r _
  exec_trial "leadin_${RUN}" leadin NA "$(epoch)"; echo ">>> lead-in done. On PC3 run the G3 check."; exit 0;;

sequence) need
  if [ "$RUN" = run1 ]; then run_list "$SEQ_RUN1" "RUN1 failover block"; else run_list "$SEQ_RUN2" "RUN2 healer block"; fi; exit 0;;

sequence_b4) need; [ "$RUN" = run1 ] || die "sequence_b4 is Run 1 only"
  run_list "$SEQ_RUN1_B4" "RUN1 cable-pull block (ATTENDED)"; exit 0;;

finish) need; T0="$(epoch)"; TLOG="$LOGS/s3_finish_${RUN}_${ROLE}.log"; mark "${RUN}_end" baseline
  case "$ROLE" in
    capture|gm|slave) bash "$LABSH" stop; bash "$LABSH" pack;;
    pc4) if [ "$RUN" = run1 ]; then standby_stop; pkill -f pc4_pmclog.sh || true; fi
         tar czf "$DIR/pc4_${RUN}_logs_$(date -u +%Y%m%d_%H%M).tgz" -C "$DIR" logs && echo "packed $DIR/pc4_${RUN}_logs_*.tgz";;
  esac; echo "finished run=$RUN role=$ROLE"; exit 0;;

*) die "unknown command '$CMD'";;
esac
