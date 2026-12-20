# Houses (1-3 family): 5-year nowcast model

Estimates the sale price of a house in New York City. Trained on sales from 2003 to 2020, tested on every house sale from January 2021 to October 2026, with inputs kept up to date at each sale.

See `../README.md` for how the model works, the data it uses and how to rebuild it.

MdAPE is the median absolute percentage error: half of the estimates are closer to the real price than this. Bias is the typical direction of the error (negative means the model values homes too low).

## Accuracy

| Sales tested | MdAPE | Within 10% of the price | Within 20% | Bias |
|---|---|---|---|---|
| 112,014 | 10.38% | 48.4% | 77.5% | -4.0% |

## By year of sale

| Year | Sales | MdAPE | Within 10% | Within 20% | Bias |
|---|---|---|---|---|---|
| 2021 | 24,507 | 9.12% | 53.9% | 81.3% | -3.4% |
| 2022 | 22,080 | 10.27% | 48.9% | 78.9% | -4.3% |
| 2023 | 16,525 | 10.02% | 49.9% | 77.5% | -2.3% |
| 2024 | 17,025 | 10.74% | 46.9% | 76.0% | -4.4% |
| 2025 | 17,805 | 11.68% | 43.3% | 74.5% | -5.6% |
| 2026 | 14,072 | 11.39% | 44.3% | 74.6% | -4.9% |

## By borough

| Borough | Sales | MdAPE | Bias |
|---|---|---|---|
| Manhattan | 1,127 | 19.6% | +4.1% |
| Bronx | 12,271 | 11.4% | -3.5% |
| Brooklyn | 31,213 | 12.4% | -4.4% |
| Queens | 44,680 | 9.8% | -3.8% |
| Staten Island | 22,723 | 8.6% | -4.5% |

## By price

Sales split into ten equal groups by price, from the cheapest tenth (1) to the most expensive (10).

| Price group | MdAPE | Bias |
|---|---|---|
| 1 | 25.8% | +25.5% |
| 2 | 8.7% | +1.3% |
| 3 | 7.8% | -2.6% |
| 4 | 8.3% | -4.4% |
| 5 | 8.5% | -4.8% |
| 6 | 8.7% | -4.8% |
| 7 | 9.1% | -4.3% |
| 8 | 11.2% | -8.5% |
| 9 | 12.2% | -9.6% |
| 10 | 16.9% | -14.0% |

## Homes that sold before

| Sold before? | Sales | MdAPE | Bias |
|---|---|---|---|
| No | 64,153 | 11.0% | -4.2% |
| Yes | 47,861 | 9.6% | -3.9% |
