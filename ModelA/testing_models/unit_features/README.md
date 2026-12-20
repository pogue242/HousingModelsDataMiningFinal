# Unit features

The biggest single improvement in the project. Co-op sales have no unit size in any of the datasets, so the models had little to tell one apartment from another in the same building. These tests read extra information out of the apartment number instead. All models are LightGBM, trained on sales from 2003 to 2023 and tested on 2024 sales, averaged over two random seeds. The best sets were also checked on 2023.

## What the features are

The apartment number usually holds the floor and the line. In "12A", 12 is the floor and A is the line, and every A apartment in the building tends to share a layout and size. From that:

- Floor: the floor number, how high it is in the building, penthouse and combined-unit flags.
- Line comps: earlier sale prices of apartments on the same line in the same building, over the last 10 years or all history.
- Line size proxies: the typical bedrooms, bathrooms, size and maintenance listed on Realtor.com for apartments on the same line.
- Unit and building history: earlier sales of the same apartment and of the whole building over all history.

Every one of these only uses sales at least 2 months older than the sale being valued.

## Results

The main score is the median absolute percentage error (MdAPE). Half of the estimates are closer to the real sale price than this, and half are further off. Lower is better.

### Co-ops

| Inputs | Count | MdAPE |
|---|---|---|
| Lean set (before these tests) | 37 | 14.16% |
| + floor | 41 | 13.82% |
| + line size proxies | 39 | 12.90% |
| + line comps (10 years) | 39 | 12.11% |
| + all unit-number features | 47 | 11.58% |
| + line comps over all history | 49 | 11.27% |
| + unit and building history, line maintenance and baths | 55 | 11.19% |

Together these cut the co-op error by about 3 points. The line comps did most of it: earlier sales on the same line stand in for the missing unit size. The gain held on 2023 as well (15.70% to 13.81% for the first round). The last round was small (0.12 points) and passed only because it met a rule set before the run: better by more than 0.1 point on 2024 and better on 2023 too.

### Condos

| Inputs | Count | MdAPE |
|---|---|---|
| Lean set | 40 | 9.02% |
| + floor | 44 | 8.65% |
| + line comps | 42 | 9.02% |
| + line size proxies | 42 | 9.01% |
| + all unit-number features | 50 | 8.60% |
| + the co-op line history features too | 55 | 8.59% |

For condos only the floor helped. Condos already get each unit's size from the assessment rolls, so the line inputs add nothing. The final condo model uses the 50-input set, since the five extra inputs gained only 0.01 points.

## Files

- `coops_unit_number.py`: co-ops, the floor, line comps and line size proxies one group at a time
- `coops_line_history.py`: co-ops, line comps over all history, the floor gap to those comps and comps on the same floor
- `coops_unit_history.py`: co-ops, unit and building history and more line size proxies
- `condos_unit_number.py`: the same features tested on condos
- `lean_features_coops.json`, `lean_features_condos.json`: the starting input sets, after an earlier round that dropped inputs which didn't help

The feature code itself is shared with the final models: `unit_number_features.py`, `condo_unit_features.py` and `coop_unit_features.py` in `../../best_models/code/`.

## Replicating

The scripts use the shared code in `../../best_models/code/`. Set up the data and libraries as described in `../../best_models/README.md` (steps 1 to 3), then run from this folder:

```
python coops_unit_number.py
python coops_line_history.py
python coops_unit_history.py
python condos_unit_number.py
```

Each script writes its results to `output/<script name>/`. They print the best set but no longer change any settings files; the chosen sets are already in `../../best_models/config/`.
