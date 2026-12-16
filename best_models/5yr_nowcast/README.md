# 5-year nowcast models

These models estimate the sale price of a home in New York City. There is one for each property type: houses (1-3 family), condos and co-ops. They were trained on sales from 2003 to 2020 and then tested on every sale from January 2021 to October 2026, without ever being retrained.

They are a test, not a model to use. They answer one question: if you build a model and never retrain it, how fast does it get worse? The settings are the same as in `../1yr/`; only the training years differ.

"Nowcast" means each test sale gets inputs that are up to date at the time of the sale: recent nearby sales, the home's own last sale and the Zillow zip index from 2 months before. Only the models themselves are frozen at 2020. For a version where the inputs are frozen too, see `../5yr_forecast/`.

## Results

The main score is the median absolute percentage error (MdAPE). Half of the estimates are closer to the real sale price than this, and half are further off. Lower is better. "Bias" is the typical direction of the error: a negative number means the model tends to value homes too low.

### Over the whole test period (Jan 2021 to Oct 2026)

| Type | Sales tested | MdAPE | Within 10% of the price | Within 20% | Bias |
|---|---|---|---|---|---|
| All types | 259,131 | 11.20% | 45.4% | 75.0% | -5.0% |
| Houses | 112,014 | 10.38% | 48.4% | 77.5% | -4.0% |
| Condos | 67,136 | 10.64% | 47.4% | 77.6% | -6.3% |
| Co-ops | 79,981 | 13.11% | 39.6% | 69.1% | -5.4% |

### By year of sale

| | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|
| Sales, all types | 56,253 | 51,375 | 37,978 | 38,997 | 41,223 | 33,305 |
| MdAPE, all types | 9.16% | 10.00% | 11.52% | 12.93% | 12.94% | 12.76% |
| Bias, all types | -1.9% | -3.2% | -5.3% | -8.0% | -8.0% | -7.2% |
| Houses | 9.12% | 10.27% | 10.02% | 10.74% | 11.68% | 11.39% |
| Condos | 8.17% | 8.87% | 11.40% | 13.41% | 12.95% | 12.39% |
| Co-ops | 10.20% | 10.81% | 13.90% | 16.08% | 15.01% | 15.18% |
| Within 10%, all types | 53.6% | 50.0% | 44.4% | 39.5% | 39.3% | 40.1% |
| Within 20%, all types | 81.2% | 79.2% | 74.2% | 70.1% | 70.3% | 70.1% |

In the first year the error is 9.2%, close to the 1-year models. It then grows until about 2024 and levels off near 13%. Most of the growth is bias: by 2024 the models value homes about 8% too low.

This happens because prices rose after 2020 compared with the Zillow index the models measure against (condos and co-ops rose about 10% more in 2023-24). Tree models can't predict a price level higher than anything in their training data, so they keep valuing homes at the 2020 relationship.

Houses hold up best (9.1% in 2021 to 11.7% in 2025). Co-ops do worst (10.2% to 16.1%).

For comparison, the 1-year models score about 9.8% on 2025-26, while these score about 12.9%. That gap is what you gain by retraining.

### By borough (MdAPE, with bias in brackets)

| Borough | Houses | Condos | Co-ops |
|---|---|---|---|
| Manhattan | 19.6% (+4%) | 11.0% (-6%) | 14.0% (-6%) |
| Bronx | 11.4% (-4%) | 12.2% (-8%) | 12.7% (-4%) |
| Brooklyn | 12.4% (-4%) | 10.8% (-7%) | 12.1% (-5%) |
| Queens | 9.8% (-4%) | 10.3% (-7%) | 12.4% (-6%) |
| Staten Island | 8.6% (-5%) | 7.3% (-2%) | 12.8% (+1%) |

### Homes that sold before (MdAPE)

| Sold before? | Houses | Condos | Co-ops |
|---|---|---|---|
| No | 11.0% | 11.5% | 14.8% |
| Yes | 9.6% | 9.8% | 11.9% |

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

| Type | Training sales (2003-2020) | Test sales (Jan 2021 to Oct 2026) |
|---|---|---|
| Houses | 376,720 | 112,014 |
| Condos | 195,914 | 67,136 |
| Co-ops | 256,469 | 79,981 |

A model never sees information from after a sale. Every input to a sale's estimate is at least 2 months older than the sale, and no sale from 2021 or later was used in training.

## How the models work

Each property type has its own model. Each model is the average of three gradient-boosted tree models: [LightGBM](https://lightgbm.readthedocs.io/), [CatBoost](https://catboost.ai/) and [XGBoost](https://xgboost.readthedocs.io/).

The models don't predict the price directly. They predict how far the price is above or below the Zillow value for the home's zip code, and that gap is turned back into a price. This means the models only have to learn what makes a home cheaper or pricier than its area.

| Type | Inputs | Copies of each model | Other settings |
|---|---|---|---|
| Houses | 37 | 3 (different random seeds, averaged) | Estate sales and sales more than 40% below the home's previous sale are left out of training. Estimates are raised by 0.2%, the average amount the model came in low on 2018, 2019 and 2020. |
| Condos | 50 | 1 | Estimates are raised by 1.35%, half of the amount the model came in low on 2020. |
| Co-ops | 55 | 3 | No adjustment |

Each adjustment was measured by training on the years before 2018, 2019 or 2020 and testing on that year, so it uses no data from the test period. They are small, so they don't make up for the rise after 2020.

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
   python train_model.py sfr   2020 5yr_nowcast/houses nowcast round2.json
   python train_model.py condo 2020 5yr_nowcast/condos nowcast round1.json
   python train_model.py coop  2020 5yr_nowcast/coops  nowcast round2.json
   ```

   The arguments are the property type, the last training year, the output folder, the mode and the settings file.

Each run tests itself on the sales after 2020 adds its scores to the end of `results.csv` and rewrites `errors.csv` and `meta.json` in its folder, so you can compare your numbers with the ones above. At the end it reloads the saved model files and checks that they give the same predictions.

### Using a trained model

Run this from `best_models/code/`:

```python
import numpy as np
import training, train_model
df, spec = training.type_data("condo")                         # inputs for every condo sale, up to date at each sale
price = np.exp(train_model.predict("../5yr_nowcast/condos", df))  # estimated price in dollars
```

Use `"sfr"` with `../5yr_nowcast/houses` and `"coop"` with `../5yr_nowcast/coops` for the other types.
