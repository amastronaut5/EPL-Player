# Touchline — Premier League Player Valuation

Touchline is a full-stack scouting workbench built on a July 2017 Premier League snapshot. Load a player, edit the inputs to test a scenario, and see a fitted estimate, a calibrated prediction interval, feature contributions, and similar historical profiles. The player database supports search, role filters, and a browser-local shortlist for side-by-side comparison. Model Lab exposes the experiment behind the API.

**Stack** · Python 3.12, FastAPI, scikit-learn, pandas, Seaborn, vanilla JavaScript, Docker, Playwright, GitHub Actions.

![Touchline valuation desk with Harry Kane’s historical profile and feature contributions](docs/valuation-desk.png)

## Run locally

Extract the archive and open a terminal in the `touchline` folder. Install Python 3.12 first. The trained artifact and the CSV are included. The app needs no API keys, Node installation, or database.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**macOS or Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [the dashboard](http://127.0.0.1:8000) and [Swagger UI](http://127.0.0.1:8000/docs).

## Try the demo

1. Open the valuation desk. Harry Kane’s 2017 profile loads automatically. Compare the archive value in the profile card with the model output.
2. Change FPL points or Wikipedia views and run a valuation. Inspect the interval, feature contributions, and same-position peers. Use **Reset profile** to restore the archive inputs.
3. In **Player database**, shortlist Harry Kane and Alexis Sanchez. Open **Compare** and examine the estimates and archive values side by side.
4. Open **Model lab** to see the CV leaderboard, holdout chart, position slices, Seaborn figures, and genetic search trace.

## Results from the bundled model

| Measurement | Result |
| --- | ---: |
| Total profiles / clubs | 461 / 20 |
| Development / calibration / test | 276 / 92 / 93 |
| Selected model | RBF support vector regression |
| Selected model, five-fold CV MAE | €3.71m |
| Selected model, held-out MAE | €2.46m |
| Held-out RMSE / R² | €3.59m / 0.878 |
| Median baseline, held-out MAE | €6.38m |
| Held-out coverage at 90% target | 87/93 (93.5%) |
| Ordinary kNN → genetic kNN, held-out MAE | €3.13m → €3.01m |

Values are historical Transfermarkt estimates from 20 July 2017, displayed in millions of euros. FPL price and ownership are historical fantasy-game inputs. The regressors estimate contemporaneous archive values from one snapshot. The results support comparisons within this dataset. Current transfer fees, future-season predictions, and other leagues fall outside the evaluated scope.

See the [project report](docs/PROJECT_REPORT.md), [model card](docs/MODEL_CARD.md), [résumé and demo notes](docs/RESUME_AND_DEMO.md), and [machine-readable evaluation](artifacts/evaluation.json).

## Reproduce the experiment

Use your virtual environment’s Python for the commands below.

```bash
python -m pip install -r requirements-dev.txt
python -m ml.eda
python -m ml.train
python -m unittest discover -s tests -v
```

Training exports the fitted model bundle and evaluation report into `artifacts/`. It performs every model search offline. Requests use the bundled model already loaded into memory. Restart the app after retraining. The training command also accepts `--data` and `--out` for isolated experiments. Use the bundled artifact or regenerate it locally because Joblib should only load trusted files.

For browser checks:

```bash
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python tests/browser_smoke.py
```

The browser smoke test starts its own local server and checks scenarios, reset, search, shortlist persistence, the model lab chart, and mobile layout. On Linux, add Playwright’s `--with-deps` flag if system libraries are missing.

## REST API

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/healthz` | Model readiness and version |
| GET | `/api/v1/model` | Evaluation report, metrics, weights, and split sizes |
| GET | `/api/v1/players?q=kane&limit=12` | Search with optional role filter and offset |
| GET | `/api/v1/players/1` | Archive record and serving features |
| POST | `/api/v1/estimate` | Prediction, interval, reference contributions, and peers |
| GET | `/docs` | Interactive OpenAPI reference |

Example body for `POST /api/v1/estimate`:

```json
{
  "age": 26,
  "page_views": 460,
  "fpl_value": 5.5,
  "fpl_sel": 1.0,
  "fpl_points": 51,
  "role": "Midfielder",
  "club_tier": "Other club",
  "arrival": "Existing squad"
}
```

An optional `player_id` excludes that archive player from the peer list. All inputs are validated by Pydantic. FPL ownership is a percentage on a 0–100 scale. Estimate, bounds, and contributions use the target’s €m scale.

## Deploy when ready

Push the extracted `touchline` folder contents to a Git repository, with `Dockerfile` and `render.yaml` at the repository root. Commit `artifacts/model.joblib` and `data/epldata.csv` with the code.

**Docker**

```bash
docker build -t touchline .
docker run --rm -p 8000:8000 touchline
```

**Render**

1. Create a Blueprint and connect the repository. Render reads `render.yaml`.
2. Review the service name and plan before creating it. The service runs the Docker image, binds to Render’s `PORT`, and exposes `/healthz` as its readiness check.
3. Once the service is ready, visit its public URL, run a valuation, and open `/docs`. Use that URL in the résumé only after verifying the deployment.

You can also create a Render Web Service with Docker selected and set the health check path to `/healthz`. See the [Render Blueprint reference](https://render.com/docs/blueprint-spec) and [health check documentation](https://render.com/docs/health-checks).

## Project structure

| Path | Responsibility |
| --- | --- |
| `app/` | HTTP routes, request/response contracts, model inference, peers and explanations |
| `ml/` | Feature preparation, Seaborn EDA, model selection, calibration and genetic kNN |
| `static/` | Responsive dashboard, browser-side shortlist, evaluation visualizations |
| `artifacts/` | Trusted model bundle, evaluation metrics, EDA summary |
| `data/` | Original CSV and data provenance |
| `tests/` | Regression, API and browser smoke tests |
| `.github/workflows/ci.yml` | Automated API, browser and Docker health checks |

The dashboard and API share an origin. The shortlist lives in browser storage. Deployment uses one stateless service.

## Data and reading

- [English Premier League Players Dataset, 2017/18](https://www.kaggle.com/datasets/mauryashubham/english-premier-league-players-dataset), Shubham Maurya. See [dataset provenance](data/README.md).
- [A Gentle Introduction to Conformal Prediction](https://arxiv.org/abs/2107.07511), Angelopoulos and Bates.
