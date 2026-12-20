#!/bin/bash
# Rebuilds the saved models in best_models/1yr, 5yr_nowcast and 5yr_forecast (houses and co-ops: round2.json; condos: round1.json).
# Needs best_models/data/*.parquet from build_dataset.py first. Logs go next to this script.
cd "$(dirname "$0")"
run() { python train_model.py "$@" > "train_$(echo $3 | tr / _).log" 2>&1 || echo "FAIL $*" >> train_status.log; }
for t in "sfr houses round2.json" "condo condos round1.json" "coop coops round2.json"; do
  set -- $t
  run $1 2024 1yr/$2 nowcast $3
  run $1 2020 5yr_nowcast/$2 nowcast $3
  run $1 2020 5yr_forecast/$2 forecast $3
done
echo "all done" >> train_status.log
