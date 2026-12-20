#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ONLY="${1:-all}"

PY="${PY:-python}"
TRAIN="$PY train_walkforward_monthly.py"
C61=../config/columns_61.json
BY=../config/columns_61_by_dataset

ZIP="--years 2014-2025 --train-sample all --ridge-max 1500000 --max-train 3500000"
ZIPX="$ZIP --extra schools,acs,hh"
CITYX="$ZIP --extra schools"
MC="--train-sample all"

$PY split_large_files.py join

$PY build_panel_monthly.py metro county zip_all zip_all_raw city_all
$PY school_features.py
$PY make_col_lists.py

$TRAIN --level zip_all --target all_12m $ZIPX --tag train_all_long
$TRAIN --level zip_all --target all_12m $ZIPX --cols $C61 --tag train_all_cols61

$PY national_model.py zip_all train_all_long

if [ "$ONLY" = "main" ]; then
  $PY score_predictions.py --only best_models/main_model,best_models/main_model_61,best_models/national_average
  exit 0
fi

$PY arima_benchmark.py zip_all

$TRAIN --level zip_all --target all_12m $ZIPX --cols $C61 --no-split --tag train_all_nosplit61

$TRAIN --level zip_all_raw --target all_12m $ZIPX --tag train_all_raw134
$TRAIN --level zip_all_raw --target all_12m $ZIPX --cols $C61 --tag train_all_raw61
$PY county_jobs.py
$PY arima_benchmark.py zip_all_raw train_all_raw134
$PY national_model.py zip_all_raw train_all_raw134

for s in sfr condo rent; do
  $TRAIN --level zip_all --target ${s}_12m $ZIPX --tag train_all_long
  $TRAIN --level zip_all --target ${s}_12m $ZIPX --cols $BY/zip_all_${s}.json --tag train_all_cols61
  $PY arima_benchmark.py zip_all series=$s
done
for lv in metro county; do
  for s in all sfr condo rent; do
    $TRAIN --level $lv --target ${s}_12m $MC --tag train_all_fixed
    $TRAIN --level $lv --target ${s}_12m $MC --cols $BY/${lv}_${s}.json --tag train_all_cols61
    if [ "$s" = "all" ]; then $PY arima_benchmark.py $lv; else $PY arima_benchmark.py $lv series=$s; fi
  done
done
for s in all sfr condo rent; do
  $TRAIN --level city_all --target ${s}_12m $CITYX --tag train_all_long
done

$PY score_predictions.py

live() {
  local lv=$1 s=$2 ref=$3; shift 3
  $TRAIN --level $lv --target ${s}_12m "$@" --live --tag ${s}_${ref}
  $TRAIN --level $lv --target ${s}_12m "$@" --pending --tag ${s}_${ref}
}
live zip_all all train_all_long $ZIPX
$TRAIN --level zip_all --target all_12m $ZIPX --cols $C61 --live --tag all_train_all_cols61
$PY national_model.py zip_all all_train_all_long live
live zip_all_raw all train_all_raw134 $ZIPX
for s in sfr condo rent; do live zip_all $s train_all_long $ZIPX; done
for lv in metro county; do for s in all sfr condo rent; do live $lv $s train_all_fixed $MC; done; done
for s in all sfr condo rent; do live city_all $s train_all_long $CITYX; done
$PY future_forecasts.py
