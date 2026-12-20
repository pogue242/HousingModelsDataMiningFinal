#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../best_models/code"
PY="${PY:-python}"
ZIPX="--years 2014-2025 --train-sample all --ridge-max 1500000 --max-train 3500000 --extra schools,acs,hh"
BY=../config/columns_61_by_dataset
CITYX="--years 2014-2025 --train-sample all --ridge-max 1500000 --max-train 3500000 --extra schools"
for s in sfr condo rent; do
  $PY train_walkforward_monthly.py --level zip_all --target ${s}_12m $ZIPX --tag train_all_long
  $PY train_walkforward_monthly.py --level zip_all --target ${s}_12m $ZIPX --cols $BY/zip_all_${s}.json --tag train_all_cols61
done
for lv in metro county; do
  for s in all sfr condo rent; do
    $PY train_walkforward_monthly.py --level $lv --target ${s}_12m --train-sample all --tag train_all_fixed
    $PY train_walkforward_monthly.py --level $lv --target ${s}_12m --train-sample all --cols $BY/${lv}_${s}.json \
        --tag train_all_cols61
  done
done
for s in all sfr condo rent; do
  $PY train_walkforward_monthly.py --level city_all --target ${s}_12m $CITYX --tag train_all_long
done
$PY score_predictions.py --only testing_models/other_datasets
