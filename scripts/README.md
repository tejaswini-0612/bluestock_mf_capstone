# Scripts
| Script | Purpose |
|---|---|
| `config.py` | Paths and constants |
| `data_ingestion.py` | Loads the raw CSVs and writes the data quality report |
| `live_nav_fetch.py` | Fetches NAV history from mfapi.in |
| `real_nav_check.py` | Compares real large cap NAVs with the supplied ones |
| `etl_pipeline.py` | Cleans the data and loads SQLite |
| `compute_metrics.py` | CAGR, Sharpe, Sortino, alpha, beta, drawdown and scorecard |
| `advanced_analytics.py` | VaR, cohorts, SIP continuity, HHI, Monte Carlo and Markowitz |
| `recommender.py` | Top 3 funds by risk appetite |
| `run_queries.py` | Runs `sql/queries.sql` and saves the results |
| `weekly_report.py` | Weekly HTML summary, with optional email |
| `plotting.py` | Shared chart style |
