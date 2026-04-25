#!/usr/bin/env bash
set -euo pipefail

DURATION="${DURATION:-60}"
INTERVAL="${INTERVAL:-5}"
OUT="${OUT:-resource_metrics.csv}"

echo "timestamp,cpu_percent,mem_used_mb,rx_bytes,tx_bytes" > "${OUT}"
for ((i=0; i< DURATION; i+=INTERVAL)); do
  TS=$(date +%s)
  CPU=$(top -bn1 | awk '/Cpu\(s\)/ {print 100-$8}')
  MEM=$(free -m | awk '/Mem:/ {print $3}')
  RX=$(cat /sys/class/net/eth0/statistics/rx_bytes 2>/dev/null || echo 0)
  TX=$(cat /sys/class/net/eth0/statistics/tx_bytes 2>/dev/null || echo 0)
  echo "${TS},${CPU},${MEM},${RX},${TX}" >> "${OUT}"
  sleep "${INTERVAL}"
done

echo "resource monitor done: ${OUT}"
