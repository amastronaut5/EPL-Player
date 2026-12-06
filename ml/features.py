"""Shared model contract for training and inference."""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
NUMERIC = ["age", "page_views", "fpl_value", "fpl_sel", "fpl_points"]
CATEGORICAL = ["role", "club_tier", "arrival"]
FEATURES = NUMERIC + CATEGORICAL
ROLES = {1: "Forward", 2: "Midfielder", 3: "Defender", 4: "Goalkeeper"}
CATEGORIES = [
    list(ROLES.values()),
    ["Other club", "Big Six"],
    ["Existing squad", "Domestic signing", "Foreign signing"],
]
LABELS = dict(zip(FEATURES, [
    "Age", "Wikipedia views", "FPL price", "FPL ownership", "FPL points",
    "Position group", "Club tier", "Signing status",
]))


def load_data(path):
    data = pd.read_csv(path)
    data["club"] = data["club"].str.replace("+", " ", regex=False)
    data["fpl_sel"] = pd.to_numeric(data["fpl_sel"].str.rstrip("%"))
    data["role"] = data["position_cat"].map(ROLES)
    data["club_tier"] = np.where(data["big_club"].eq(1), "Big Six", "Other club")
    data["arrival"] = np.select(
        [data["new_foreign"].eq(1), data["new_signing"].eq(1)],
        ["Foreign signing", "Domestic signing"],
        default="Existing squad",
    )
    required = ["name", "club", "position", "market_value", *FEATURES]
    if data[required].isna().any().any() or data["name"].duplicated().any():
        raise ValueError("Required values must be present and player names must be unique.")
    if not np.isfinite(data[[*NUMERIC, "market_value"]]).all().all():
        raise ValueError("Numeric inputs must be finite.")
    if (data[[*NUMERIC, "market_value"]] < 0).any().any():
        raise ValueError("Numeric inputs must be nonnegative.")
    data.insert(0, "id", np.arange(1, len(data) + 1))
    return data


def preprocessor():
    return ColumnTransformer([
        ("num", StandardScaler(), ["age", "fpl_value", "fpl_points"]),
        ("log", make_pipeline(FunctionTransformer(np.log1p), StandardScaler()),
         ["page_views", "fpl_sel"]),
        ("cat", OneHotEncoder(categories=CATEGORIES, sparse_output=False,
                              handle_unknown="error"), CATEGORICAL),
    ])


def predict_nonnegative(estimator, frame):
    return np.maximum(0, estimator.predict(frame))
