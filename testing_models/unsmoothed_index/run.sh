#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../best_models/code"
PY="${PY:-python}"
ZIPX="--years 2014-2025 --train-sample all --ridge-max 1500000 --max-train 3500000 --extra schools,acs,hh"
$PY train_walkforward_monthly.py --level zip_all_raw --target all_12m $ZIPX --tag train_all_raw134
$PY train_walkforward_monthly.py --level zip_all_raw --target all_12m $ZIPX --cols ../config/columns_61.json --tag train_all_raw61
$PY county_jobs.py
$PY arima_benchmark.py zip_all_raw train_all_raw134
$PY national_model.py zip_all_raw train_all_raw134
$PY score_predictions.py --only testing_models/unsmoothed_index,best_models/national_average
