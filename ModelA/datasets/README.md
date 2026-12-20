# Datasets

The six public datasets behind the models in `../best_models/`. Each folder has the scripts that downloaded or built its data (where there are any), an EDA notebook with its outputs, and a 1,000-row random sample of each data file (`*_sample.csv`).

The full files are not in the repo. Together they take about 45 GB, and the assessment rolls alone are about 40 GB. To rebuild the models, download them as described below and save them in the same folder as their sample, with the same name minus `_sample`. For example, `pluto/pluto_sample.csv` becomes `pluto/pluto.csv`.

The samples are random rows from the whole file. They keep the original columns and values, so they show what the data looks like, but they are too small to train on.

## The datasets

| Folder | What it is | One row per | Years |
|---|---|---|---|
| `nyc_sales/` | NYC Department of Finance (DOF) property sales | Recorded sale | 2003 to 2026 |
| `pluto/` | PLUTO, the city's tax lot file (version 26v3) | Tax lot | Current snapshot |
| `zillow/` | Zillow Home Value Index (ZHVI) by zip code | Zip code and home type, with one column per month | March 2000 on |
| `deeds/` | ACRIS deed records | Deed document (master), plus the lots and parties on each deed | 2002 on (Staten Island 2003 on) |
| `dof_assessments/` | DOF final assessment rolls | Tax lot per fiscal year, including each condo unit | FY2009 to FY2027 |
| `realtor/` | Realtor.com listings | Listing or sale | 2017 on |

The city datasets link to each other through the BBL (borough, block and lot). Borough codes are 1 Manhattan, 2 Bronx, 3 Brooklyn, 4 Queens and 5 Staten Island. Zillow and Realtor.com have no BBL, so they are matched by zip code or address.

## Where each one comes from

### NYC DOF sales (`nyc_sales/`)

File: `historical_nyc.csv` (about 270 MB, 2.2 million sales).

