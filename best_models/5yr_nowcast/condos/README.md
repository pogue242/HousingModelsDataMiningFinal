# Condos: 5-year nowcast model

Estimates the sale price of a condo in New York City. Trained on sales from 2003 to 2020, tested on every condo sale from January 2021 to October 2026, with inputs kept up to date at each sale.

See `../README.md` for how the model works, the data it uses and how to rebuild it.

MdAPE is the median absolute percentage error: half of the estimates are closer to the real price than this. Bias is the typical direction of the error (negative means the model values homes too low).

## Accuracy

| Sales tested | MdAPE | Within 10% of the price | Within 20% | Bias |
|---|---|---|---|---|
| 67,136 | 10.64% | 47.4% | 77.6% | -6.3% |

## By year of sale

| Year | Sales | MdAPE | Within 10% | Within 20% | Bias |
|---|---|---|---|---|---|
| 2021 | 15,084 | 8.17% | 58.1% | 85.9% | -1.5% |
| 2022 | 13,498 | 8.87% | 55.4% | 84.6% | -3.8% |
| 2023 | 9,267 | 11.40% | 44.6% | 76.8% | -8.5% |
| 2024 | 9,869 | 13.41% | 37.1% | 69.7% | -11.3% |
| 2025 | 10,762 | 12.95% | 39.2% | 70.2% | -10.0% |
| 2026 | 8,656 | 12.39% | 41.3% | 71.4% | -8.6% |

## By borough

| Borough | Sales | MdAPE | Bias |
|---|---|---|---|
| Manhattan | 30,286 | 11.0% | -6.2% |
| Bronx | 1,987 | 12.2% | -8.1% |
| Brooklyn | 20,125 | 10.8% | -6.7% |
| Queens | 12,082 | 10.3% | -6.9% |
| Staten Island | 2,656 | 7.3% | -2.1% |

## By price

Sales split into ten equal groups by price, from the cheapest tenth (1) to the most expensive (10).

| Price group | MdAPE | Bias |
|---|---|---|
| 1 | 10.9% | -0.2% |
| 2 | 9.2% | -2.4% |
| 3 | 9.3% | -4.4% |
| 4 | 8.8% | -4.6% |
| 5 | 9.0% | -5.1% |
| 6 | 10.7% | -7.2% |
| 7 | 11.4% | -8.4% |
| 8 | 11.6% | -9.0% |
| 9 | 12.5% | -10.1% |
| 10 | 15.0% | -13.4% |

## Homes that sold before

| Sold before? | Sales | MdAPE | Bias |
|---|---|---|---|
| No | 35,804 | 11.5% | -6.9% |
| Yes | 31,332 | 9.8% | -5.8% |
