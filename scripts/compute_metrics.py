"""Day 4: return and risk metrics from NAV history, plus the 0-100 fund scorecard.

Conventions (from the brief): 252 trading days a year, risk-free rate 6.5%, periods counted
in NAV rows, alpha = OLS intercept x 252 and beta = OLS slope against NIFTY 100.
"""
import numpy as np
import pandas as pd
from scipy import stats

from config import PROCESSED_DIR, RISK_FREE_RATE, TRADING_DAYS

PERIODS = {"1yr": 1, "3yr": 3, "5yr": 5}
WEIGHTS = {"return_3yr": 0.30, "sharpe": 0.25, "alpha": 0.20, "expense": 0.15, "max_dd": 0.10}
MARKET = "NIFTY100"


def load_prices() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (fund master, NAV wide, benchmark wide)."""
    fund = pd.read_csv(PROCESSED_DIR / "clean_fund_master.csv", dtype={"amfi_code": str})
    nav = pd.read_csv(PROCESSED_DIR / "clean_nav.csv", dtype={"amfi_code": str}, parse_dates=["date"])
    bench = pd.read_csv(PROCESSED_DIR / "clean_benchmarks.csv", parse_dates=["date"])
    return (fund, nav.pivot(index="date", columns="amfi_code", values="nav"),
            bench.pivot(index="date", columns="index_name", values="close_value"))


def daily_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Simple daily returns, first (undefined) row removed."""
    return prices.pct_change().iloc[1:]


def cagr(prices: pd.Series, years: float | None = None) -> float:
    """CAGR over the last `years` x 252 rows (or all history). NaN if history is too short."""
    n = len(prices) - 1 if years is None else int(years * TRADING_DAYS)
    if n > len(prices) - 1:
        return np.nan
    return (prices.iloc[-1] / prices.iloc[-1 - n]) ** (TRADING_DAYS / n) - 1


def annualised_return(r: pd.Series) -> float:
    """(1 + r).prod() ^ (252 / n) - 1."""
    return (1 + r).prod() ** (TRADING_DAYS / len(r)) - 1


def sharpe(r: pd.Series, rf: float = RISK_FREE_RATE) -> float:
    """Annualised mean excess daily return over annualised volatility."""
    return (r.mean() - rf / TRADING_DAYS) / r.std() * np.sqrt(TRADING_DAYS)


def sortino(r: pd.Series, rf: float = RISK_FREE_RATE) -> float:
    """Like Sharpe, but the denominator is the std of negative-return days (brief's definition)."""
    return (r.mean() - rf / TRADING_DAYS) / r[r < 0].std() * np.sqrt(TRADING_DAYS)


def alpha_beta(r: pd.Series, m: pd.Series) -> dict:
    """OLS of fund on market daily returns."""
    fit = stats.linregress(m, r)
    return {"alpha_ann_pct": fit.intercept * TRADING_DAYS * 100, "beta": fit.slope,
            "r_squared": fit.rvalue ** 2, "beta_p_value": fit.pvalue}


def max_drawdown(prices: pd.Series) -> dict:
    """Worst peak-to-trough fall with its peak, trough and recovery dates."""
    dd = prices / prices.cummax() - 1
    trough = dd.idxmin()
    peak = prices.loc[:trough].idxmax()
    after = prices.loc[trough:]
    back = after[after >= prices[peak]]
    return {"max_drawdown_pct": dd.min() * 100, "peak_date": peak.date(), "trough_date": trough.date(),
            "recovery_date": back.index[0].date() if len(back) else None}


def tracking_error(r: pd.Series, b: pd.Series) -> float:
    """Annualised std of the daily return difference."""
    return (r - b).std() * np.sqrt(TRADING_DAYS)


def information_ratio(r: pd.Series, b: pd.Series) -> float:
    """Annualised mean active return over tracking error."""
    return (r - b).mean() * TRADING_DAYS / tracking_error(r, b)


def scorecard(m: pd.DataFrame) -> pd.DataFrame:
    """Weighted percentile ranks, 0-100. Lower expense and shallower drawdown rank higher."""
    ranks = pd.DataFrame({
        "return_3yr": m["cagr_3yr_pct"].rank(pct=True),
        "sharpe": m["sharpe"].rank(pct=True),
        "alpha": m["alpha_ann_pct"].rank(pct=True),
        "expense": m["expense_ratio_pct"].rank(pct=True, ascending=False),
        "max_dd": m["max_drawdown_pct"].rank(pct=True),       # -5% ranks above -30%
    })
    m = m.copy()
    m["score"] = (sum(ranks[k] * w for k, w in WEIGHTS.items()) * 100).round(1)
    m["rank"] = m["score"].rank(ascending=False, method="min").astype(int)
    m["category_rank"] = m.groupby("sub_category")["score"].rank(ascending=False, method="min").astype(int)
    return m.sort_values("rank")


