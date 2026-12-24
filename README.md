# Bluestock Mutual Fund Analytics Platform

**Tejaswini Jaiswal**, Data Analyst Intern, Bluestock Fintech

Capstone project for the Bluestock Fintech data analyst internship. It takes 10 mutual fund datasets through an ETL pipeline into SQLite, computes return and risk metrics for 40 schemes, and presents them in a four-page dashboard.

[Final report](reports/Final_Report.pdf) | [Slides](reports/Bluestock_MF_Presentation.pptx) | [Power BI file](dashboard/bluestock_mf_dashboard.pbix) | [Dashboard PDF](dashboard/Dashboard.pdf)

| Industry overview | Fund performance |
|---|---|
| ![Industry overview](dashboard/screenshots/1_industry_overview.png) | ![Fund performance](dashboard/screenshots/2_fund_performance.png) |
| **Investor analytics** | **SIP and market trends** |
| ![Investor analytics](dashboard/screenshots/3_investor_analytics.png) | ![SIP and market trends](dashboard/screenshots/4_sip_market_trends.png) |

## Main results
- AUM at the 10 fund houses doubled, from Rs. 30.2 to Rs. 62.7 lakh crore (March 2022 to December 2025).
- Monthly SIP inflow grew 2.7 times to Rs. 31,002 crore. Yearly growth slowed from 46% to 24%.
- Mirae Asset Large Cap (Regular) leads the fund scorecard with 84.8 out of 100.
- **Data warning:** the supplied NAVs are simulated and unrelated to the market (beta is about 0 for every fund). The methods are valid, but the rankings are not investment advice. Real NAVs of six large cap funds from mfapi.in confirm it: they correlate at 0.95 or more, the supplied ones at about 0. See section 6 of the report.
- **Code warning:** five of the six AMFI codes in the brief belong to other schemes. Corrected codes are in `scripts/config.py`.

## Setup
Needs Python 3.10 or newer.

```
git clone https://github.com/tejaswini-0612/bluestock_mf_capstone.git
cd bluestock_mf_capstone
pip install -r requirements.txt
python run_pipeline.py
```

This builds `data/db/bluestock_mf.db`, every metric CSV and the web dashboard in about ten seconds. The repository already includes the built database, so this step is only needed to refresh it.

## Open the dashboard
- **Web:** open `dashboard/bluestock_mf_dashboard.html` in any browser. It works offline.
- **Power BI:** see [dashboard/README.md](dashboard/README.md).
- **Streamlit:** `streamlit run dashboard/streamlit_app.py`

## Other commands
| Command | What it does |
|---|---|
| `python run_pipeline.py --live` | Also fetches live NAVs from mfapi.in |
| `python run_pipeline.py --notebooks` | Also re-runs the notebooks |
| `python scripts/live_nav_fetch.py --schedule` | Fetches live NAVs every weekday at 8 PM while it is running |
| `python scripts/recommender.py Moderate` | Top 3 funds for a risk appetite |
| `python scripts/weekly_report.py` | Weekly HTML summary (add `--send` to email it) |
| `python api/app.py` | JSON API at http://127.0.0.1:5000 |
| `python reports/build_report.py` | Rebuilds the PDF report |
| `pytest` | Runs the 18 tests |

## Folders
| Folder | Contents |
|---|---|
| `data/raw` | The 10 supplied CSVs, and live NAVs from mfapi.in in `live/` |
| `data/processed` | Clean CSVs, metric outputs and the data quality report |
| `notebooks` | 01 ingestion, 02 cleaning, 03 EDA, 04 performance, 05 advanced analytics |
| `scripts` | Pipeline, metrics, live fetch, recommender |
| `sql` | Schema, 10 queries and their results |
| `dashboard` | Power BI file (`.pbix`) and project, web dashboard, Streamlit app, PDF and screenshots |
| `reports` | Final report, slides and figures |
| `api` | Flask API |
| `tests` | Automated tests |

Column definitions are in [data/data_dictionary.md](data/data_dictionary.md).

*Educational project. Mutual fund investments are subject to market risks.*
