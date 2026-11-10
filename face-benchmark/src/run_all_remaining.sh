#!/usr/bin/env bash
# Runs the remaining benchmark steps one after another (no CPU contention between them).
set -u
cd "$(dirname "$0")"
PY=../.venv/Scripts/python.exe
LOG=../results/run_all.log
echo "start $(date)" > "$LOG"

echo "== 1/5 detector tuning (dev 300 images)" | tee -a "$LOG"
$PY tune_detector.py --split dev 2>&1 | grep -av "it/s\|s/it\|WARN" >> "$LOG"

echo "== 2/5 AuraFace on AgeDB-30 (pre-aligned)" | tee -a "$LOG"
$PY -c "
import json
from eval_recognition import prealigned_eval
from pipeline import AuraFace
r = json.load(open('../results/recognition.json'))
r['AuraFace_prealigned'] = prealigned_eval(AuraFace(), ('agedb_30',))
json.dump(r, open('../results/recognition.json', 'w'), indent=2)
" 2>&1 | grep -av "it/s\|s/it\|WARN" >> "$LOG"

echo "== 3/5 recognition improvements (mirror, QE, clustering)" | tee -a "$LOG"
$PY improve_recognition.py 2>&1 | grep -av "it/s\|s/it\|WARN" >> "$LOG"

echo "== 4/5 detector tuning (test 1000 images)" | tee -a "$LOG"
$PY tune_detector.py --split test 2>&1 | grep -av "it/s\|s/it\|WARN" >> "$LOG"

echo "== 5/5 24 MP speed test" | tee -a "$LOG"
$PY run_on_photos.py 2>&1 | grep -av "it/s\|s/it\|WARN" >> "$LOG"

echo "done $(date)" >> "$LOG"
