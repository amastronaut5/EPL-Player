# Résumé copy and interview demo

Use the internship heading next to this project only if it was completed as part of that internship. For an independent submission, keep the same bullets under Projects. Add a GitHub link after pushing your repository and a Live Demo link after checking the deployment.

**Touchline | Premier League Player Valuation**  
Python, FastAPI, scikit-learn, JavaScript, Docker

### AI/ML résumé

- Benchmarked 8 regression families on 461 Premier League player profiles using 5-fold CV and separate calibration and test splits. Selected an RBF SVR that achieved €2.46M MAE and 0.878 R² on 93 held-out players.
- Implemented genetic feature weighting with tournament selection and random immigrants, reducing kNN holdout MAE from €3.13M to €3.01M. Added split conformal intervals with 93.5% observed coverage at a 90% target.

### Python full-stack résumé

- Built a FastAPI and JavaScript scouting dashboard with player search, what-if valuations, reference-based model explanations, historical comparisons, and browser-persisted shortlists.
- Packaged versioned model inference with typed REST endpoints, a Docker health check, and GitHub Actions workflows for API tests and Playwright browser checks.

### 90-second demo

1. Show the historical player selector and distinguish the archive valuation from the model output.
2. Change one feature, run the valuation, and explain the interval and attribution bars. Try an age of 49 to demonstrate input-range handling.
3. Shortlist two players, compare them, and reload to demonstrate browser persistence.
4. Open Model Lab. Explain how development CV selected SVR, how calibration produced the interval, and why test coverage is a separate measure.
5. Open Swagger and run the estimate endpoint with a historical player’s profile. Close by explaining the limits of a single contemporaneous snapshot.
