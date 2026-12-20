# Baseline models

The simple models that the final models in `../../best_models/` were measured against. All of them were trained on sales from 2003 to 2023 and tested on 2024 sales. That was before the assessment roll data was added and before the per-type models.

## Results

The main score is the median absolute percentage error (MdAPE). Half of the estimates are closer to the real sale price than this, and half are further off. Lower is better.

| Model | All types | Houses | Condos | Co-ops |
|---|---|---|---|---|
| Hedonic ridge regression | 17.9% | 14.5% | 20.8% | 22.0% |
| LightGBM, sales and Zillow data only | 17.9% | | | |
| LightGBM, all data of the time | 12.7% | 11.2% | 13.9% | 14.6% |
| For comparison: the final 1-year models (tested on 2025-26) | 9.79% | 9.68% | 8.59% | 11.24% |

Before these, an earlier round of the project measured a simpler baseline with no model at all: the median price for the sale's zip code and building class. It scored 25.0%. Its code is not in this repo.

## The models

The hedonic ridge regression (`model_comparison.py`) is a linear model. It predicts the price from the home's features, with each feature adding a fixed amount, the classic way to value housing. Text columns such as zip code become yes/no columns, and missing numbers are filled with the median. It is the baseline the tree models had to beat.

The LightGBM data test (`data_ablation.py`) starts with only the sales records and the Zillow zip index, then adds one dataset at a time to see what each one is worth:

| Data used | MdAPE |
|---|---|
| Sales and Zillow, predicting the log price | 18.0% |
| Sales and Zillow, predicting the price relative to Zillow | 17.9% |
| + PLUTO (building and lot details) | 16.3% |
| + Realtor.com (bedrooms, bathrooms, size) | 14.6% |
| + recent sales in the same building and nearby | 14.3% |
| + the home's own previous sale | 12.7% |

Predicting the price relative to the Zillow index, rather than the price itself, worked about as well (12.7% against 12.9% with all the data), and the final models kept it.

`model_comparison.py` also compares LightGBM settings, CatBoost and blends of them. Adding the ridge model to the LightGBM and CatBoost blend made it worse (12.5% against 12.3%), so it was dropped.

## Files

- `data_ablation.py`: the data test
- `model_comparison.py`: the ridge model and the tree model comparison

Running them writes `data_ablation.csv` and `model_comparison.csv` next to the scripts, with the share of estimates within 10% and 20% of the price, the error on the log scale (RMSE) and R² for every model. The numbers above come from the original runs.

## Replicating

The scripts use the shared code in `../../best_models/code/`. Set up the data and libraries as described in `../../best_models/README.md` (steps 1 to 3), then run from this folder:

```
python data_ablation.py
python model_comparison.py 2003
```

`data_ablation.py` must run first. It writes `feat.parquet`, which `model_comparison.py` reads. The number after `model_comparison.py` is the first training year.

The numbers will not match the tables above exactly. The data cleaning has changed since these runs. For example, Staten Island deed records were added, so more non-market sales are now removed.
