# 1-year models

These models estimate the sale price of a home in New York City. There is one for each property type: houses (1-3 family), condos and co-ops. They were trained on sales from 2003 to 2024 and tested on every sale from January 2025 to October 2026.

Of the three model sets in `best_models/`, this is the one to use for valuing a home. It is called "1-year" because it is meant to value sales in the year or two after training. As time passes its estimates drift low (see `../5yr_nowcast/`), so retrain it every year on the latest sales.

## Results

The main score is the median absolute percentage error (MdAPE). Half of the estimates are closer to the real sale price than this, and half are further off. Lower is better. "Bias" is the typical direction of the error: a positive number means the model tends to value homes a little high.

| Type | Sales tested | MdAPE | Within 10% of the price | Within 20% | Bias |
|---|---|---|---|---|---|
| All types | 74,528 | 9.79% | 50.8% | 77.1% | +0.8% |
| Houses | 31,877 | 9.68% | 51.2% | 76.8% | +0.5% |
| Condos | 19,418 | 8.59% | 56.0% | 82.8% | +1.5% |
| Co-ops | 23,233 | 11.24% | 45.8% | 72.6% | +0.5% |

So for a typical condo the estimate lands within about 9% of the price, and 4 in 5 condo estimates are within 20%.

By year of sale, the error is 9.51% for 2025 and 10.17% for 2026. Later sales are a little harder because the market has moved further from the training data.

### By borough (MdAPE)

| Borough | Houses | Condos | Co-ops |
|---|---|---|---|
| Manhattan | 20.3% | 8.6% | 12.4% |
| Bronx | 11.0% | 10.5% | 10.3% |
| Brooklyn | 11.5% | 9.1% | 10.4% |
| Queens | 9.3% | 8.3% | 10.0% |
| Staten Island | 7.3% | 6.8% | 12.0% |

