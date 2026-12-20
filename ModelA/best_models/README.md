# Best models

These models estimate the sale price of a home in New York City. There is a separate model for each of three property types: houses (1-3 family), condos and co-ops.

The folders hold three versions of the same setup. They differ in how much data they were trained on and in what they are meant to show.

| Folder | Trained on sales from | Tested on sales from | Use it for |
|---|---|---|---|
| `1yr/` | 2003 to 2024 | Jan 2025 to Oct 2026 | Valuing a home today. This is the one to use. |
| `5yr_nowcast/` | 2003 to 2020 | Jan 2021 to Oct 2026 | Seeing how a model gets worse when it isn't retrained but still gets up-to-date inputs |
| `5yr_forecast/` | 2003 to 2020 | Jan 2021 to Oct 2026 | Seeing what a model built in Dec 2020 would have said about later sales, with every input frozen at that date |

The two 5-year folders are tests of how a model ages. Neither is meant for valuing homes. If you need a current value, retrain `1yr/` on the latest sales.

## Results

The main score is the median absolute percentage error (MdAPE). Half of the estimates are closer to the real sale price than this, and half are further off. Lower is better.

### 1yr (tested on 74,528 sales from 2025 and 2026)

| Type | Sales tested | MdAPE | Within 10% of the price | Within 20% |
|---|---|---|---|---|
| All types | 74,528 | 9.79% | 50.8% | 77.1% |
| Houses | 31,877 | 9.68% | 51.2% | 76.8% |
| Condos | 19,418 | 8.59% | 56.0% | 82.8% |
| Co-ops | 23,233 | 11.24% | 45.8% | 72.6% |

The model does worst on the cheapest houses (34% error), the most expensive co-ops (19%) and houses in Manhattan (20%). Units that sold before are easier to value than ones that never did. For co-ops that's 9.7% with an earlier sale and 13.8% without one.

The 2025-26 sales were used to choose between versions of the model, so 9.79% is a little optimistic. A truly fresh test needs sales from after Oct 2026.

### 5yr_nowcast and 5yr_forecast (tested on 259,131 sales from 2021 to 2026)

MdAPE for all types, by the year of the sale:

| | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | All years |
|---|---|---|---|---|---|---|---|
| Nowcast | 9.16% | 10.00% | 11.52% | 12.93% | 12.94% | 12.76% | 11.20% |
| Forecast | 9.73% | 12.57% | 13.00% | 14.65% | 16.89% | 18.41% | 13.45% |

By type, over all years:

| Type | Nowcast | Forecast |
|---|---|---|
| Houses | 10.38% | 16.06% |
| Condos | 10.64% | 11.25% |
| Co-ops | 13.11% | 11.83% |

Most of the extra error comes from the models valuing homes too low. Prices rose after 2020, and tree models can't predict a price level higher than anything they were trained on. The forecast models are hit hardest because they don't see any of the rise. By 2026 they value houses about 22% too low. A model that is retrained every year avoids most of this.

Each folder's own `README.md` has more detail, and `errors.csv` in each type folder breaks the error down by year, borough, price range and whether the home sold before.

## Data

The models use six public datasets. The repo has a 1,000-row random sample of each in `../datasets/`. The full files are too large for git.

