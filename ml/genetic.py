"""Grouped distance for kNN and genetic search with random immigrants."""
import numpy as np
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.metrics import pairwise_distances
from sklearn.utils.validation import check_is_fitted

from ml.features import CATEGORIES, FEATURES, preprocessor

# The first five transformed columns are scaled numeric values. A one-hot
# mismatch counts as one unit across an entire categorical block.
GROUPS = [(0, 1), (3, 4), (1, 2), (4, 5), (2, 3)]
offset = len(GROUPS)
for category in CATEGORIES:
    GROUPS.append((offset, offset + len(category)))
    offset += len(category)


def squared_groups(query, reference):
    return np.stack([
        pairwise_distances(query[:, start:end], reference[:, start:end],
                           metric="sqeuclidean") / (2 if end - start > 1 else 1)
        for start, end in GROUPS
    ], axis=-1)


def neighbors(distances, k):
    return np.argsort(distances, axis=1, kind="stable")[:, :k]


def average_neighbors(distances, target, k, weighting):
    closest = neighbors(distances, k)
    values = target[closest]
    if weighting == "uniform":
        return values.mean(axis=1)
    distance = np.sqrt(np.take_along_axis(distances, closest, axis=1))
    zeros = distance < 1e-12
    weights = 1 / np.maximum(distance, 1e-12)
    weights[zeros.any(axis=1)] = zeros[zeros.any(axis=1)]
    return (weights * values).sum(axis=1) / weights.sum(axis=1)


class GroupedKNN(RegressorMixin, BaseEstimator):
    def __init__(self, k=7, weighting="uniform", weights=None):
        self.k = k
        self.weighting = weighting
        self.weights = weights

    def fit(self, X, y):
        if not 1 <= self.k <= len(X):
            raise ValueError("k must be between 1 and the size of the training set.")
        self.preprocessor_ = preprocessor()
        self.reference_ = self.preprocessor_.fit_transform(X)
        self.target_ = np.asarray(y)
        self.weights_ = np.ones(len(FEATURES)) if self.weights is None else np.asarray(self.weights)
        return self

    def distances(self, X):
        check_is_fitted(self, "reference_")
        query = self.preprocessor_.transform(X)
        return squared_groups(query, self.reference_) @ self.weights_

    def predict(self, X):
        return average_neighbors(self.distances(X), self.target_, self.k, self.weighting)


def search_weights(X, y, folds, k, weighting, seed, size=28, generations=25):
    """Minimize mean fold MAE. Fitted transformers stay within each training fold."""
    rng = np.random.default_rng(seed)
    cache = []
    for train, valid in folds:
        prep = preprocessor()
        reference = prep.fit_transform(X.iloc[train])
        query = prep.transform(X.iloc[valid])
        cache.append((squared_groups(query, reference), y[train], y[valid]))

    def fitness(weights):
        return np.mean([
            np.abs(average_neighbors(distances @ weights, target, k, weighting) - actual).mean()
            for distances, target, actual in cache
        ])

    def normalize(weights):
        return weights / weights.mean()

    def immigrant():
        return normalize(np.exp(rng.uniform(-2.5, 2.5, len(FEATURES))))

    population = np.asarray([np.ones(len(FEATURES)), *[immigrant() for _ in range(size - 1)]])
    trace = []
    for generation in range(generations + 1):
        scores = np.asarray([fitness(weights) for weights in population])
        ranked = np.argsort(scores)
        trace.append({
            "generation": generation, "best_mae": float(scores[ranked[0]]),
            "median_mae": float(np.median(scores)),
            "diversity": float(np.std(np.log(population), axis=0).mean()),
        })
        if generation == generations:
            return population[ranked[0]].tolist(), trace
        elite_count = 2
        immigrant_count = max(1, size // 5)
        next_population = list(population[ranked[:elite_count]])
        for _ in range(size - elite_count - immigrant_count):
            contenders = rng.integers(size, size=(2, 3))
            parents = population[contenders[np.arange(2), scores[contenders].argmin(axis=1)]]
            child = np.where(rng.random(len(FEATURES)) < 0.5, parents[0], parents[1])
            mutation = rng.random(len(FEATURES)) < 0.30
            child *= np.exp(mutation * rng.normal(0, 0.55, len(FEATURES)))
            next_population.append(normalize(np.clip(child, 0.015, 12)))
        next_population.extend(immigrant() for _ in range(immigrant_count))
        population = np.asarray(next_population)
