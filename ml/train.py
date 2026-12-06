"""Train, select, calibrate and export a reproducible model bundle."""
import argparse
import hashlib
import json
import math
import os
import tempfile
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Lasso, LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GridSearchCV, KFold, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.svm import SVR
from sklearn.tree import DecisionTreeRegressor
from threadpoolctl import threadpool_limits

from ml.features import CATEGORICAL, FEATURES, NUMERIC, ROOT, load_data, predict_nonnegative, preprocessor
from ml.genetic import GroupedKNN, search_weights

SEED = 42
COVERAGE = 0.90


def negative_mae(estimator, X, y):
    return -mean_absolute_error(y, predict_nonnegative(estimator, X))


def candidates():
    return {
        "Median baseline": (DummyRegressor(strategy="median"), {}),
        "Linear regression": (LinearRegression(), {}),
        "Lasso": (Lasso(max_iter=20_000), {"alpha": [0.01, 0.05, .15, .5, 1]}),
        "Ridge": (Ridge(), {"alpha": [.1, 1, 5, 20, 75]}),
        "k-nearest neighbors": (GroupedKNN(), {"k": [3, 5, 7, 11, 15, 21],
                                             "weighting": ["uniform", "distance"]}),
        "Support vector regression": (SVR(), {"C": [5, 15, 40, 100],
                                               "epsilon": [.25, 1], "gamma": ["scale", .025, .1]}),
        "Decision tree": (DecisionTreeRegressor(random_state=SEED), {
            "max_depth": [3, 5, 8, None], "min_samples_leaf": [2, 5, 10, 18]}),
        "Random forest": (RandomForestRegressor(n_estimators=200, random_state=SEED), {
            "max_depth": [5, 10, None], "min_samples_leaf": [1, 3, 6],
            "max_features": [.6, 1.0]}),
        "Gradient boosting": (GradientBoostingRegressor(random_state=SEED, loss="huber"), {
            "max_depth": [1, 2, 3], "learning_rate": [.03, .08],
            "n_estimators": [100, 225], "min_samples_leaf": [4, 12]}),
    }


def metrics(y, predicted):
    return {
        "mae": float(mean_absolute_error(y, predicted)),
        "rmse": float(root_mean_squared_error(y, predicted)),
        "r2": float(r2_score(y, predicted)),
    }


def finite_sample_radius(actual, predicted, coverage=COVERAGE):
    errors = np.sort(np.abs(np.asarray(actual) - predicted))
    index = math.ceil((len(errors) + 1) * coverage)
    if not 1 <= index <= len(errors):
        raise ValueError("Too few calibration samples for the requested coverage.")
    return float(errors[index - 1])


def split_data(data):
    train, remainder = train_test_split(data, test_size=.40, random_state=SEED)
    calibration, test = train_test_split(remainder, test_size=.50, random_state=SEED)
    return train, calibration, test


def train_bundle(data_path, output):
    data = load_data(data_path)
    train, calibration, test = split_data(data)
    X = train[FEATURES]
    y = train["market_value"].to_numpy()
    folds = list(KFold(5, shuffle=True, random_state=SEED).split(X))
    results, models = [], {}
    for name, (estimator, grid) in candidates().items():
        if not isinstance(estimator, GroupedKNN):
            estimator = make_pipeline(preprocessor(), estimator)
            prefix = estimator.steps[-1][0] + "__"
            grid = {prefix + key: choice for key, choice in grid.items()}
        search = GridSearchCV(estimator, grid, cv=folds, scoring=negative_mae, error_score="raise")
        search.fit(X, y)
        models[name] = search.best_estimator_
        results.append({
            "name": name, "cv_mae": float(-search.best_score_),
            "cv_std": float(search.cv_results_["std_test_score"][search.best_index_]),
            "configs": len(search.cv_results_["params"]),
            "params": {key.rsplit("__", 1)[-1]: value for key, value in search.best_params_.items()},
        })
        print(f'{name:29s} CV MAE {results[-1]["cv_mae"]:.3f}', flush=True)

    knn = models["k-nearest neighbors"]
    weights, trace = search_weights(X, y, folds, knn.k, knn.weighting, SEED)
    ga_name = "Genetic weighted kNN"
    models[ga_name] = GroupedKNN(knn.k, knn.weighting, tuple(weights)).fit(X, y)
    results.append({
        "name": ga_name, "cv_mae": trace[-1]["best_mae"], "cv_std": None,
        "configs": len(trace) * 28,
        "params": {"k": knn.k, "weighting": knn.weighting},
    })
    results.sort(key=lambda result: result["cv_mae"])
    champion = results[0]["name"]
    estimator = models[champion]

    radius = finite_sample_radius(
        calibration["market_value"], predict_nonnegative(estimator, calibration[FEATURES]),
    )
    actual = test["market_value"].to_numpy()
    predicted = predict_nonnegative(estimator, test[FEATURES])
    covered = np.abs(actual - predicted) <= radius
    low = np.maximum(0, predicted - radius)
    holdout = metrics(actual, predicted) | {
        "coverage": float(covered.mean()), "covered": int(covered.sum()), "radius": radius,
        "target_coverage": COVERAGE, "mean_interval_width": float((predicted + radius - low).mean()),
    }
    role_metrics = []
    for role in sorted(test["role"].unique()):
        mask = test["role"].eq(role).to_numpy()
        role_metrics.append({
            "role": role, "n": int(mask.sum()), "mae": metrics(actual[mask], predicted[mask])["mae"],
            "coverage": float(covered[mask].mean()),
        })

    reference = {key: float(X[key].median()) for key in NUMERIC}
    reference.update({key: X[key].mode().iloc[0] for key in CATEGORICAL})
    digest = hashlib.sha256(data_path.read_bytes()).hexdigest()
    report = {
        "version": f"1.0-{digest[:8]}", "dataset_sha256": digest, "seed": SEED,
        "champion": champion, "rows": len(data), "clubs": int(data["club"].nunique()),
        "date": "2017-07-20", "split": {"train": len(train), "calibration": len(calibration),
                                      "test": len(test)},
        "folds": len(folds), "scores": results, "test": holdout,
        "test_baseline": metrics(actual, predict_nonnegative(models["Median baseline"], test[FEATURES])),
        "test_knn": metrics(actual, predict_nonnegative(knn, test[FEATURES])),
        "test_ga_knn": metrics(actual, predict_nonnegative(models[ga_name], test[FEATURES])),
        "test_points": [{"actual": float(a), "estimate": float(p)} for a, p in zip(actual, predicted)],
        "by_role": role_metrics, "ga": {"weights": dict(zip(FEATURES, weights)), "trace": trace,
                                        "population": 28, "immigrants": 5, "generations": 25},
        "training_ranges": {key: [float(X[key].min()), float(X[key].max())] for key in NUMERIC},
        "packages": {key: version(key) for key in ["numpy", "scipy", "pandas", "scikit-learn", "joblib"]},
    }

    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        stage = Path(temp)
        joblib.dump({
            "estimator": estimator, "peer_model": models[ga_name],
            "reference": reference, "peer_ids": train["id"].tolist(), "report": report,
        }, stage / "model.joblib", compress=3)
        (stage / "evaluation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        for name in ("model.joblib", "evaluation.json"):
            os.replace(stage / name, output / name)
    print(f"Champion: {champion}. Holdout: {holdout}", flush=True)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data/epldata.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        train_bundle(args.data, args.out)
