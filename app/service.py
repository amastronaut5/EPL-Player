"""Read-only model inference, reference attributions and historical peers."""
import hashlib
from math import comb
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from app.schemas import Estimate, EstimateRequest
from ml.features import FEATURES, LABELS, ROOT, load_data, predict_nonnegative

FEATURE_COUNT = len(FEATURES)
MASKS = (np.arange(2 ** FEATURE_COUNT)[:, None] & (1 << np.arange(FEATURE_COUNT))) > 0
SHAPLEY_TERMS = []
for i in range(FEATURE_COUNT):
    excluded = np.flatnonzero(~MASKS[:, i])
    size = MASKS[excluded].sum(axis=1)
    coefficients = [1 / (FEATURE_COUNT * comb(FEATURE_COUNT - 1, int(k))) for k in size]
    SHAPLEY_TERMS.append((excluded, excluded | (1 << i), np.asarray(coefficients)))

PLAYER_FIELDS = ["id", "name", "club", "position", "role", "age", "market_value"]


class ValuationService:
    def __init__(self, data_path: Path = ROOT / "data/epldata.csv",
                 artifact_path: Path = ROOT / "artifacts/model.joblib"):
        # Load the bundled, trusted artifact only.
        bundle = joblib.load(artifact_path)
        self.estimator = bundle["estimator"]
        self.peer_model = bundle["peer_model"]
        self.reference = bundle["reference"]
        self.report = bundle["report"]
        if hashlib.sha256(data_path.read_bytes()).hexdigest() != self.report["dataset_sha256"]:
            raise ValueError("Model and CSV differ. Run python -m ml.train to rebuild the bundle.")
        data = load_data(data_path)
        self.players = data.set_index("id", drop=False)
        self.peer_rows = self.players.loc[bundle["peer_ids"]]
        self.roster = data[PLAYER_FIELDS].sort_values("name", key=lambda values: values.str.casefold())

    def get_player(self, player_id):
        row = self.players.loc[player_id]
        return row[PLAYER_FIELDS].to_dict() | {"profile": row[FEATURES].to_dict()}

    def estimate(self, request: EstimateRequest) -> Estimate:
        profile = request.model_dump(exclude={"player_id"})
        scenario = pd.DataFrame([
            {feature: profile[feature] if include else self.reference[feature]
             for feature, include in zip(FEATURES, mask)}
            for mask in MASKS
        ], columns=FEATURES)
        predictions = predict_nonnegative(self.estimator, scenario)
        value = float(predictions[-1])
        contributions = [
            {"feature": feature, "label": LABELS[feature],
             "amount": float(coefficients @ (predictions[included] - predictions[excluded]))}
            for feature, (excluded, included, coefficients) in zip(FEATURES, SHAPLEY_TERMS)
        ]
        contributions.sort(key=lambda feature: -abs(feature["amount"]))
        distance = self.peer_model.distances(scenario.iloc[[-1]])[0]
        ordered = self.peer_rows.iloc[np.argsort(distance, kind="stable")]
        peers = ordered[(ordered["role"] == request.role) & (ordered["id"] != request.player_id)]
        radius = self.report["test"]["radius"]
        return Estimate(
            estimate=value, lower=max(0, value - radius), upper=value + radius,
            baseline=float(predictions[0]), target_coverage=self.report["test"]["target_coverage"],
            model=self.report["champion"], version=self.report["version"],
            contributions=contributions,
            peers=peers[["id", "name", "club", "position", "role", "market_value"]].head(4).to_dict("records"),
            outside_training_range=[
                LABELS[key] for key, (low, high) in self.report["training_ranges"].items()
                if not low <= profile[key] <= high
            ],
        )
