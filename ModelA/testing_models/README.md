# Testing models

The experiments that led to the final models in `../best_models/`, in roughly the order they were run. Each folder has its scripts and a README with the results and what was decided.

| Folder | What it tested | Result |
|---|---|---|
| `baseline/` | Simple models: a linear (hedonic ridge) model, and LightGBM with one dataset added at a time | 17.9% for the simple models, 12.7% with all the data of the time |
| `old_final/` | The first final model, and what the city's assessment rolls added | 11.1% on 2025-26, down from 12.1% before the rolls |
| `unit_features/` | Floor and apartment line read from the apartment number | Co-ops from 14.16% to 11.19%, condos from 9.02% to 8.60% |
| `model_blend/` | LightGBM, CatBoost and XGBoost, alone and averaged | The equal average of all three was best for every type |
| `bias_correction/` | Correcting for the models valuing homes too low while prices rise | A 3-year correction for houses, half of last year's for condos, none for co-ops |
| `cleaning/` | Dropping estate sales and steep price drops from house training | About 0.2 points better even after the bias correction |

Scores are the median absolute percentage error (MdAPE): half of the estimates are closer to the real sale price than this. Unless a README says otherwise, they come from training on sales up to 2023 and testing on 2024.

All the scripts use the shared code in `../best_models/code/`. To run them, set up the data and libraries as described in `../best_models/README.md` (steps 1 to 3). Their output goes into each folder and is not tracked by git.
