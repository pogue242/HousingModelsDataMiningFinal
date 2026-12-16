# Houses (1-3 family): 5-year forecast model

Estimates the sale price of a house in New York City. Trained on sales from 2003 to 2020, tested on every house sale from January 2021 to October 2026, with every input frozen at December 2020.

See `../README.md` for how the model works, the data it uses and how to rebuild it.

MdAPE is the median absolute percentage error: half of the estimates are closer to the real price than this. Bias is the typical direction of the error (negative means the model values homes too low).

## Accuracy

| Sales tested | MdAPE | Within 10% of the price | Within 20% | Bias |
|---|---|---|---|---|
| 112,014 | 16.06% | 30.3% | 61.9% | -12.7% |

## By year of sale

| Year | Sales | MdAPE | Within 10% | Within 20% | Bias |
|---|---|---|---|---|---|
| 2021 | 24,507 | 10.26% | 49.0% | 79.3% | -5.3% |
| 2022 | 22,080 | 14.68% | 32.2% | 67.7% | -11.8% |
| 2023 | 16,525 | 15.08% | 32.0% | 66.4% | -11.5% |
| 2024 | 17,025 | 17.49% | 24.7% | 58.5% | -14.8% |
| 2025 | 17,805 | 20.74% | 18.3% | 47.5% | -18.8% |
| 2026 | 14,072 | 22.98% | 15.0% | 39.8% | -21.6% |

## By borough

| Borough | Sales | MdAPE | Bias |
|---|---|---|---|
| Manhattan | 1,127 | 19.8% | -3.9% |
| Bronx | 12,271 | 18.1% | -14.4% |
| Brooklyn | 31,213 | 16.7% | -12.4% |
| Queens | 44,680 | 15.1% | -11.7% |
| Staten Island | 22,723 | 16.2% | -14.4% |

## By price

Sales split into ten equal groups by price, from the cheapest tenth (1) to the most expensive (10).

| Price group | MdAPE | Bias |
|---|---|---|
| 1 | 19.0% | +12.2% |
| 2 | 12.0% | -7.4% |
| 3 | 13.9% | -11.9% |
| 4 | 15.2% | -13.7% |
| 5 | 15.0% | -13.6% |
| 6 | 14.6% | -13.2% |
| 7 | 14.7% | -12.7% |
| 8 | 17.7% | -16.7% |
| 9 | 18.0% | -17.1% |
| 10 | 24.7% | -23.8% |

## Homes that sold before

| Sold before? | Sales | MdAPE | Bias |
|---|---|---|---|
| No | 70,682 | 16.8% | -13.4% |
| Yes | 41,332 | 14.9% | -11.7% |