def compute_all() -> pd.DataFrame:
    """Compute every metric, write the report CSVs and return the scorecard."""
    fund, nav, bench = load_prices()
    rets, bret = daily_returns(nav), daily_returns(bench)
    rows = []
    for code in fund["amfi_code"]:
        p, r = nav[code], rets[code]
        rows.append({
            "amfi_code": code,
            **{f"cagr_{k}_pct": cagr(p, y) * 100 for k, y in PERIODS.items()},
            "cagr_full_period_pct": cagr(p) * 100,
            "ann_return_pct": annualised_return(r) * 100,
            "volatility_pct": r.std() * np.sqrt(TRADING_DAYS) * 100,
            "sharpe": sharpe(r), "sortino": sortino(r),
            **alpha_beta(r, bret[MARKET]), **max_drawdown(p),
            "tracking_error_pct": tracking_error(r, bret[MARKET]) * 100,
            "information_ratio": information_ratio(r, bret[MARKET]),
        })
    keep = ["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan", "risk_category", "expense_ratio_pct"]
    aum = pd.read_csv(PROCESSED_DIR / "clean_performance.csv", dtype={"amfi_code": str})[["amfi_code", "aum_crore"]]
    m = scorecard(fund[keep].merge(aum, on="amfi_code").merge(pd.DataFrame(rows), on="amfi_code"))

    def save(cols: list[str], name: str, sort: str) -> None:
        m[["amfi_code", "scheme_name", "sub_category", *cols]].sort_values(sort, ascending=False).round(4).to_csv(
            PROCESSED_DIR / name, index=False)

    long = rets.reset_index().melt("date", var_name="amfi_code", value_name="daily_return")
    long["daily_return"] = long["daily_return"].round(8)
    long.to_csv(PROCESSED_DIR / "returns_computed.csv", index=False)
    save(["cagr_1yr_pct", "cagr_3yr_pct", "cagr_5yr_pct", "cagr_full_period_pct", "ann_return_pct"], "cagr_report.csv", "cagr_3yr_pct")
    save(["sharpe", "volatility_pct"], "sharpe_values.csv", "sharpe")
    save(["sortino"], "sortino_values.csv", "sortino")
    save(["alpha_ann_pct", "beta", "r_squared", "beta_p_value", "tracking_error_pct", "information_ratio"], "alpha_beta.csv", "alpha_ann_pct")
    save(["max_drawdown_pct", "peak_date", "trough_date", "recovery_date"], "max_drawdown.csv", "max_drawdown_pct")
    m.round(4).to_csv(PROCESSED_DIR / "fund_scorecard.csv", index=False)
    reconcile(m)
    return m


def reconcile(m: pd.DataFrame) -> pd.DataFrame:
    """Compare NAV-computed metrics with the values supplied in 07_scheme_performance.csv."""
    p = pd.read_csv(PROCESSED_DIR / "clean_performance.csv", dtype={"amfi_code": str}).set_index("amfi_code")
    m = m.set_index("amfi_code")
    pairs = {"1yr return %": ("cagr_1yr_pct", "return_1yr_pct"), "3yr CAGR %": ("cagr_3yr_pct", "return_3yr_pct"),
             "Volatility %": ("volatility_pct", "std_dev_ann_pct"), "Sharpe": ("sharpe", "sharpe_ratio"),
             "Beta": ("beta", "beta"), "Max drawdown %": ("max_drawdown_pct", "max_drawdown_pct")}
    out = pd.DataFrame([{
        "metric": k, "computed_median": m[a].median(), "supplied_median": p[b].median(),
        "median_abs_gap": (m[a] - p[b]).abs().median(), "correlation": m[a].corr(p[b]),
    } for k, (a, b) in pairs.items()]).round(3)
    out.to_csv(PROCESSED_DIR / "metric_reconciliation.csv", index=False)
    return out


if __name__ == "__main__":
    card = compute_all()
    print(card[["rank", "scheme_name", "score", "cagr_3yr_pct", "sharpe", "alpha_ann_pct", "beta", "max_drawdown_pct"]].head(10).round(2).to_string(index=False))
