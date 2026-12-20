#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../best_models/code"
PY="${PY:-python}"
ZIPX="--years 2014-2025 --train-sample all --ridge-max 1500000 --max-train 3500000 --extra schools,acs,hh"
$PY arima_benchmark.py zip_all
for s in sfr condo rent; do $PY arima_benchmark.py zip_all series=$s; done
for lv in metro county; do
  $PY arima_benchmark.py $lv
  for s in sfr condo rent; do $PY arima_benchmark.py $lv series=$s; done
done
$PY score_predictions.py --only testing_models/arima