Manhattan houses are the hardest. There are few of them (they're mostly condos and co-ops there).

### By price (MdAPE, with bias in brackets)

Sales are split into ten equal groups by price, from the cheapest tenth (1) to the most expensive (10).

| Price group | Houses | Condos | Co-ops |
|---|---|---|---|
| 1 (cheapest) | 34.0% (+34%) | 10.6% (+5%) | 14.0% (+12%) |
| 2 | 8.8% (+5%) | 8.5% (+3%) | 9.6% (+5%) |
| 3 | 7.4% (+2%) | 8.0% (+2%) | 9.0% (+2%) |
| 4 | 7.5% (0%) | 8.3% (+4%) | 9.7% (+1%) |
| 5 | 7.7% (0%) | 8.2% (+3%) | 11.1% (+2%) |
| 6 | 8.3% (+1%) | 8.6% (+1%) | 10.3% (+1%) |
| 7 | 8.5% (-3%) | 8.5% (+1%) | 9.8% (0%) |
| 8 | 9.4% (-4%) | 8.1% (+1%) | 11.3% (-1%) |
| 9 | 10.0% (-4%) | 8.1% (-1%) | 11.8% (-6%) |
| 10 (most expensive) | 14.8% (-8%) | 10.1% (-5%) | 19.0% (-16%) |

The model is most accurate in the middle of the market. It values the cheapest houses too high and the most expensive co-ops too low.

### Homes that sold before (MdAPE)

| Sold before? | Houses | Condos | Co-ops |
|---|---|---|---|
| No | 10.4% | 9.4% | 13.8% |
| Yes | 8.7% | 8.0% | 9.7% |

Homes with an earlier sale are easier to value, because that price tells the model a lot about the home.

The 2025-26 sales were used to choose between versions of the model, so these numbers are a little optimistic. A truly fresh test needs sales from after October 2026.

## Data

The models use six public datasets. The repo has a 1,000-row random sample of each in `../../datasets/`. The full files are too large for git.

| Dataset | What it adds | Where it comes from |
|---|---|---|
| NYC DOF sales (`nyc_sales/`) | Every recorded sale, 2003 to 2026, with price, date, address and building class. These are the rows the models learn from. | [NYC Department of Finance annualized sales](https://www.nyc.gov/site/finance/property/property-annualized-sales-update.page) |
| PLUTO (`pluto/`) | Facts about each tax lot: building size, floors, units, zoning, year built, coordinates. Version 26v3. | [NYC Open Data](https://data.cityofnewyork.us/City-Government/Primary-Land-Use-Tax-Lot-Output-PLUTO-/64uk-42ks/about_data) |
| Zillow home value index (`zillow/`) | A monthly typical home value for each zip code, by home type | [Zillow Research data](https://www.zillow.com/research/data/) (ZHVI by zip code) |
| ACRIS deeds (`deeds/`) | Deed records, used to spot sales that weren't normal market sales (family transfers, estates). They are only used for cleaning. | NYC Open Data API, downloaded by `fetch_paged.py` and `fetch_staten_island.py` |
| DOF assessment rolls (`dof_assessments/`) | The city's yearly market value and size for every lot and condo unit, FY2009 to FY2027 | nyc.gov, downloaded by `fetch_rolls.py`, then `build_rolls.py` and `combine_rolls.py` |
| Realtor.com listings (`realtor/`) | Bedrooms, bathrooms, square feet and HOA fee from listings | Pulled with the HomeHarvest library by `pull_nyc.py` |

Sales that don't look like normal market sales are left out of training and testing. That means sales flagged by the deed records, prices below a quarter or above four times the zip's typical value, and prices of $50 million or more.

| Type | Training sales (2003-2024) | Test sales (Jan 2025 to Oct 2026) |
|---|---|---|
| Houses | 448,598 | 31,877 |
| Condos | 243,632 | 19,418 |
| Co-ops | 313,217 | 23,233 |

A model never sees information from after a sale. Every input to a sale's estimate, such as nearby sales, the home's last sale and the zip index, is at least 2 months older than the sale. No sale from 2025 or later was used in training.

## How the models work

Each property type has its own model. Each model is the average of three gradient-boosted tree models: [LightGBM](https://lightgbm.readthedocs.io/), [CatBoost](https://catboost.ai/) and [XGBoost](https://xgboost.readthedocs.io/). The average beat each of the three on its own.

The models don't predict the price directly. They predict how far the price is above or below the Zillow value for the home's zip code, and that gap is turned back into a price. This means the models only have to learn what makes a home cheaper or pricier than its area.

| Type | Inputs | Copies of each model | Other settings |
|---|---|---|---|
| Houses | 37 | 3 (different random seeds, averaged) | Estate sales and sales more than 40% below the home's previous sale are left out of training. Estimates are raised by 1.8%, the average amount the model came in low on 2022, 2023 and 2024. |
| Condos | 50 | 1 | Estimates are raised by 1.2%, half of the amount the model came in low on 2024. |
| Co-ops | 55 | 3 | No adjustment |

The adjustment is there because models trained on past sales tend to come in low the next year while prices are rising. Each one was measured by training on the years before 2022, 2023 or 2024 and testing on that year, so it uses no 2025-26 data.

All types use the building and lot details, the location, the zip index, recent sale prices in the same building and the surrounding area, the home's own previous sale and the city's assessed value. Condos and co-ops also use the floor, read from the apartment number. Co-ops add earlier sales in the same line of apartments (for example every 4B, 5B and 6B in a building). The full list is in each type's `features.json`.

## Files

Each type folder (`houses/`, `condos/`, `coops/`) holds:

- `meta.json`: the inputs, the models in the average, the seeds, the adjustment and the training and test years
- `features.json`, `final.json` and `round1.json` or `round2.json`: copies of the settings the model was trained with
- `xgb_cats.json`: the category values each model was trained with, so text columns like zip code are read the same way when predicting
- `results.csv`: the score of each of the three models, their average and the adjustment runs
- `errors.csv`: the error by year, borough, price group, earlier sale and Realtor.com match
- `README.md`: this model's accuracy by year, borough, price group and earlier sale

`by_year.csv` has every score by type and year.

The trained model files (`*.cbm`, `lgb_s*.txt`, `xgb_s*.json`) are not in the repo. They are 1.1 GB for this folder and some are over GitHub's 100 MB file limit. The steps below rebuild them.

## Replicating the models

### What you need

- Python 3.14 (the version used; earlier 3.x versions will probably work, but they weren't tested)
- The libraries in `../requirements.txt`: pandas, numpy, pyarrow, LightGBM, CatBoost, XGBoost and scikit-learn
- About 45 GB of disk space for the full datasets (the assessment rolls alone are about 40 GB), and enough memory to work with them. The feature table takes about 1 GB of memory.
- To download the deeds, assessment rolls or listings yourself, the scripts in `../../datasets/` also need `homeharvest` (version 2.1.0) and `pydantic` for the Realtor.com pull.

### Steps

1. Install the libraries from the `best_models/` folder:

   ```
   pip install -r requirements.txt
   ```

2. Get the full datasets and put them in `datasets/` at the top of the repo, with the same file names as the samples but without `_sample`. For example, `nyc_sales/historical_nyc_sample.csv` becomes `nyc_sales/historical_nyc.csv`.

3. Build the data table. This writes parquet files into `best_models/data/`. The first run reads the 21 GB assessment roll and takes a few minutes longer.

   ```
   cd best_models/code
   python build_dataset.py
   ```

4. Train the models, still from `best_models/code/`. Each command trains one property type and saves it into this folder.

   ```
   python train_model.py sfr   2024 1yr/houses nowcast round2.json
   python train_model.py condo 2024 1yr/condos nowcast round1.json
   python train_model.py coop  2024 1yr/coops  nowcast round2.json
   ```

   The arguments are the property type, the last training year, the output folder, the mode and the settings file.

Each run tests itself on the sales after 2024 adds its scores to the end of `results.csv` and rewrites `errors.csv` and `meta.json` in its folder, so you can compare your numbers with the ones above. At the end it reloads the saved model files and checks that they give the same predictions.

To retrain on newer sales, add them to the sales data, rebuild the table, and change `2024` to the last full year of sales.

### Using a trained model

Run this from `best_models/code/`:

```python
import numpy as np
import training, train_model
df, spec = training.type_data("condo")                 # inputs for every condo sale, built the same way as in training
price = np.exp(train_model.predict("../1yr/condos", df))  # estimated price in dollars
```

Use `"sfr"` with `../1yr/houses` and `"coop"` with `../1yr/coops` for the other types.
