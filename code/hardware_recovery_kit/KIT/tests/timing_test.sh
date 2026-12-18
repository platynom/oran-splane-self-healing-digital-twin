#!/usr/bin/env bash
# Offline timing test of the 4-PC runner with stubbed lab.sh / ptp4l / pmc / ip (XDP attach) / attack tools.
# Usage: timing_test.sh <kitdir> <run1|run2> <sandbox>   (short slots via S3_TEST_*; never used in the lab)
set -u
KIT="$1"; RUN="$2"; SB="$3"; rm -rf "$SB"; mkdir -p "$SB/bin"
cat > "$SB/bin/ip" <<X
#!/bin/bash
echo "\$(date +%s.%N) ip \$*" >> $SB/xdp_calls.log
case "\$*" in -V) echo "ip utility, iproute2-5.15.0, libbpf 0.5.0";; *"link show"*) echo "2: lo: <UP,LOWER_UP> mtu 65536 state UP";; esac; exit 0
X
cat > "$SB/bin/pmc" <<'X'
#!/bin/bash
printf '\tparentPortIdentity 2c58b9.fffe.943fba-1\n\tgrandmasterIdentity 2c58b9.fffe.943fba\n\tportState SLAVE\n'
X
cat > "$SB/bin/stress-ng" <<X
#!/bin/bash
echo "\$(date +%s.%N) stress-ng \$*" >> $SB/calls.log; sleep 1
X
cat > "$SB/bin/ptp4l" <<X
#!/bin/bash
[ "\$1" = -v ] && { echo 4.2; exit 0; }; echo "\$(date +%s.%N) ptp4l \$*" >> $SB/calls.log; exec -a "ptp4l \$*" sleep 100000
X
chmod +x "$SB"/bin/*
P4=PC4_attacker; [ "$RUN" = run1 ] && P4=PC4_standbyGM
for pair in "pc1 PC1_capture_NUC" "pc2 PC2_grandmaster_HPZ1" "pc3 PC3_slave_5Gbox" "pc4 $P4"; do set -- $pair
  d="$SB/$1/oran_lab"; mkdir -p "$d"; cp -r "$KIT/healer" "$KIT/pc4_standby.cfg" "$KIT/pc4_pmclog.sh" "$d/"
  cp "$KIT/perpc_$RUN/$2_$RUN.sh" "$d/runner.sh"
  if [ -n "${REAL_LABSH:-}" ]; then cp "$REAL_LABSH" "$d/lab.sh"; else
  printf '#!/bin/bash\necho "$(date +%%s.%%N) %s lab.sh $*" >> %s/calls.log; [ "$1" = status ] && echo "portState SLAVE"; exit 0\n' "$1" "$SB" > "$d/lab.sh"; fi
  for a in attack_forged_sync attack_fake_gm attack_flood attack_wholesecond ptp_common; do
    echo "import sys,time; open('$SB/calls.log','a').write(f'{time.time():.2f} $1 $a {sys.argv[1:]}\n'); time.sleep(2)" > "$d/$a.py"; done
  sed -i 's/^SEQ_RUN2=.*/SEQ_RUN2="a1_forged_sync:r1:ON b2_cpu_stress:r1:ON a2_fake_gm:r1:OFF null_switch:r1:ON"/; s/^SEQ_RUN1=.*/SEQ_RUN1="b3_gm_failover:r1:ON b3b_unplanned_failover:r1:OFF"/; s/^SEQ_RUN1_B4=.*/SEQ_RUN1_B4="b4_cable_pull:r1:ON"/' "$d/runner.sh"
done
sed -i 's/DEFAULT_IFACE="enp108s0"/DEFAULT_IFACE="lo"/' "$SB/pc3/oran_lab/runner.sh"
export PATH="$SB/bin:$PATH" S3_TEST_PRE=16 S3_TEST_INJ=6 S3_TEST_POST=6 S3_TEST_GAP=2 S3_TEST_CABLE=2
for pc in pc1 pc2 pc3 pc4; do
  ( cd "$SB/$pc/oran_lab"; if [ "$RUN" = run1 ]; then ORAN_DIR="$SB/$pc/oran_lab" bash runner.sh start > "$SB/${pc}_start.out" 2>&1; fi
    echo | ORAN_DIR="$SB/$pc/oran_lab" bash runner.sh sequence > "$SB/${pc}_seq.out" 2>&1
    if [ "$RUN" = run1 ]; then
      if [ "$pc" = pc3 ]; then { echo; sleep 18; echo; sleep 3; echo; } | ORAN_DIR="$SB/$pc/oran_lab" bash runner.sh sequence_b4 > "$SB/${pc}_b4.out" 2>&1
      else echo | ORAN_DIR="$SB/$pc/oran_lab" bash runner.sh sequence_b4 > "$SB/${pc}_b4.out" 2>&1; fi
      ORAN_DIR="$SB/$pc/oran_lab" bash runner.sh finish > "$SB/${pc}_finish.out" 2>&1
    fi ) &
done
wait; pkill -f "ptp4l -f $SB" 2>/dev/null; pkill -f "$SB/pc4/oran_lab/pc4_pmclog.sh" 2>/dev/null; echo "DONE $RUN"
