"""Shared paths and constants. Every path is derived from the repo root (no hard-coding)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
LIVE_DIR = RAW_DIR / "live"
PROCESSED_DIR = ROOT / "data" / "processed"
DB_PATH = ROOT / "data" / "db" / "bluestock_mf.db"
SQL_DIR = ROOT / "sql"
REPORTS_DIR = ROOT / "reports"
FIG_DIR = REPORTS_DIR / "figures"

RAW_FILES = {
    "fund_master": "01_fund_master.csv",
    "nav_history": "02_nav_history.csv",
    "aum": "03_aum_by_fund_house.csv",
    "sip": "04_monthly_sip_inflows.csv",
    "category_inflows": "05_category_inflows.csv",
    "folios": "06_industry_folio_count.csv",
    "performance": "07_scheme_performance.csv",
    "transactions": "08_investor_transactions.csv",
    "holdings": "09_portfolio_holdings.csv",
    "benchmarks": "10_benchmark_indices.csv",
}

TRADING_DAYS = 252          # annualisation factor required by the brief
RISK_FREE_RATE = 0.065      # RBI repo rate proxy given in the brief
RANDOM_SEED = 42

# Schemes the brief asks for: code -> name the brief gives it
LIVE_SCHEMES = {
    125497: "HDFC Top 100",
    119551: "SBI Bluechip",
    120503: "ICICI Bluechip",
    118632: "Nippon Large Cap",
    119092: "Axis Bluechip",
    120841: "Kotak Bluechip",
}
# mfapi.in shows that five of those codes belong to other schemes. These are the codes of the
# intended funds (Direct, Growth) under their current names. Nippon's code is already right.
CORRECTED_SCHEMES = {
    119018: "HDFC Large Cap",       # formerly HDFC Top 100
    119598: "SBI Large Cap",        # formerly SBI Bluechip
    120586: "ICICI Large Cap",      # formerly ICICI Bluechip
    120465: "Axis Large Cap",       # formerly Axis Bluechip
    120152: "Kotak Large Cap",      # formerly Kotak Bluechip
}

for _d in (PROCESSED_DIR, DB_PATH.parent, FIG_DIR):
    _d.mkdir(parents=True, exist_ok=True)
