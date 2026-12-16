# Old final model

The first final model, before the per-type models in `../../best_models/`. It was trained on sales from 2003 to 2024 and tested on every sale from January 2025 to October 2026. The final models are compared against it.

The model is one LightGBM per property type, averaged 50/50 with one CatBoost model shared by all types.

## Results

The main score is the median absolute percentage error (MdAPE). Half of the estimates are closer to the real sale price than this, and half are further off. Lower is better.

| Model | All types | Houses | Condos | Co-ops |
|---|---|---|---|---|
| Old final model, before the assessment rolls | 12.1% | 10.9% | 11.9% | 14.7% |
| Old final model, with the assessment rolls | 11.1% | 10.5% | 9.1% | 14.6% |
| For comparison: the final 1-year models | 9.79% | 9.68% | 8.59% | 11.24% |

## What the new data added

`new_data_gains.py` measures what the two late additions were worth: the Staten Island deed records (used to remove non-market sales) and the city's assessment rolls (each condo unit's size, its share of the building and a yearly market value). It uses LightGBM only and adds one change at a time, tested on 2024:

| Change | All types | Condos |
|---|---|---|
| Old data | 12.7% | 14.0% |
| + Staten Island deed cleaning | 12.5% | 13.7% |
| + unit size and share from the rolls | 11.6% | 9.7% |
| + market value from the rolls | 11.4% | 9.8% |

The unit size is what helped: condos went from 14.0% to 9.7%, because PLUTO only describes the whole building. Houses and co-ops barely changed. Co-ops have no unit rows in the rolls, so their error stayed near 15%. The co-op unit features in `../unit_features/` came next.

On the 2025-26 sales, the same LightGBM-only comparison gives 12.3% with the old data and 11.3% with the new.

## Forecast mode

`old_final_model.py` also tests the model as a forecast made at the end of 2024: every input is frozen at November 2024, and the Zillow index is projected forward. With the rolls:

| How the index is projected | 2025-26 MdAPE |
|---|---|
| Kept flat | 11.8% |
| Half of the past year's growth | 11.5% |
| All of the past year's growth | 11.4% |
| The true index (best possible) | 11.4% |

Error grows with the forecast horizon, from about 11% in the first 6 months to about 12-13% after a year.

## Files

- `old_final_model.py`: trains the old final model and scores it as a nowcast and as a forecast
- `new_data_gains.py`: the new data test and an error breakdown by type, borough, price and other groups

## Replicating

The scripts use the shared code in `../../best_models/code/`. Set up the data and libraries as described in `../../best_models/README.md` (steps 1 to 3), then run from this folder:

```
python old_final_model.py 2003 '{"feature_fraction": 0.5}' 0.5 NEW
python new_data_gains.py
```

The arguments are the first training year, the LightGBM settings, the LightGBM weight in the average, and the input set (`NEW` with the rolls, `ALL` without). Each script writes its results to CSV files in this folder.

The 12.1% result without the rolls was run before the Staten Island deed cleaning was added, so rerunning with `ALL` gives a slightly different number.
