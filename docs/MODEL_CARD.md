# Model card

| Item | Detail |
| --- | --- |
| Model ID | `1.0-6d2f9746` |
| Objective | Estimate archived Premier League player market value as of 20 July 2017 |
| Estimator | RBF SVR with standardized numeric, log-transformed skewed numeric, and one-hot categorical features |
| Selection | Five-fold mean MAE on 276 development profiles |
| Calibration | 90% split conformal interval from 92 separate profiles |
| Evaluation | 93 held-out profiles. MAE €2.46m, RMSE €3.59m, R² 0.878, interval coverage 93.5% |
| Intended use | Educational demos, historical scouting comparisons, model experimentation |
| Scope limits | One league and time point, contemporaneous proxies, crowd-sourced labels, limited test sample |
| Explanations | Exact single-reference Shapley calculation. Reference uses development numeric medians and categorical modes. |
| Comparison search | Same-role rows from development set, ranked by the genetic kNN metric |
| Package versions | See `artifacts/evaluation.json` and `requirements.txt` |

A range warning means at least one numeric input lies outside its observed development range. A profile can still be atypical inside these ranges. Uncertainty bounds are fixed-width before truncation and should be interpreted with the data and calibration assumptions in mind. Since the data represent one historical snapshot, monitors for season-to-season performance would require a newer labeled dataset.
