# Co-ops: 1-year model

Estimates the sale price of a co-op in New York City. Trained on sales from 2003 to 2024, tested on every co-op sale from January 2025 to October 2026.

See `../README.md` for how the model works, the data it uses and how to rebuild it.

MdAPE is the median absolute percentage error: half of the estimates are closer to the real price than this. Bias is the typical direction of the error (negative means the model values homes too low).

## Accuracy

| Sales tested | MdAPE | Within 10% of the price | Within 20% | Bias |
|---|---|---|---|---|
| 23,233 | 11.24% | 45.8% | 72.6% | +0.5% |

## By year of sale

| Year | Sales | MdAPE | Within 10% | Within 20% | Bias |
|---|---|---|---|---|---|
| 2025 | 12,656 | 10.78% | 47.1% | 74.1% | +0.3% |
| 2026 | 10,577 | 11.80% | 44.1% | 70.8% | +0.7% |

## By borough

| Borough | Sales | MdAPE | Bias |
|---|---|---|---|
| Manhattan | 11,640 | 12.4% | +0.9% |
| Bronx | 1,393 | 10.3% | -1.3% |
| Brooklyn | 3,583 | 10.4% | +1.0% |
| Queens | 6,466 | 10.0% | 0.0% |
| Staten Island | 151 | 12.0% | +3.2% |

## By price

Sales split into ten equal groups by price, from the cheapest tenth (1) to the most expensive (10).

| Price group | MdAPE | Bias |
|---|---|---|
| 1 | 14.0% | +11.6% |
| 2 | 9.6% | +4.7% |
| 3 | 9.0% | +2.0% |
| 4 | 9.7% | +0.7% |
| 5 | 11.1% | +2.0% |
| 6 | 10.3% | +1.3% |
| 7 | 9.8% | -0.1% |
| 8 | 11.3% | -1.4% |
| 9 | 11.8% | -6.0% |
| 10 | 19.0% | -15.6% |

## Homes that sold before

| Sold before? | Sales | MdAPE | Bias |
|---|---|---|---|
| No | 10,189 | 13.8% | +0.9% |
| Yes | 13,044 | 9.7% | +0.3% |
