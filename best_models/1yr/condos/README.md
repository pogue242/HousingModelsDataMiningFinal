# Condos: 1-year model

Estimates the sale price of a condo in New York City. Trained on sales from 2003 to 2024, tested on every condo sale from January 2025 to October 2026.

See `../README.md` for how the model works, the data it uses and how to rebuild it.

MdAPE is the median absolute percentage error: half of the estimates are closer to the real price than this. Bias is the typical direction of the error (negative means the model values homes too low).

## Accuracy

| Sales tested | MdAPE | Within 10% of the price | Within 20% | Bias |
|---|---|---|---|---|
| 19,418 | 8.59% | 56.0% | 82.8% | +1.5% |

## By year of sale

| Year | Sales | MdAPE | Within 10% | Within 20% | Bias |
|---|---|---|---|---|---|
| 2025 | 10,762 | 8.07% | 58.5% | 84.3% | +0.8% |
| 2026 | 8,656 | 9.31% | 52.9% | 81.1% | +2.5% |

## By borough

| Borough | Sales | MdAPE | Bias |
|---|---|---|---|
| Manhattan | 8,898 | 8.6% | +2.9% |
| Bronx | 581 | 10.5% | -4.9% |
| Brooklyn | 5,514 | 9.1% | +0.7% |
| Queens | 3,682 | 8.3% | +0.2% |
| Staten Island | 743 | 6.8% | -0.5% |

## By price

Sales split into ten equal groups by price, from the cheapest tenth (1) to the most expensive (10).

| Price group | MdAPE | Bias |
|---|---|---|
| 1 | 10.6% | +4.6% |
| 2 | 8.5% | +3.5% |
| 3 | 8.0% | +2.0% |
| 4 | 8.3% | +3.7% |
| 5 | 8.2% | +2.5% |
| 6 | 8.6% | +1.5% |
| 7 | 8.5% | +1.2% |
| 8 | 8.1% | +0.9% |
| 9 | 8.1% | -1.0% |
| 10 | 10.1% | -4.7% |

## Homes that sold before

| Sold before? | Sales | MdAPE | Bias |
|---|---|---|---|
| No | 9,570 | 9.4% | +0.2% |
| Yes | 9,848 | 8.0% | +2.4% |
