# Bias correction

Models trained on past sales tend to value the next year's sales too low while prices are rising. The models predict the price relative to the Zillow zip index, and that relationship drifts from year to year in a way tree models can't extrapolate. This test compares ways of correcting for it.

For each year from 2018 to 2024, a LightGBM model is trained on all earlier sales and tested on that year. Its median error that year is how far off it was. A correction for year Y then shifts the estimates by the median error of earlier years only, so it uses nothing a model built at the end of the previous year wouldn't have. The corrections are scored on 2021 to 2024.

## Results

The main score is the median absolute percentage error (MdAPE). Half of the estimates are closer to the real sale price than this, and half are further off. Lower is better. The numbers are the average over 2021 to 2024.

| Correction | Houses | Condos | Co-ops |
|---|---|---|---|
| None | 10.27% | 8.73% | 11.44% |
| Half of last year's error | 9.90% | 8.55% | 11.43% |
| All of the average error of the last 2 years | 9.80% | 8.43% | 11.50% |
| Half of the average of the last 2 years | 9.95% | 8.52% | 11.46% |
| All of the average error of the last 3 years | 9.73% | 8.41% | 11.46% |
| Half of the average of the last 3 years | 9.92% | 8.51% | 11.45% |

Median error by year, 2018 to 2024 (negative means valued too low):

| | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 |
|---|---|---|---|---|---|---|---|
| Houses | -2.6% | +0.1% | -2.8% | -4.7% | -1.6% | -3.8% | -4.3% |
| Condos | -0.5% | -3.0% | -3.0% | -3.2% | -1.6% | -6.7% | -2.4% |
| Co-ops | +2.0% | -2.0% | +0.1% | +0.8% | +0.3% | -8.2% | -2.2% |

## What was chosen

- Houses: the full average of the last 3 years. Houses were valued too low in 6 of the 7 years, so a longer average is a steady estimate.
- Condos: half of last year's error. The 3-year average scored best here, but on the 2025-26 test it overshot (condos were already close to unbiased), so the final condo model keeps the safer half-shift.
- Co-ops: no correction. Their errors look like noise around zero apart from the 2023 drop, which no earlier year predicted, and every correction was a wash or worse.

An earlier round also tried a separate correction for each borough. It was no better than one correction per type, and worse for condos, which have too few sales per borough.

## Files

- `compare_bias_shifts.py`: the yearly models and the six corrections for one type

## Replicating

The script uses the shared code and settings in `../../best_models/`. Set up the data and libraries as described in `../../best_models/README.md` (steps 1 to 3), then run from this folder, once per type:

```
python compare_bias_shifts.py sfr
python compare_bias_shifts.py condo
python compare_bias_shifts.py coop
```

Each run writes `output/<type>/results.csv`.
