"""Build dashboard/bluestock_mf_dashboard.html: a self-contained, offline, interactive 4-page dashboard."""
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from config import PROCESSED_DIR as P  # noqa: E402

AGES = ["18-25", "26-35", "36-45", "46-55", "56+"]
TYPES = ["SIP", "Lumpsum", "Redemption"]
BENCH = {"NIFTY50": "NIFTY 50", "NIFTY100": "NIFTY 100", "NIFTY500": "NIFTY 500", "NIFTY_MIDCAP150": "NIFTY Midcap 150", "BSE_SMALLCAP": "BSE SmallCap"}


def weekly(df: pd.DataFrame, key: str, value: str) -> pd.DataFrame:
    """Wide frame of the first value and then weekly closes."""
    wide = df.pivot(index="date", columns=key, values=value)
    return pd.concat([wide.iloc[[0]], wide.resample("W-FRI").last().iloc[1:]])


def build_data() -> dict:
    """Aggregate the clean CSVs into the compact payload used by the page."""
    code = {"amfi_code": str}
    card = pd.read_csv(P / "fund_scorecard.csv", dtype=code)
    nav = weekly(pd.read_csv(P / "clean_nav.csv", dtype=code, parse_dates=["date"]), "amfi_code", "nav")
    raw_bench = pd.read_csv(P / "clean_benchmarks.csv", parse_dates=["date"])
    bench = weekly(raw_bench, "index_name", "close_value")
    nifty = raw_bench[raw_bench["index_name"] == "NIFTY50"].set_index("date")["close_value"].resample("ME").last()
    nifty.index = nifty.index.strftime("%Y-%m")
    aum = pd.read_csv(P / "clean_aum.csv").sort_values("date")
    sip = pd.read_csv(P / "clean_sip.csv")
    cat = pd.read_csv(P / "clean_category_inflows.csv").pivot(index="category", columns="month", values="net_inflow_crore")

    tx = pd.read_csv(P / "clean_transactions.csv")
    tx["month"] = tx["date"].str[:7] + "-01"
    keys = {"state": sorted(tx["state"].unique()), "age": AGES, "tier": ["T30", "B30"], "month": sorted(tx["month"].unique()), "type": TYPES}
    dims = {"state": "state", "age": "age_group", "tier": "city_tier", "month": "month", "type": "transaction_type"}
    cube = tx.groupby(list(dims.values()))["amount_inr"].agg(["size", "sum"]).reset_index()
    for k, col in dims.items():
        cube[col] = cube[col].map({v: i for i, v in enumerate(keys[k])})

    short = card["scheme_name"].str.replace(r" (Fund|Plan|Growth)\b|- ?Growth", "", regex=True).str.replace(r"[\s-]+$", "", regex=True).str.replace(" - ", " ")
    funds = pd.DataFrame({
        "code": card["amfi_code"], "name": short, "house": card["fund_house"], "cat": card["sub_category"], "plan": card["plan"],
        "debt": card["category"].eq("Debt"), "score": card["score"], "r1": card["cagr_1yr_pct"], "r3": card["cagr_3yr_pct"],
        "vol": card["volatility_pct"], "sharpe": card["sharpe"], "sortino": card["sortino"], "alpha": card["alpha_ann_pct"],
        "beta": card["beta"], "dd": card["max_drawdown_pct"], "exp": card["expense_ratio_pct"], "aum": card["aum_crore"]})
    return {
        "aum": aum[["fund_house", "date", "aum_lakh_crore"]].values.tolist(),
        "funds": json.loads(funds.round(3).to_json(orient="records")),
        "navDates": nav.index.strftime("%Y-%m-%d").tolist(),
        "nav": {c: nav[c].round(3).tolist() for c in nav},
        "bench": {label: bench[c].round(2).tolist() for c, label in BENCH.items()},
        "txKeys": keys, "tx": cube.values.tolist(),
        "sip": [[r.month, r.sip_inflow_crore, r.active_sip_accounts_crore, float(nifty[r.month])] for r in sip.itertuples()],
        "catMonths": cat.columns.tolist(), "cats": [[c, cat.loc[c].tolist()] for c in cat.index],
    }


def main() -> None:
    html = (HERE / "web" / "template.html").read_text(encoding="utf-8")
    lib = (HERE / "web" / "plotly-cartesian.min.js").read_text(encoding="utf-8")
    out = HERE / "bluestock_mf_dashboard.html"
    data = json.dumps(build_data(), separators=(",", ":"))
    out.write_text(html.replace("/*DATA*/", data).replace("/*PLOTLY*/", lib), encoding="utf-8")
    print(f"Wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
