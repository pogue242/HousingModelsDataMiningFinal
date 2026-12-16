# 5-year forecast models

These models estimate the sale price of a home in New York City. There is one for each property type: houses (1-3 family), condos and co-ops. They were trained on sales from 2003 to 2020 and then tested on every sale from January 2021 to October 2026.

They are a test, not a model to use. They answer the question: what would a model built in December 2020 have said about sales up to six years later? The settings and training sales are the same as in `../5yr_nowcast/`. The difference is in the inputs the test sales get.

"Forecast" means every input is frozen at December 2020. A sale in 2025 only gets what was known at the end of 2020: nearby sales, the home's last sale, the city's assessed value and the apartment-line inputs all stop at December 2020. The Zillow zip index is frozen at the value a December 2020 sale would use (October 2020). So the error includes every market move after 2020, the way a real forecast made in 2020 would.

## Results

The main score is the median absolute percentage error (MdAPE). Half of the estimates are closer to the real sale price than this, and half are further off. Lower is better. "Bias" is the typical direction of the error: a negative number means the model tends to value homes too low.

### Over the whole test period (Jan 2021 to Oct 2026)

| Type | Sales tested | MdAPE | Within 10% of the price | Within 20% | Bias |
|---|---|---|---|---|---|
| All types | 259,131 | 13.45% | 38.3% | 68.5% | -8.5% |
| Houses | 112,014 | 16.06% | 30.3% | 61.9% | -12.7% |
| Condos | 67,136 | 11.25% | 45.2% | 75.6% | -7.1% |
| Co-ops | 79,981 | 11.83% | 43.6% | 71.8% | -3.7% |

### By year of sale

| | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|
| Sales, all types | 56,253 | 51,375 | 37,978 | 38,997 | 41,223 | 33,305 |
| MdAPE, all types | 9.73% | 12.57% | 13.00% | 14.65% | 16.89% | 18.41% |
| Bias, all types | -3.6% | -8.7% | -7.6% | -9.9% | -12.8% | -14.9% |
| Within 10%, all types | 51.2% | 40.3% | 39.4% | 34.2% | 29.8% | 27.1% |
| Within 20%, all types | 80.0% | 73.0% | 71.2% | 66.1% | 58.7% | 54.3% |
| Nowcast MdAPE (`../5yr_nowcast/`) | 9.16% | 10.00% | 11.52% | 12.93% | 12.94% | 12.76% |

The error grows every year, from 9.7% in 2021 to 18.4% in 2026, and most of it is bias. The models don't know that prices rose after 2020, so they value homes lower and lower compared with what they sold for.

Houses are hit hardest because house prices rose the most. Their bias goes from -5.3% in 2021 to -21.6% in 2026, and their error reaches 23%.

Co-ops do better here (11.8%) than in the nowcast (13.1%). A guess at why: co-op prices rose less than the condo index they are measured against, so freezing the index at 2020 happens to suit co-ops.

The first year (2021) is close to the nowcast (9.7% against 9.2%). So a model that is rebuilt every year loses little by working from slightly old inputs.

Adding a forecast of market growth to the frozen index would probably remove much of the bias. That hasn't been tested.

### By borough (MdAPE, with bias in brackets)

| Borough | Houses | Condos | Co-ops |
|---|---|---|---|
| Manhattan | 19.8% (-4%) | 10.3% (-5%) | 12.6% (-3%) |
| Bronx | 18.1% (-14%) | 14.4% (-11%) | 11.9% (-4%) |
| Brooklyn | 16.7% (-12%) | 13.0% (-11%) | 11.9% (-6%) |
| Queens | 15.1% (-12%) | 10.2% (-5%) | 10.5% (-3%) |
| Staten Island | 16.2% (-14%) | 14.6% (-13%) | 15.3% (-8%) |

### Homes that sold before December 2020 (MdAPE)

| Sold before? | Houses | Condos | Co-ops |
|---|---|---|---|
| No | 16.8% | 12.5% | 14.0% |
| Yes | 14.9% | 10.0% | 10.4% |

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

No information from after December 2020 reaches a test sale. This was checked by adding a large fake jump to every sale price after 2020 and rebuilding the inputs: none of the test inputs changed.

## How the models work

Each property type has its own model. Each model is the average of three gradient-boosted tree models: [LightGBM](https://lightgbm.readthedocs.io/), [CatBoost](https://catboost.ai/) and [XGBoost](https://xgboost.readthedocs.io/).

The models don't predict the price directly. They predict how far the price is above or below the Zillow value for the home's zip code. Here that gap is added to the frozen October 2020 zip value to get the price. This is why the estimates can't follow the market after 2020.

| Type | Inputs | Copies of each model | Other settings |
|---|---|---|---|
| Houses | 37 | 3 (different random seeds, averaged) | Estate sales and sales more than 40% below the home's previous sale are left out of training. Estimates are raised by 0.2%, the average amount the model came in low on 2018, 2019 and 2020. |
| Condos | 50 | 1 | Estimates are raised by 1.35%, half of the amount the model came in low on 2020. |
| Co-ops | 55 | 3 | No adjustment |

Each adjustment was measured by training on the years before 2018, 2019 or 2020 and testing on that year, so it uses no data from the test period.

All types use the building and lot details, the location, the zip index, recent sale prices in the same building and the surrounding area, the home's own previous sale and the city's assessed value. Condos and co-ops also use the floor, read from the apartment number. Co-ops add earlier sales in the same line of apartments (for example every 4B, 5B and 6B in a building). The full list is in each type's `features.json`.

## Files

Each type folder (`houses/`, `condos/`, `coops/`) holds:

- `meta.json`: the inputs, the models in the average, the seeds, the adjustment, the training and test years and the mode (`forecast`)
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
   python train_model.py sfr   2020 5yr_forecast/houses forecast round2.json
   python train_model.py condo 2020 5yr_forecast/condos forecast round1.json
   python train_model.py coop  2020 5yr_forecast/coops  forecast round2.json
   ```

   The arguments are the property type, the last training year, the output folder, the mode and the settings file. The mode `forecast` is what freezes the inputs at December 2020.

Each run tests itself on the sales after 2020 adds its scores to the end of `results.csv` and rewrites `errors.csv` and `meta.json` in its folder, so you can compare your numbers with the ones above. At the end it reloads the saved model files and checks that they give the same predictions.

### Using a trained model

Run this from `best_models/code/`. The inputs have to be frozen the same way as in training:

```python
import numpy as np
import training, train_model
df, spec = training.type_data("condo", cutoff_mi=2020 * 12 + 11)  # inputs frozen at Dec 2020
fz = train_model.frozen_log_zhvi(df, 2020)                          # zip index frozen at Oct 2020
df = df.assign(log_zhvi=fz, rel=df.y - fz)
price = np.exp(train_model.predict("../5yr_forecast/condos", df))  # estimated price in dollars
```

Use `"sfr"` with `../5yr_forecast/houses` and `"coop"` with `../5yr_forecast/coops` for the other types.
