import unittest

import numpy as np

from ml.features import FEATURES, ROOT, load_data
from ml.genetic import GroupedKNN, search_weights
from ml.train import finite_sample_radius, split_data
from sklearn.model_selection import KFold


class TrainingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_data(ROOT / "data/epldata.csv")

    def test_sampling_and_source(self):
        self.assertEqual(len(self.data), 461)
        self.assertTrue(self.data["id"].is_unique)
        self.assertAlmostEqual(self.data.iloc[0]["fpl_sel"], 17.1)
        train, calibration, test = split_data(self.data)
        self.assertEqual([len(train), len(calibration), len(test)], [276, 92, 93])
        self.assertEqual(len(set(train.id) | set(calibration.id) | set(test.id)), len(self.data))
        self.assertFalse(self.data[FEATURES].isna().any().any())

    def test_conformal_uses_finite_sample_rank(self):
        actual = np.arange(1, 11)
        self.assertEqual(finite_sample_radius(actual, np.zeros(10), .8), 9)
        with self.assertRaises(ValueError):
            finite_sample_radius([1], [1], .9)

    def test_weighted_knn_handles_identical_profiles(self):
        profiles = self.data.head(3)[FEATURES]
        model = GroupedKNN(k=3, weighting="distance").fit(profiles, [30, 20, 10])
        np.testing.assert_allclose(model.predict(profiles), [30, 20, 10])

    def test_genetic_search_is_reproducible_and_preserves_elite(self):
        data = self.data.head(50)
        X, y = data[FEATURES], data.market_value.to_numpy()
        folds = list(KFold(3).split(X))
        weights, trace = search_weights(X, y, folds, 3, "uniform", 42, size=10, generations=3)
        again = search_weights(X, y, folds, 3, "uniform", 42, size=10, generations=3)
        self.assertEqual((weights, trace), again)
        self.assertAlmostEqual(np.mean(weights), 1)
        self.assertTrue(all(weight > 0 for weight in weights))
        self.assertTrue(all(item["diversity"] > 0 for item in trace))
        self.assertTrue(all(a["best_mae"] >= b["best_mae"] for a, b in zip(trace, trace[1:])))


if __name__ == "__main__":
    unittest.main()
