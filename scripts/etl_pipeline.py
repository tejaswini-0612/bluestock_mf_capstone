"""Master ETL: extract the raw CSVs, clean and validate them, load SQLite and CSV backups.

Usage: python scripts/etl_pipeline.py
"""
import logging
import sqlite3
import sys

import pandas as pd
from sqlalchemy import create_engine, event

from config import DB_PATH, PROCESSED_DIR, SQL_DIR
from data_ingestion import load_raw, quality_report

log = logging.getLogger("etl")

TX_TYPES = {"sip": "SIP", "lumpsum": "Lumpsum", "lump sum": "Lumpsum", "redemption": "Redemption", "redeem": "Redemption"}
DATE_FMT = "%Y-%m-%d"


class DataQualityError(ValueError):
    """Raised when cleaned data breaks a rule the analysis depends on."""


# ---------- transform ----------
def tidy(df: pd.DataFrame) -> pd.DataFrame:
    """Trim text and drop exact duplicate rows."""
    df = df.copy()
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].str.strip()
    return df.drop_duplicates().reset_index(drop=True)


def fill_business_days(df: pd.DataFrame, key: str, value: str) -> pd.DataFrame:
    """Validate a daily series, then forward-fill holidays on a Monday-to-Friday calendar.

    Weekends are left out on purpose: filling them would add zero-return days, and
    volatility annualised with sqrt(252) would come out too low.
    """
    df = tidy(df)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df[value] = pd.to_numeric(df[value], errors="coerce")
    df = df.dropna(subset=["date"])
    df.loc[df[value] <= 0, value] = float("nan")
    df = df.drop_duplicates([key, "date"], keep="last")
    calendar = pd.bdate_range(df["date"].min(), df["date"].max(), name="date")
    wide = df.pivot(index="date", columns=key, values=value).reindex(calendar)
    out = wide.ffill().melt(ignore_index=False, value_name=value).reset_index()
    out["is_filled"] = wide.isna().melt()["value"].astype(int)
    out = out.dropna(subset=[value]).sort_values([key, "date"]).reset_index(drop=True)
    out["daily_return_pct"] = (out.groupby(key)[value].pct_change() * 100).round(6)
    return out


def clean_nav(df: pd.DataFrame) -> pd.DataFrame:
    """Clean the NAV history."""
    return fill_business_days(df, "amfi_code", "nav")[["amfi_code", "date", "nav", "daily_return_pct", "is_filled"]]


def clean_benchmarks(df: pd.DataFrame) -> pd.DataFrame:
    """Clean the benchmark indices."""
    return fill_business_days(df, "index_name", "close_value")[["index_name", "date", "close_value", "daily_return_pct"]]


def clean_transactions(df: pd.DataFrame) -> pd.DataFrame:
    """Standardise types and dates; drop rows with an invalid amount, date or type."""
    raw_rows = len(df)
    df = tidy(df)
    df["transaction_type"] = df["transaction_type"].str.lower().map(TX_TYPES)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"], errors="coerce")
    df["amount_inr"] = pd.to_numeric(df["amount_inr"], errors="coerce")
    df["kyc_status"] = df["kyc_status"].str.title()
    bad = (df["transaction_type"].isna() | df["transaction_date"].isna() | ~(df["amount_inr"] > 0)
           | ~df["kyc_status"].isin(["Verified", "Pending"]))
    df = df[~bad].rename(columns={"transaction_date": "date"})
    df = df.sort_values(["date", "investor_id"], kind="stable").reset_index(drop=True)
    df.insert(0, "tx_id", range(1, len(df) + 1))
    log.info("transactions: %d in, %d kept", raw_rows, len(df))
    return df


