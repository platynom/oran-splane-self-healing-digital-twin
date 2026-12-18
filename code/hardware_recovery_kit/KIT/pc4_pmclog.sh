#!/usr/bin/env bash
# pc4_pmclog.sh <logfile> - polls the LOCAL ptp4l on PC4 once per second (Run 1 standby evidence).
out="$1"
while :; do
  echo "### $(date +%s.%N)"
  pmc -u -b 0 -d 24 'GET PORT_DATA_SET' 'GET TIME_STATUS_NP' 'GET PARENT_DATA_SET' 2>&1
  sleep 1
done >> "$out"
