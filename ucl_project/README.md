# UCL 2025/26 — Monte Carlo Winner Prediction
## Data Analysis Portfolio Project

---

## Project Overview

End-to-end sports analytics project predicting the UEFA Champions League
2025/26 winner using Monte Carlo simulation. The project demonstrates a
full data pipeline: SQL database design → Python simulation engine →
statistical analysis → publication-quality charts → Tableau-ready exports.

---

## Tech Stack

| Layer            | Tool                      | Purpose                              |
|------------------|---------------------------|--------------------------------------|
| Database         | SQLite + SQLAlchemy       | Schema design, data storage, queries |
| Query Language   | SQL (window functions)    | Analytical queries, aggregations     |
| Simulation       | Python + NumPy            | Vectorised Monte Carlo engine        |
| Analysis         | pandas, scipy.stats       | Statistical summary, CI, regression  |
| Visualisation    | matplotlib, seaborn       | Publication-quality charts           |
| BI Export        | CSV (Tableau-ready)       | Dashboard-ready data exports         |

---

## Project Structure

```
ucl_project/
├── sql/
│   ├── 01_schema.sql          # DB schema + seed data
│   └── 02_analysis_queries.sql # 5 analytical SQL queries
├── python/
│   └── simulate.py            # Full simulation pipeline
├── data/
│   └── ucl.db                 # SQLite database
├── charts/
│   ├── 01_win_probabilities.png
│   ├── 02_convergence.png
│   ├── 03_finals_pairings.png
│   ├── 04_strength_vs_sim.png
│   └── 05_winner_distribution.png
└── output/
    ├── tableau_win_probabilities.csv
    ├── tableau_convergence.csv
    ├── tableau_finals_pairings.csv
    ├── tableau_run_metadata.csv
    ├── sql_win_summary.csv
    └── sql_finals_pairings.csv
```

---

## Methodology

### Data Inputs
- Semi-final 1st leg results (scraped/recorded from live UCL data, May 2026)
- 2nd leg win probabilities from composite bookmaker odds
- UCL strength ratings derived from xG, goals, and quality of opponents

### Simulation (Monte Carlo)
Each of N=100,000 simulations independently:
1. Draws 2nd-leg goal totals from a Poisson(λ=1.3) distribution
2. Adds to 1st-leg aggregate to determine qualifier
3. Resolves draws via random extra-time (52% home advantage)
4. Simulates the final via relative strength ratings

### Statistical Analysis
- 95% confidence intervals via `scipy.stats.binom.interval`
- Pearson correlation: strength rating vs simulated win probability
- Convergence analysis: win probability vs N (Law of Large Numbers)

---

## Key Results (N = 100,000)

| Team                | Win %   | 95% CI              |
|---------------------|---------|---------------------|
| Paris Saint-Germain | 39.68%  | [39.38%, 39.98%]    |
| Arsenal FC          | 23.67%  | [23.41%, 23.93%]    |
| Atletico Madrid     | 22.27%  | [22.01%, 22.53%]    |
| Bayern Munich       | 14.38%  | [14.16%, 14.60%]    |

PSG's 5–4 aggregate advantage gives them a significant edge even though
Bayern are home favourites in the 2nd leg.

### Most Likely Final
Arsenal vs PSG (37.0%) and Atletico vs PSG (36.0%) are near equally likely —
PSG appear in ~73% of all simulated finals.

---

## Tableau Dashboard Guide

Import these CSVs into Tableau to build the dashboard:
- `tableau_win_probabilities.csv` → Bar chart + KPI tiles
- `tableau_convergence.csv`       → Line chart (dual-axis with N)
- `tableau_finals_pairings.csv`   → Heat map or treemap
- `tableau_run_metadata.csv`      → Dashboard parameter card

---

## Limitations & Future Work

- **Goal model**: Poisson(1.3) is a rough approximation. Fitting λ per team
  from their UCL campaign xG would improve accuracy.
- **Odds margin**: Bookmaker probabilities include a vig (~5%). A
  Shin-adjusted probability would be more precise.
- **Static ratings**: Injuries and suspensions aren't modelled.
- **Future**: Implement a full Bayesian update model, re-running after
  each major event (red card, early goal) to produce live in-play odds.

---

*Data source: Live UCL results & bookmaker odds, May 2026*
*Model: Monte Carlo v1.0 | Author: Portfolio Project*