def clean_performance(df: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Force metrics to numeric, check the expense range and flag negative Sharpe ratios."""
    df = tidy(df)
    text = {"amfi_code", "scheme_name", "fund_house", "category", "plan", "risk_grade"}
    for col in df.columns.difference(list(text)):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    if df.isna().any().any():
        raise DataQualityError("scheme_performance has non-numeric metric values")
    if not df["expense_ratio_pct"].between(0.1, 2.5).all():
        raise DataQualityError("expense_ratio_pct outside 0.1-2.5")
    df["negative_sharpe_flag"] = (df["sharpe_ratio"] < 0).astype(int)
    df.insert(1, "as_of_date", as_of)
    return df


def clean_sip(df: pd.DataFrame) -> pd.DataFrame:
    """Recompute YoY growth and flag (not alter) outliers in new registrations."""
    df = tidy(df).sort_values("month").reset_index(drop=True)
    df["yoy_growth_pct"] = (df["sip_inflow_crore"].pct_change(12) * 100).round(2)
    q1, q3 = df["new_sip_accounts_lakh"].quantile([0.25, 0.75])
    df["is_new_accounts_outlier"] = (df["new_sip_accounts_lakh"] > q3 + 3 * (q3 - q1)).astype(int)
    return df


def build_dim_date(start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Calendar dimension covering every date used by a fact table, in whole months."""
    d = pd.Series(pd.date_range(start.replace(day=1), end + pd.offsets.MonthEnd(0)))
    fy = d.dt.year + (d.dt.month >= 4)
    return pd.DataFrame({
        "date_id": d.dt.strftime("%Y%m%d").astype(int), "date": d, "year": d.dt.year, "quarter": d.dt.quarter,
        "month": d.dt.month, "month_name": d.dt.strftime("%b"), "year_month": d.dt.strftime("%Y-%m"),
        "month_start": d - pd.to_timedelta(d.dt.day - 1, unit="D"),
        "fiscal_year": "FY" + (fy % 100).astype(str).str.zfill(2), "is_weekday": (d.dt.weekday < 5).astype(int),
    })


def transform(raw: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Clean everything and return {table name: frame}, checking AMFI codes on the way."""
    fund = tidy(raw["fund_master"])
    fund["launch_date"] = pd.to_datetime(fund["launch_date"])
    nav = clean_nav(raw["nav_history"])
    bench = clean_benchmarks(raw["benchmarks"])
    tx = clean_transactions(raw["transactions"])
    holdings = tidy(raw["holdings"])
    holdings["portfolio_date"] = pd.to_datetime(holdings["portfolio_date"])
    aum = tidy(raw["aum"])
    aum["date"] = pd.to_datetime(aum["date"])
    perf = clean_performance(raw["performance"], nav["date"].max())

    master = set(fund["amfi_code"])
    for name, df in {"nav": nav, "transactions": tx, "performance": perf, "holdings": holdings}.items():
        unknown = set(df["amfi_code"]) - master
        if unknown:
            raise DataQualityError(f"{name} has AMFI codes missing from fund_master: {sorted(unknown)}")

    dates = [nav["date"], bench["date"], tx["date"]]
    return {
        "dim_fund": fund,
        "dim_date": build_dim_date(min(s.min() for s in dates), max(s.max() for s in dates)),
        "fact_nav": nav,
        "fact_transactions": tx,
        "fact_performance": perf,
        "fact_portfolio": holdings,
        "fact_aum": aum,
        "fact_sip_industry": clean_sip(raw["sip"]),
        "fact_category_inflow": tidy(raw["category_inflows"]),
        "fact_folio": tidy(raw["folios"]),
        "fact_benchmark": bench,
    }


# ---------- load ----------
CSV_NAMES = {
    "dim_fund": "clean_fund_master.csv", "dim_date": "dim_date.csv", "fact_nav": "clean_nav.csv",
    "fact_transactions": "clean_transactions.csv", "fact_performance": "clean_performance.csv",
    "fact_portfolio": "clean_holdings.csv", "fact_aum": "clean_aum.csv", "fact_sip_industry": "clean_sip.csv",
    "fact_category_inflow": "clean_category_inflows.csv", "fact_folio": "clean_folios.csv",
    "fact_benchmark": "clean_benchmarks.csv",
}


def load(tables: dict[str, pd.DataFrame]) -> None:
    """Rebuild the database from schema.sql, load every table and verify the row counts."""
    with sqlite3.connect(DB_PATH) as con:
        con.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
    con.close()

    engine = create_engine(f"sqlite:///{DB_PATH.as_posix()}")

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_con, _):
        dbapi_con.execute("PRAGMA foreign_keys = ON")

    with engine.begin() as con:
        for name, df in tables.items():
            out = df.copy()
            for col in out.select_dtypes(include="datetime").columns:
                out[col] = out[col].dt.strftime(DATE_FMT)
            out.to_csv(PROCESSED_DIR / CSV_NAMES[name], index=False)
            cols = [r[1] for r in con.exec_driver_sql(f"PRAGMA table_info({name})")]
            out[cols].to_sql(name, con, if_exists="append", index=False, chunksize=5000)
            loaded = con.exec_driver_sql(f"SELECT COUNT(*) FROM {name}").scalar()
            if loaded != len(out):
                raise DataQualityError(f"{name}: {loaded} rows loaded, expected {len(out)}")
            log.info("%-22s %6d rows", name, loaded)
    engine.dispose()


def run() -> None:
    """Extract, transform, load."""
    raw = load_raw()
    (PROCESSED_DIR / "data_quality_report.txt").write_text(quality_report(raw), encoding="utf-8")
    load(transform(raw))
    log.info("database ready: %s", DB_PATH)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    try:
        run()
    except (FileNotFoundError, DataQualityError, sqlite3.Error) as exc:
        log.error("ETL failed: %s", exc)
        sys.exit(1)
