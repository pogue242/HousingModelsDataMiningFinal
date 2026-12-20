# Houses (1-3 family): 1-year model

Estimates the sale price of a house in New York City. Trained on sales from 2003 to 2024, tested on every house sale from January 2025 to October 2026.

See `../README.md` for how the model works, the data it uses and how to rebuild it.

MdAPE is the median absolute percentage error: half of the estimates are closer to the real price than this. Bias is the typical direction of the error (negative means the model values homes too low).

## Accuracy

| Sales tested | MdAPE | Within 10% of the price | Within 20% | Bias |
|---|---|---|---|---|
| 31,877 | 9.68% | 51.2% | 76.8% | +0.5% |

## By year of sale

| Year | Sales | MdAPE | Within 10% | Within 20% | Bias |
|---|---|---|---|---|---|
| 2025 | 17,805 | 9.64% | 51.4% | 77.1% | +0.2% |
| 2026 | 14,072 | 9.71% | 51.1% | 76.4% | +0.9% |

## By borough

| Borough | Sales | MdAPE | Bias |
|---|---|---|---|
| Manhattan | 380 | 20.3% | +5.9% |
| Bronx | 3,506 | 11.0% | +1.0% |
| Brooklyn | 9,052 | 11.5% | +1.3% |
| Queens | 12,860 | 9.3% | +0.3% |
| Staten Island | 6,079 | 7.3% | -0.1% |

## By price

Sales split into ten equal groups by price, from the cheapest tenth (1) to the most expensive (10).

| Price group | MdAPE | Bias |
|---|---|---|
| 1 | 34.0% | +34.0% |
| 2 | 8.8% | +5.0% |
| 3 | 7.4% | +1.5% |
| 4 | 7.5% | -0.2% |
| 5 | 7.7% | -0.2% |
| 6 | 8.3% | +1.0% |
| 7 | 8.5% | -3.3% |
| 8 | 9.4% | -4.0% |
| 9 | 10.0% | -4.0% |
| 10 | 14.8% | -8.0% |

## Homes that sold before

| Sold before? | Sales | MdAPE | Bias |
|---|---|---|---|
| No | 17,772 | 10.4% | +0.1% |
| Yes | 14,105 | 8.7% | +0.9% |
