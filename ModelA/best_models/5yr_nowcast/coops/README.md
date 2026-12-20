# Co-ops: 5-year nowcast model

Estimates the sale price of a co-op in New York City. Trained on sales from 2003 to 2020, tested on every co-op sale from January 2021 to October 2026, with inputs kept up to date at each sale.

See `../README.md` for how the model works, the data it uses and how to rebuild it.

MdAPE is the median absolute percentage error: half of the estimates are closer to the real price than this. Bias is the typical direction of the error (negative means the model values homes too low).

## Accuracy

| Sales tested | MdAPE | Within 10% of the price | Within 20% | Bias |
|---|---|---|---|---|
| 79,981 | 13.11% | 39.6% | 69.1% | -5.4% |

## By year of sale

| Year | Sales | MdAPE | Within 10% | Within 20% | Bias |
|---|---|---|---|---|---|
| 2021 | 16,662 | 10.20% | 49.2% | 76.8% | +0.5% |
| 2022 | 15,797 | 10.81% | 46.9% | 75.2% | -0.6% |
| 2023 | 12,186 | 13.90% | 36.7% | 67.7% | -7.6% |
| 2024 | 12,103 | 16.08% | 31.1% | 62.1% | -11.8% |
| 2025 | 12,656 | 15.01% | 33.8% | 64.5% | -10.0% |
| 2026 | 10,577 | 15.18% | 33.7% | 63.0% | -9.8% |

## By borough

| Borough | Sales | MdAPE | Bias |
|---|---|---|---|
| Manhattan | 38,865 | 14.0% | -5.8% |
| Bronx | 4,910 | 12.7% | -3.8% |
| Brooklyn | 12,958 | 12.1% | -5.3% |
| Queens | 22,688 | 12.4% | -5.5% |
| Staten Island | 560 | 12.8% | +1.1% |

## By price

Sales split into ten equal groups by price, from the cheapest tenth (1) to the most expensive (10).

| Price group | MdAPE | Bias |
|---|---|---|
| 1 | 13.5% | +6.5% |
| 2 | 11.0% | -1.4% |
| 3 | 10.9% | -3.8% |
| 4 | 12.1% | -5.2% |
| 5 | 12.3% | -3.0% |
| 6 | 12.1% | -4.4% |
| 7 | 11.4% | -5.7% |
| 8 | 13.5% | -8.3% |
| 9 | 15.9% | -12.2% |
| 10 | 21.9% | -20.0% |

## Homes that sold before

| Sold before? | Sales | MdAPE | Bias |
|---|---|---|---|
| No | 35,741 | 14.8% | -4.7% |
| Yes | 44,240 | 11.9% | -5.9% |
