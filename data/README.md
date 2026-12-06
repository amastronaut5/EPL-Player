# Dataset provenance

The project uses the supplied `epldata.csv` with 461 archive player records, corresponding to Shubham Maurya’s [English Premier League Players Dataset, 2017/18](https://www.kaggle.com/datasets/mauryashubham/english-premier-league-players-dataset). The supplied CSV matches the published Kaggle CSV in all 461 parsed rows and 17 columns. [Kaggle’s dataset metadata](https://www.kaggle.com/api/v1/datasets/view/mauryashubham/english-premier-league-players-dataset) lists CC0: Public Domain. The dataset combines historical Transfermarkt valuations, Fantasy Premier League attributes, and Wikipedia page-view counts. The archive snapshot date is 20 July 2017. The views field averages daily traffic from September 2016 to May 2017 as described in the project brief.

| Field | Treatment |
| --- | --- |
| `market_value` | Regression target, displayed in €m |
| `age` | Numeric input |
| `page_views` | Daily Wikipedia views, log1p then standard scaling |
| `fpl_value` | Historical fantasy-game price, standardized for training |
| `fpl_sel` | Percentage string parsed on a 0–100 scale, log1p then standard scaling |
| `fpl_points` | Previous season’s fantasy points, standardized for training |
| `position_cat` | Four descriptive position groups, one-hot encoded |
| `big_club` | Club-tier category, one-hot encoded |
| `new_foreign`, `new_signing` | One signing-status category, one-hot encoded |
| `name`, `club`, `position` | Archive display and search |
| `age_cat`, `club_id` | Omitted from the features |
| `region`, `nationality` | Omitted from the features. One source region value is missing. |

The project preserves the dataset’s broad position categories. An attacking midfielder may appear in the Forward group, while the detailed position remains AM.

The generated project ID is the CSV’s one-based row number, stable for this specific snapshot. The model bundle records the SHA-256 of its exact source bytes.
