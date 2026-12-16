# Co-ops: 5-year forecast model

Estimates the sale price of a co-op in New York City. Trained on sales from 2003 to 2020, tested on every co-op sale from January 2021 to October 2026, with every input frozen at December 2020.

See `../README.md` for how the model works, the data it uses and how to rebuild it.

MdAPE is the median absolute percentage error: half of the estimates are closer to the real price than this. Bias is the typical direction of the error (negative means the model values homes too low).

## Accuracy

| Sales tested | MdAPE | Within 10% of the price | Within 20% | Bias |
|---|---|---|---|---|
| 79,981 | 11.83% | 43.6% | 71.8% | -3.7% |

## By year of sale

| Year | Sales | MdAPE | Within 10% | Within 20% | Bias |
|---|---|---|---|---|---|
| 2021 | 16,662 | 10.15% | 49.4% | 76.7% | -1.5% |
| 2022 | 15,797 | 11.23% | 45.7% | 74.4% | -4.6% |
| 2023 | 12,186 | 11.91% | 43.5% | 71.5% | -2.3% |
| 2024 | 12,103 | 12.03% | 42.7% | 71.2% | -3.0% |
| 2025 | 12,656 | 12.98% | 40.0% | 68.6% | -5.2% |
| 2026 | 10,577 | 14.25% | 36.7% | 65.5% | -7.0% |

## By borough

| Borough | Sales | MdAPE | Bias |
|---|---|---|---|
| Manhattan | 38,865 | 12.6% | -3.4% |
| Bronx | 4,910 | 11.9% | -4.0% |
| Brooklyn | 12,958 | 11.9% | -6.0% |
| Queens | 22,688 | 10.5% | -2.9% |
| Staten Island | 560 | 15.3% | -7.7% |

## By price

Sales split into ten equal groups by price, from the cheapest tenth (1) to the most expensive (10).

| Price group | MdAPE | Bias |
|---|---|---|
| 1 | 12.8% | +7.3% |
| 2 | 10.0% | +0.5% |
| 3 | 9.3% | -1.2% |
| 4 | 10.9% | -3.3% |
| 5 | 10.7% | -1.2% |
| 6 | 10.4% | -2.8% |
| 7 | 10.1% | -4.5% |
| 8 | 12.2% | -6.7% |
| 9 | 14.7% | -10.7% |
| 10 | 21.1% | -19.0% |

## Homes that sold before

| Sold before? | Sales | MdAPE | Bias |
|---|---|---|---|
| No | 37,685 | 14.0% | -2.7% |
| Yes | 42,296 | 10.4% | -4.3% |
