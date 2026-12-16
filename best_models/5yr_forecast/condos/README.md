# Condos: 5-year forecast model

Estimates the sale price of a condo in New York City. Trained on sales from 2003 to 2020, tested on every condo sale from January 2021 to October 2026, with every input frozen at December 2020.

See `../README.md` for how the model works, the data it uses and how to rebuild it.

MdAPE is the median absolute percentage error: half of the estimates are closer to the real price than this. Bias is the typical direction of the error (negative means the model values homes too low).

## Accuracy

| Sales tested | MdAPE | Within 10% of the price | Within 20% | Bias |
|---|---|---|---|---|
| 67,136 | 11.25% | 45.2% | 75.6% | -7.1% |

## By year of sale

| Year | Sales | MdAPE | Within 10% | Within 20% | Bias |
|---|---|---|---|---|---|
| 2021 | 15,084 | 8.53% | 56.8% | 84.7% | -2.6% |
| 2022 | 13,498 | 10.62% | 47.3% | 79.9% | -7.7% |
| 2023 | 9,267 | 10.70% | 47.1% | 79.2% | -6.8% |
| 2024 | 9,869 | 12.63% | 40.3% | 72.8% | -8.8% |
| 2025 | 10,762 | 14.05% | 37.0% | 65.8% | -10.2% |
| 2026 | 8,656 | 14.65% | 35.3% | 64.3% | -11.3% |

## By borough

| Borough | Sales | MdAPE | Bias |
|---|---|---|---|
| Manhattan | 30,286 | 10.3% | -5.2% |
| Bronx | 1,987 | 14.4% | -11.4% |
| Brooklyn | 20,125 | 13.0% | -10.6% |
| Queens | 12,082 | 10.2% | -4.7% |
| Staten Island | 2,656 | 14.6% | -13.4% |

## By price

Sales split into ten equal groups by price, from the cheapest tenth (1) to the most expensive (10).

| Price group | MdAPE | Bias |
|---|---|---|
| 1 | 12.7% | -2.3% |
| 2 | 9.3% | -1.9% |
| 3 | 9.2% | -3.8% |
| 4 | 8.8% | -5.3% |
| 5 | 9.8% | -6.7% |
| 6 | 11.7% | -8.8% |
| 7 | 12.5% | -10.0% |
| 8 | 12.4% | -10.0% |
| 9 | 13.6% | -10.7% |
| 10 | 14.9% | -13.2% |

## Homes that sold before

| Sold before? | Sales | MdAPE | Bias |
|---|---|---|---|
| No | 37,651 | 12.5% | -7.6% |
| Yes | 29,485 | 10.0% | -6.6% |
