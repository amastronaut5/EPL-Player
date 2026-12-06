"""Generate Seaborn exploratory figures from the development split."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from ml.features import ROOT, load_data
from ml.train import split_data


def main():
    data = load_data(ROOT / "data/epldata.csv")
    train, _, _ = split_data(data)
    target = "market_value"
    sns.set_theme(style="whitegrid", palette=["#096749", "#2a9c6f", "#80c3a5", "#37775d"])
    figure, axes = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    sns.histplot(data=train, x=target, bins=24, ax=axes[0, 0], color="#1b8462")
    axes[0, 0].set(title="Right-skewed market values", xlabel="Market value (€m)")
    sns.boxplot(data=train, x="role", y=target, hue="role", legend=False, ax=axes[0, 1])
    axes[0, 1].set(title="Spread by position group", xlabel="", ylabel="Market value (€m)")
    sns.scatterplot(data=train, x="page_views", y=target, hue="club_tier",
                    alpha=.65, s=35, ax=axes[1, 0])
    axes[1, 0].set(xscale="log", title="Wikipedia attention and market value",
                   xlabel="Daily Wikipedia views (log scale)", ylabel="Market value (€m)")
    corr = train[["age", "page_views", "fpl_value", "fpl_sel", "fpl_points", target]].rename(columns={
        "age": "Age", "page_views": "Views", "fpl_value": "FPL price", "fpl_sel": "FPL own.",
        "fpl_points": "FPL pts", target: "Market value",
    }).corr(method="spearman")
    sns.heatmap(corr, cmap="vlag", center=0, vmin=-1, vmax=1, annot=True, fmt=".2f",
                cbar=False, square=True, ax=axes[1, 1])
    axes[1, 1].set(title="Spearman rank correlations")
    figure.suptitle("Premier League snapshot • Development split", fontweight="bold")
    figure.savefig(ROOT / "static/eda.webp", dpi=145)
    plt.close(figure)

    summary = {
        "development_rows": len(train), "median_value": float(train[target].median()),
        "mean_value": float(train[target].mean()), "value_skew": float(train[target].skew()),
        "top_correlations": corr["Market value"].drop("Market value").to_dict(),
        "role_medians": train.groupby("role")[target].median().to_dict(),
        "club_tier_medians": train.groupby("club_tier")[target].median().to_dict(),
        "raw_region_missing": int(data["region"].isna().sum()),
    }
    (ROOT / "artifacts/eda.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
