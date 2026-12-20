# Model blend

The test that chose the model behind every final model in `../../best_models/`: an equal average of LightGBM, CatBoost and XGBoost for each property type. Each model was trained on sales from 2003 to 2023 and tested on 2024 sales, using that type's final set of inputs.

## Results

The main score is the median absolute percentage error (MdAPE). Half of the estimates are closer to the real sale price than this, and half are further off. Lower is better.

| Model | Houses | Condos | Co-ops |
|---|---|---|---|
| LightGBM | 10.70% | 8.49% | 11.18% |
| CatBoost | 10.90% | 8.67% | 11.30% |
| XGBoost | 11.00% | 8.75% | 11.42% |
| Equal average of the three | 10.58% | 8.21% | 10.99% |
| One CatBoost shared by all types (the old final model's design) | 11.19% | 9.55% | 14.58% |

The equal average was the best for every type, so all the final models use it. The shared CatBoost from `../old_final/` was much worse for co-ops, because it has none of the co-op unit inputs from `../unit_features/`.

The weights of the average were compared on 2024 itself, so the averages are a little optimistic. Later checks on 2023 gave the same answer.

## Other checks in the same run

The run also tried six other LightGBM settings and three training start years. None changed much:

- Most LightGBM settings moved the error by less than 0.2 points, and much smaller or larger trees were worse. The small gains were kept where they appeared: houses use fewer inputs per tree (feature fraction 0.3), and co-ops a slower learning rate with more rounds (0.03 and 2,500). Condos keep the default.
- Training from 2003 was as good as or better than starting in 2010 or 2015 for every type, so the models use the full history.

## Files

- `compare_boosters.py`: trains the three models for one type, scores them and every two- and three-model average, then tries the LightGBM settings and start years

## Replicating

The script uses the shared code and settings in `../../best_models/`. Set up the data and libraries as described in `../../best_models/README.md` (steps 1 to 3), then run from this folder, once per type:

```
python compare_boosters.py sfr
python compare_boosters.py condo
python compare_boosters.py coop
```

Each run writes `output/<type>/` with its results table, an error breakdown of the best single model and the predictions.

The shared CatBoost row comes from the original run. Its model isn't in this repo, so the script no longer includes it.
