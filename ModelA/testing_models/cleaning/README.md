# Cleaning house sales

The house models were thrown off by sales that weren't normal market sales. This test removes two kinds of them from the training data only, so every result is still scored on the same set of sales:

- Estate sales: an estate is the seller or buyer on the deed. About 11% of 2024 house sales.
- Steep drops: sold more than 40% below the home's previous sale, after adjusting for the zip index. About 1.4% of 2024 sales.

Using both rules removes about 12.5% of house sales from training. The models use the house settings of the final model, trained on sales up to the year before and tested on that year.

## Results

The main score is the median absolute percentage error (MdAPE). Half of the estimates are closer to the real sale price than this, and half are further off. Lower is better.

### Which sales to drop (`compare_cleaning_rules.py`)

| Dropped from training | LightGBM, 2024 | LightGBM, 2023 | Three-model average, 2024 |
|---|---|---|---|
| Nothing | 10.74% | 10.62% | 10.58% |
| Estate sales | 10.32% | 10.32% | 10.22% |
| Steep drops | 10.27% | 10.27% | 10.19% |
| Both | 9.94% | 9.96% | 9.84% |

Dropping both cut the error by about 0.7 points. Part of that gain is the same thing the bias correction in `../bias_correction/` fixes: these sales pull the estimates down, and removing them shrinks the bias from -4.4% to -2.6%.

### Together with the bias correction (`cleaning_with_bias_shift.py`)

Average MdAPE over 2021 to 2024:

| Training | Correction | MdAPE |
|---|---|---|
| All sales | None | 10.13% |
| All sales | Half of last year's error | 9.78% |
| All sales | All of the average error of the last 3 years | 9.58% |
| Both rules dropped | None | 9.54% |
| Both rules dropped | Half of last year's error | 9.40% |
| Both rules dropped | All of the average error of the last 3 years | 9.36% |

The cleaning still helps after the correction, by 0.22 points, and in every year from 2021 to 2024. The final house model uses both: the cleaning and the 3-year correction. With those two changes and three seeds per model, it scored 9.68% on the 2025-26 test, against 10.08% for the earlier house model without them.

## Files

- `compare_cleaning_rules.py`: the three cleaning rules, with LightGBM on 2023 and 2024 and the three-model average on 2024
- `cleaning_with_bias_shift.py`: the cleaning combined with six bias corrections, 2021 to 2024

The cleaning rules themselves are the `nonmarket()` function in `../../best_models/code/training.py`, which the final house model also uses.

## Replicating

The scripts use the shared code and settings in `../../best_models/`. Set up the data and libraries as described in `../../best_models/README.md` (steps 1 to 3), then run from this folder:

```
python compare_cleaning_rules.py
python cleaning_with_bias_shift.py
```

Each script writes its results to `output/<script name>/`.
