# Model A: Individual Property Price Model

Model A estimates the sale price of a single home in New York City and tracks how that price changes over time. It covers the whole city and handles three property types separately: houses (1-3 family), condos and co-ops.

| | |
|---|---|
| Scale | Citywide, all five boroughs |
| Target city | New York City |
| Data | NYC sales 2003-2026, PLUTO, Zillow home values, ACRIS deeds, DOF assessment rolls, Realtor.com listings |
| Model | An equal average of LightGBM, CatBoost and XGBoost, one per property type |
| Accuracy | Median error of 9.79% on 74,528 sales from January 2025 to October 2026 |

Accuracy is measured as the median absolute percentage error: half of the estimates are closer to the real sale price than this, and half are further off.

| Type | Median error | Within 20% of the price |
|---|---|---|
| All types | 9.79% | 77.1% |
| Houses | 9.68% | 76.8% |
| Condos | 8.59% | 82.8% |
| Co-ops | 11.24% | 72.6% |

## What's in the repo

```
.
├── README.md                  this file
├── datasets/                  the six source datasets: download scripts, EDA notebooks, 1,000-row samples
│   ├── nyc_sales/             DOF property sales, 2003-2026 (the rows the models learn from)
│   ├── pluto/                 PLUTO tax lot details
│   ├── zillow/                Zillow home value index by zip code
│   ├── deeds/                 ACRIS deed records (used to remove non-market sales)
│   ├── dof_assessments/       DOF assessment rolls, FY2009-FY2027 (condo unit sizes, market values)
│   ├── realtor/               Realtor.com listings (bedrooms, bathrooms, size)
│   └── eda_utils.py           helper functions shared by the EDA notebooks
├── best_models/               the final models: results, settings and the code to rebuild them
│   ├── 1yr/                   the model to use: trained 2003-2024, tested 2025-26
│   ├── 5yr_nowcast/           a test of how a model ages without retraining (inputs kept current)
│   ├── 5yr_forecast/          a test of a model frozen at December 2020 (all inputs frozen)
│   ├── code/                  build the data table, train, score and predict
│   ├── config/                the settings each property type is trained with
│   └── requirements.txt       Python libraries and versions
└── testing_models/            the experiments that led to the final models
    ├── baseline/              simple models the final ones were measured against
    ├── old_final/             the first final model and what the assessment rolls added
    ├── unit_features/         floor and apartment line from the apartment number
    ├── model_blend/           LightGBM vs CatBoost vs XGBoost, alone and averaged
    ├── bias_correction/       correcting for homes valued too low while prices rise
    └── cleaning/              dropping estate sales and steep price drops from house training
```

Each of the three main folders has its own README with the details. So does each model folder and each experiment folder.

## Where to look

| To find | Look in |
|---|---|
| How accurate the model is, by type, year, borough and price | `best_models/1yr/README.md`, and `best_models/1yr/<type>/README.md` for one type |
| How the model works and how to rebuild it | `best_models/README.md` |
| How to estimate a price with a trained model | "Using a trained model" in `best_models/1yr/README.md` |
| Which inputs each model uses | `best_models/config/<type>/features.json` |
| How the datasets are joined and cleaned | `best_models/code/build_dataset.py` |
| Where each dataset comes from and how to download it | `datasets/README.md` |
| What the data looks like | `datasets/<dataset>/*_sample.csv` and the EDA notebook in each dataset folder |
| How the model ages over time | `best_models/5yr_nowcast/README.md` and `best_models/5yr_forecast/README.md` |
| Why the model is built the way it is | `testing_models/README.md`, then each experiment's README |
| What the simplest models scored | `testing_models/baseline/README.md` |

## Getting started

1. Install the libraries: `pip install -r best_models/requirements.txt`
2. Download the full datasets into `datasets/`, using the same file names as the samples without `_sample`. The steps for each dataset are in `datasets/README.md`.
3. Build the data table: `cd best_models/code && python build_dataset.py`
4. Train the models: `./train_all_models.sh` from the same folder, or one model at a time as shown in `best_models/README.md`.

The full datasets take about 45 GB of disk space.

## Not included

- The full datasets. Only 1,000-row random samples are in the repo; the full files are 120 MB to 21 GB each.
- The trained model files (3.3 GB, many over GitHub's 100 MB limit). `best_models/code/train_all_models.sh` rebuilds them.
- Generated output: the data table built by `build_dataset.py`, saved predictions, and the results the experiment scripts write when run. `.gitignore` keeps these out.
