# Internship project report

## Touchline — historical Premier League valuation workbench

### Abstract

A crowd-sourced player valuation is a useful supervised regression target for examining variation in a historical market snapshot. This project estimates July 2017 Premier League values using fantasy-game data, historical performance, Wikipedia attention, and player context. It compares eight regression families with a median baseline, implements genetic feature weighting for nearest neighbors, and serves the winner through a typed REST API. The browser workbench supports editable player scenarios, calibrated uncertainty, reference-based explanations, and historical comparisons.

### Dataset and exploratory analysis

The supplied CSV contains 461 players across 20 clubs. Player names are unique. A single missing region value occurs in a field excluded from modeling. The pipeline parses FPL ownership percentages, maps positions into four groups, and combines the signing flags into one category. It uses eight features. Name, individual club identity, nationality, and redundant codes do not enter the estimator.

Seaborn plots use the 276 development profiles. The median value is €7.50m and the mean is €12.14m. The histogram has a right tail, with sample skewness of 1.99. Spearman correlations with market value are 0.79 for FPL price, 0.77 for Wikipedia views, and 0.62 for prior-season FPL points. The Big Six median is €22m versus €5m for other clubs. This is a historical association that may reflect squad composition, visibility, and recruitment differences. The boxplot also shows distinct group distributions, with development medians of €10m for forwards and €4m for goalkeepers. Source summaries are in `artifacts/eda.json`.

### Experiment design

The seeded random split assigns 276 records to model development, 92 to interval calibration, and 93 to final test. Five shuffled development folds, shared by every candidate, determine model and hyperparameter selection through MAE in the original target units. Transformers are fit inside each fold. Numeric features use standardization, with log1p applied to ownership and Wikipedia views first. Categories are one-hot encoded. The pipeline clips model outputs at zero consistently during tuning, evaluation, and inference. MAE is the primary measure because it is interpretable in monetary units and less sensitive to a few large errors than RMSE.

| Candidate | Mean CV MAE | Search |
| --- | ---: | --- |
| Support vector regression | €3.71m | RBF C, epsilon, gamma |
| Genetic weighted kNN | €3.87m | Positive feature weights |
| Gradient boosting | €3.97m | Depth, learning rate, trees, leaf size |
| k-nearest neighbors | €4.12m | k and neighbor-vote weighting |
| Random forest | €4.14m | Depth, leaf size, feature subsampling |
| Ridge | €4.30m | L2 penalty |
| Lasso | €4.32m | L1 penalty |
| Linear regression | €4.45m | Ordinary least squares |
| Decision tree | €4.62m | Depth and leaf size |
| Median baseline | €9.03m | Training target median |

The chosen RBF SVR uses C=100, epsilon=1, and gamma=0.025. Its development CV fold standard deviation is €0.60m. CV values are selection scores and can be optimistic after searching multiple configurations. Holdout metrics come from the fitted winner on the separate test split.

### Genetic algorithm

A chromosome stores one positive weight for each of the eight feature groups. Normalize its mean to one so distance scale stays identifiable. The squared distance sums weighted squared differences for the standardized numeric features plus weighted category mismatches. An entire one-hot group contributes one mismatch, regardless of category count. Ordinary kNN tunes k and uniform or inverse-distance voting first. The genetic search then keeps k=11 and inverse-distance voting. Fitness is mean MAE over the same development folds. Fitted fold preprocessors and distance components are cached.

The implementation starts with an all-ones chromosome and 27 random chromosomes. Each generation retains two elites, uses size-three tournaments to select parents, applies uniform crossover, and randomly mutates genes with multiplicative log-normal noise. Five random immigrants enter each generation to maintain diversity. The search records the best and median MAE, plus mean per-gene standard deviation in log-weight space. The best CV MAE improves from €4.12m to €3.87m after 25 generations. On test, ordinary kNN reaches €3.13m MAE and genetic kNN reaches €3.01m. These are single-split estimates. Genetic weights drive comparable-player search in the app.

### Holdout performance and uncertainty

The CV-selected SVR reaches €2.46m MAE, €3.59m RMSE, and 0.878 R². Its MAE is 61.5% lower than the training-median predictor’s €6.38m. For split conformal calibration, compute absolute residuals on the 92 calibration profiles, then take order statistic ceil((92 + 1) × 0.90) = 84. Use the resulting €7.87m radius around the clipped estimate and truncate the lower endpoint at zero. The interval covers 87 of 93 held-out archive values (93.5% observed) with mean width €13.27m. The 90% marginal coverage target relies on exchangeability and does not establish coverage for each individual, position, or hypothetical scenario. The goalkeeper slice is particularly small at seven test profiles.

### Delivery architecture

```mermaid
flowchart LR
  CSV["2017 snapshot"] --> Train["Offline training"]
  Train --> Bundle["Model bundle"]
  CSV --> API["FastAPI service"]
  Bundle --> API
  API <--> Web["Browser workbench"]
```

The FastAPI app validates data on startup and checks that the model and source CSV correspond. The inference endpoint scores all 256 subsets of the eight features against a fixed training reference and computes the exact Shapley contributions for that reference game. The resulting baseline and contributions sum to the displayed estimate before rounding. The approach measures model behavior under input substitution and may combine feature values that rarely occur together. Historical peers come from the training partition and match the requested position group. The app shows estimates and archive values separately, warns when individual numeric inputs fall outside the training range, and stores the shortlist locally in the browser.

### Evaluation limits and future study

The source is one season snapshot and the target is a crowd-sourced valuation. FPL price and selection are contemporaneous proxies and may share information with the market estimate. Low random-split error cannot establish future-season accuracy. Club-tier and popularity features may encode visibility biases. A future benchmark can use multiple timestamped seasons, earlier features only, a chronological holdout, and a sensitivity comparison with and without club tier and FPL price. Changes to the deployment dataset require retraining, recalibration and reevaluation.

### Deliverables

The archive includes the dataset, Python training and inference code, web dashboard, trained artifact, experiment outputs, tests, and deployment files. The README contains commands for running, reproducing and deploying the project.