Every recorded property sale in the five boroughs, with price, date, address, building class, size and year built. Download the yearly sales files from the [DOF annualized sales page](https://www.nyc.gov/site/finance/property/property-annualized-sales-update.page) (one file per borough per year) and combine them into one CSV with the columns shown in the sample.

### PLUTO (`pluto/`)

File: `pluto.csv` (about 460 MB).

Facts about every tax lot: zoning, building area, floors, units, year built, lot size and coordinates. Download the CSV from [NYC Open Data](https://data.cityofnewyork.us/City-Government/Primary-Land-Use-Tax-Lot-Output-PLUTO-/64uk-42ks/about_data). The models used version 26v3. PLUTO is a snapshot of today, so for older sales it describes the building as it is now.

### Zillow Home Value Index (`zillow/`)

File: `home_value_index.csv` (about 280 MB).

A smoothed monthly "typical home value" for each zip code. It is not a sale price. Download the ZHVI zip code files from [Zillow Research](https://www.zillow.com/research/data/). The file here stacks three of them with a `home_type` column in front: single-family (`sfr`), condo and co-op (`condo`), and all homes (`sfrcondo`).

### ACRIS deeds (`deeds/`)

Files: `deeds_master.csv`, `deeds_legals.csv` and `deeds_parties.csv` (about 1.2 GB together), plus two small code tables (`codes_document_control.csv`, `codes_property_types.csv`) that are in the repo in full.

Deed records from the city register. The models use them only to spot sales that weren't normal market sales, such as family transfers and estate sales. Everything comes from the NYC Open Data API. Run the scripts from the `deeds/` folder:

1. `deeds_master.csv` was pulled straight from the ACRIS Real Property Master dataset, limited to deed document types recorded from 2002 on. The list of types is in the docstring of `filter_deeds.py`.
2. `python3 fetch_paged.py` downloads the full ACRIS Legals and Parties tables into `raw/`.
3. `python3 filter_deeds.py` keeps only the rows for the deeds in `deeds_master.csv`.
4. ACRIS has no Staten Island deeds. `python3 fetch_staten_island.py` downloads Staten Island's transfer tax filings, which carry the same information. They were then added to the end of the three `deeds_*.csv` files. If you rerun `filter_deeds.py`, add them again afterwards.

### DOF assessment rolls (`dof_assessments/`)

Files: `roll_fy2009_2019_asmtroll_layout.csv`, `roll_fy2020_2027_propmast_layout.csv` and `roll_fy2009_2027_combined.csv` (9 GB, 10 GB and 21 GB). The models only need the combined file.

The city's yearly assessment of every tax lot. Unlike PLUTO it has a row for each condo unit, with the unit's size and share of the building, and a market value for every year. Run the scripts from the `dof_assessments/` folder:

1. `python3 fetch_rolls.py` downloads the roll zip files listed on the DOF [assessment roll archive](https://www.nyc.gov/site/finance/property/property-assessment-roll-archives.page) and [current assessments](https://www.nyc.gov/site/finance/property/property-assessments.page) pages into `raw/`.
2. `python3 build_rolls.py` turns them into one CSV per fiscal year.
3. `python3 combine_rolls.py` merges those into the three files above and checks every value.

The years before FY2020 use an older layout. The field definitions for both layouts are in `raw/`: `tarfieldcodes.pdf` for the old one and `layout-pts-property-master.xlsx` for the new one.

### Realtor.com listings (`realtor/`)

File: `nyc_listings.csv` (about 120 MB).

Listing details that the city data lacks: bedrooms, bathrooms, square feet and HOA or maintenance fees. Run `python3 pull_nyc.py` from the `realtor/` folder to pull sold, for-sale and pending listings for the five boroughs with the [HomeHarvest](https://github.com/ZacharyHampton/HomeHarvest) library, then `python3 pull_nyc.py combine` to merge them. The pull can be stopped and restarted. It drops the columns that would give away the sale price (`last_sold_price`, `price_per_sqft`, `list_price`, `estimated_value`). Realtor.com's data is subject to its terms of use.

## EDA notebooks

Each folder has an EDA (exploratory data analysis) notebook for its dataset, saved with its outputs: `nyc_sales/eda_nyc_sales.ipynb`, `pluto/eda_pluto.ipynb`, `zillow/eda_zillow.ipynb`, `deeds/eda_deeds.ipynb`, `dof_assessments/eda_dof_assessments.ipynb` and `realtor/eda_realtor.ipynb`. They share helper functions from `eda_utils.py`.

All six follow roughly the same steps:

- Load the data and keep the relevant rows, such as residential sales with a real price.
- Find missing values (counting zeros as missing where zero means "unknown") and columns that repeat another column.
- Compare ways of transforming the sale price (raw, square root, log, Box-Cox and others) by how skewed each one is, to choose what to model.
- Summary statistics for the important columns.
- Outliers, measured by how many rows fall far outside the middle half of the values (1.5 and 3 times the interquartile range).
- Pearson and Spearman correlations between each column and the sale price.
- How the values change over time.
- Findings: what to keep, drop or fix before modelling.

PLUTO, the assessment rolls and Zillow have no sale prices of their own. Their notebooks join them to the DOF sales first and measure everything against those prices. A few notebooks add checks specific to their data:

- Deeds: how the three tables relate, deeds recorded for $0, and a comparison with DOF sales.
- Assessment rolls: the two file layouts, condo unit rows, and a check that the market value doesn't leak the future sale price.
- Realtor.com: columns that leak the price, and listing dates against sale dates.
- Zillow: reshaping the month columns into rows, and how the index lines up with DOF prices at different time lags.
- NYC sales: homes that sold more than once.

## What you need

- Python 3 with pandas, numpy, matplotlib and scipy to run the notebooks, plus pyarrow for the assessment roll notebook.
- `homeharvest` (version 2.1.0) and `pydantic` for the Realtor.com pull.
- The deed and roll downloads only use Python's standard library.

The notebooks read the full files, not the samples. The file names are in each notebook's first code cell, so you can point one at a sample to try it. The PLUTO, assessment roll, Zillow and deeds notebooks also read `../nyc_sales/historical_nyc.csv` for the sale prices.
