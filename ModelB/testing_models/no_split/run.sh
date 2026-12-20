#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../best_models/code"
PY="${PY:-python}"
ZIPX="--years 2014-2025 --train-sample all --ridge-max 1500000 --max-train 3500000 --extra schools,acs,hh"
$PY train_walkforward_monthly.py --level zip_all --target all_12m $ZIPX --cols ../config/columns_61.json --no-split \
    --tag train_all_nosplit61
$PY score_predictions.py --only testing_models/no_split
