#!/usr/bin/env bash
# fetch_datasets.sh - public benchmark data (small): LogHub-2k (16 systems) and the loglizer HDFS
# 100k subset with block labels.  Files already present are kept.  The HDFS files are checked by
# SHA-256 so every published number is reproducible from the same bytes.
set -euo pipefail
cd "$(dirname "$0")/.."

DEST="data/loghub2k"
mkdir -p "$DEST"
SYSTEMS=(Android Apache BGL Hadoop HDFS HPC HealthApp Linux Mac OpenSSH OpenStack Proxifier Spark Thunderbird Windows Zookeeper)
BASE="https://raw.githubusercontent.com/logpai/loghub/master"
for S in "${SYSTEMS[@]}"; do
  for F in "${S}_2k.log" "${S}_2k.log_structured.csv" "${S}_2k.log_templates.csv"; do
    if [ -f "$DEST/$F" ]; then continue; fi
    if curl -fsSL --max-time 60 -o "$DEST/$F" "$BASE/$S/$F"; then
      echo "ok   $F"
    else
      rm -f "$DEST/$F"
      echo "miss $F (skipped)"
    fi
  done
done
echo "LogHub-2k in $DEST/"

HDFS="data/hdfs"
mkdir -p "$HDFS"
LOGLIZER="https://raw.githubusercontent.com/logpai/loglizer/master/data/HDFS"
declare -A SHA=(
  [HDFS_100k.log_structured.csv]=0b18e7d3e0bd991d3fc5d1c8b6a2a172fa268fd533d93a06c8ffe90130f4f213
  [anomaly_label.csv]=78de297d3862e37295951484028c1749bee4e3f06c2d563242c9d1999ff1abb0
)
for F in "${!SHA[@]}"; do
  if [ ! -f "$HDFS/$F" ] && ! curl -fsSL --max-time 120 -o "$HDFS/$F" "$LOGLIZER/$F"; then
    rm -f "$HDFS/$F"
    echo "miss $F (HDFS detection rows will be skipped)"
    continue
  fi
  if [ "$(sha256sum "$HDFS/$F" | cut -d' ' -f1)" != "${SHA[$F]}" ]; then
    echo "bad  $F: SHA-256 differs from the published file; removed" >&2
    rm -f "$HDFS/$F"
    exit 1
  fi
  echo "ok   $F (sha256 verified)"
done
echo "HDFS 100k in $HDFS/"