| Dataset | What it adds | Where it comes from |
|---|---|---|
| NYC DOF sales (`nyc_sales/`) | Every recorded sale, 2003 to 2026, with price, date, address and building class. These are the rows the models learn from. | [NYC Department of Finance annualized sales](https://www.nyc.gov/site/finance/property/property-annualized-sales-update.page) |
| PLUTO (`pluto/`) | Facts about each tax lot: building size, floors, units, zoning, year built, coordinates. Version 26v3. | [NYC Open Data](https://data.cityofnewyork.us/City-Government/Primary-Land-Use-Tax-Lot-Output-PLUTO-/64uk-42ks/about_data) |
| Zillow home value index (`zillow/`) | A monthly typical home value for each zip code, by home type | [Zillow Research data](https://www.zillow.com/research/data/) (ZHVI by zip code) |
| ACRIS deeds (`deeds/`) | Deed records, used to spot sales that weren't normal market sales (family transfers, estates). They are only used for cleaning. | NYC Open Data API, downloaded by `fetch_paged.py` and `fetch_staten_island.py` |
| DOF assessment rolls (`dof_assessments/`) | The city's yearly market value and size for every lot and condo unit, FY2009 to FY2027 | nyc.gov, downloaded by `fetch_rolls.py`, then `build_rolls.py` and `combine_rolls.py` |
| Realtor.com listings (`realtor/`) | Bedrooms, bathrooms, square feet and HOA fee from listings | Pulled with the HomeHarvest library by `pull_nyc.py` |

`code/build_dataset.py` joins these into one table with one row per sale: 1,246,859 residential sales over $10,000. Sales that don't look like normal market sales are left out of training and testing. That means sales flagged by the deed records, prices below a quarter or above four times the zip's typical value, and prices of $50 million or more. This leaves 1,126,302 sales.

A model never sees information from after a sale. Every input to a sale's estimate, such as nearby sales, the home's last sale and the zip index, is at least 2 months older than the sale.

## How the models work

Each property type has its own model. Each model is the average of three gradient-boosted tree models: [LightGBM](https://lightgbm.readthedocs.io/), [CatBoost](https://catboost.ai/) and [XGBoost](https://xgboost.readthedocs.io/). The average beat each of the three on its own and also beat one model shared by all types.

The models don't predict the price directly. They predict how far the price is above or below the Zillow value for the home's zip code, and that gap is turned back into a price. This means the models only have to learn what makes a home cheaper or pricier than its area.

| Type | Inputs | Copies of each model | Other settings |
|---|---|---|---|
| Houses | 37 | 3 (different random seeds, averaged) | Estate sales and sales more than 40% below the home's previous sale are left out of training. The estimates are raised a little to make up for the rise in prices described below. |
| Condos | 50 | 1 | The estimates are raised a little, by half of the previous year's error. |
| Co-ops | 55 | 3 | No adjustment |

All types use the building and lot details, the location, the zip index, recent sale prices in the same building and the surrounding area, the home's own previous sale and the city's assessed value. Condos and co-ops also use the floor, read from the apartment number. Co-ops add earlier sales in the same line of apartments (for example every 4B, 5B and 6B in a building). Those co-op inputs cut the co-op error by about 3 percentage points. The full list is in each type's `features.json`.

The adjustment for houses and condos is there because models trained on past sales tend to come in low the next year while prices are rising. The amount is measured on years before the test period.

## Folders

- `code/` holds the scripts. `build_dataset.py` joins the raw datasets into the sales table. `base_features.py` builds the inputs every type shares, and `training.py` fits, scores and records the models. `unit_number_features.py`, `condo_unit_features.py` and `coop_unit_features.py` add the condo and co-op inputs read from the apartment number. `train_model.py` trains and saves one model and has `predict()` for using it. `train_all_models.sh` rebuilds all nine. `rolling_validation.py` is the year-by-year check used to choose the settings.
- `config/<type>/` holds the settings the scripts read: the inputs (`features.json`), the three-model average (`final.json`) and the training rules (`round1.json`, `round2.json`).
- `1yr/`, `5yr_nowcast/` and `5yr_forecast/` hold one folder per type with the results and settings of each model. `xgb_cats.json` lists the category values each model was trained with. The scripts need it to read text columns like zip code the same way when predicting.
- The trained model files (`*.cbm`, `lgb_s*.txt`, `xgb_s*.json`) are not in the repo. They add up to 3.3 GB and many are over GitHub's 100 MB file limit. The steps below rebuild them.

## Replicating the models

### What you need

- Python 3.14 (the version used; earlier 3.x versions will probably work, but they weren't tested)
- The libraries in `requirements.txt`: pandas, numpy, pyarrow, LightGBM, CatBoost, XGBoost and scikit-learn
- About 45 GB of disk space for the full datasets (the assessment rolls alone are about 40 GB), and enough memory to work with them. The feature table takes about 1 GB of memory.
- To download the deeds, assessment rolls or listings yourself, the scripts in `../datasets/` also need `homeharvest` (version 2.1.0) and `pydantic` for the Realtor.com pull.

### Steps

1. Install the libraries:

   ```
   pip install -r requirements.txt
   ```

2. Get the full datasets and put them in `../datasets/`, with the same file names as the samples but without `_sample`. For example, `nyc_sales/historical_nyc_sample.csv` becomes `nyc_sales/historical_nyc.csv`. The table under "Data" says where each one comes from.

3. Build the data table. This writes parquet files into `best_models/data/`. The first run reads the 21 GB assessment roll and takes a few minutes longer.

   ```
   cd code
   python build_dataset.py
   ```

4. Train the model you want. Run these from `code/`. Each command trains one property type and saves it into the folder named in the command.

   1yr models (trained through 2024):

   ```
   python train_model.py sfr   2024 1yr/houses nowcast round2.json
   python train_model.py condo 2024 1yr/condos nowcast round1.json
   python train_model.py coop  2024 1yr/coops  nowcast round2.json
   ```

   5yr_nowcast models (trained through 2020):

   ```
   python train_model.py sfr   2020 5yr_nowcast/houses nowcast round2.json
   python train_model.py condo 2020 5yr_nowcast/condos nowcast round1.json
   python train_model.py coop  2020 5yr_nowcast/coops  nowcast round2.json
   ```

   5yr_forecast models (trained through 2020, inputs frozen at Dec 2020):

   ```
   python train_model.py sfr   2020 5yr_forecast/houses forecast round2.json
   python train_model.py condo 2020 5yr_forecast/condos forecast round1.json
   python train_model.py coop  2020 5yr_forecast/coops  forecast round2.json
   ```

   Or run all nine at once with `./train_all_models.sh`. It writes a log for each run next to the script.

Each run tests itself on the years after its training data adds its scores to the end of `results.csv` and rewrites `errors.csv` and `meta.json` in its folder, so you can compare your numbers with the ones above. At the end it reloads the saved model files and checks that they give the same predictions.

### Using a trained model

```python
import training, train_model
df, spec = training.type_data("condo")             # inputs for every condo sale, built the same way as in training
log_price = train_model.predict("../1yr/condos", df)  # predicted log price; use numpy.exp(log_price) for dollars
```

To value a home that hasn't sold recently, add it to the data as a sale dated today and run it through the same steps. The original project did this for every property with a separate script (`predictions/build.py`), which isn't in this repo.
