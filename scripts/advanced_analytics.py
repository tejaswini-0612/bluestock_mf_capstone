"""Day 6: VaR/CVaR, rolling Sharpe, cohorts, SIP continuity, sector HHI, Monte Carlo and Markowitz."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize

from compute_metrics import daily_returns, load_prices
from config import PROCESSED_DIR, RANDOM_SEED, RISK_FREE_RATE, TRADING_DAYS


def load_transactions() -> pd.DataFrame:
    """Clean transactions with parsed dates."""
    return pd.read_csv(PROCESSED_DIR / "clean_transactions.csv", dtype={"amfi_code": str}, parse_dates=["date"])


def var_cvar(rets: pd.DataFrame, level: float = 0.95) -> pd.DataFrame:
    """Historical one-day VaR (5th percentile) and CVaR (mean of returns at or below VaR), in %."""
    var = rets.quantile(1 - level)
    cvar = rets.where(rets.le(var)).mean()
    return pd.DataFrame({"var_95_pct": var * 100, "cvar_95_pct": cvar * 100, "worst_day_pct": rets.min() * 100})


def rolling_sharpe(rets: pd.DataFrame, window: int = 90) -> pd.DataFrame:
    """Rolling mean / rolling std x sqrt(252), as the brief defines it (no risk-free deduction)."""
    roll = rets.rolling(window)
    return (roll.mean() / roll.std() * np.sqrt(TRADING_DAYS)).dropna(how="all")


def cohort_analysis(tx: pd.DataFrame, fund: pd.DataFrame) -> pd.DataFrame:
    """Investors grouped by the year of their first transaction."""
    tx = tx.merge(fund[["amfi_code", "sub_category"]], on="amfi_code")
    tx["cohort"] = tx.groupby("investor_id")["date"].transform("min").dt.year
    rows = []
    for year, g in tx.groupby("cohort"):
        buys, n = g[g["transaction_type"] != "Redemption"], g["investor_id"].nunique()
        redeemed = g.loc[g["transaction_type"] == "Redemption", "amount_inr"].sum()
        rows.append({
            "cohort": year, "investors": n, "transactions_per_investor": len(g) / n,
            "avg_sip_inr": g.loc[g["transaction_type"] == "SIP", "amount_inr"].mean(),
            "total_invested_cr": buys["amount_inr"].sum() / 1e7,
            "invested_per_investor_inr": buys["amount_inr"].sum() / n,
            "redeemed_pct_of_invested": redeemed / buys["amount_inr"].sum() * 100,
            "top_category": buys.groupby("sub_category")["amount_inr"].sum().idxmax(),
        })
    return pd.DataFrame(rows).round(2)


def sip_continuity(tx: pd.DataFrame, min_sips: int = 6, max_gap: int = 35) -> pd.DataFrame:
    """Average days between SIPs for investors with 6+ SIPs; at-risk when above 35 days."""
    sip = tx[tx["transaction_type"] == "SIP"].sort_values(["investor_id", "date"])
    gaps = sip.groupby("investor_id")["date"].diff().dt.days
    g = sip.assign(gap=gaps).groupby("investor_id").agg(
        sip_count=("date", "size"), avg_gap_days=("gap", "mean"), max_gap_days=("gap", "max"),
        last_sip=("date", "max"), avg_sip_inr=("amount_inr", "mean")).reset_index()
    g = g[g["sip_count"] >= min_sips].copy()
    cols = ["avg_gap_days", "max_gap_days", "avg_sip_inr"]
    g[cols] = g[cols].round(1)
    g["status"] = np.where(g["avg_gap_days"] > max_gap, "At-risk", "Regular")
    return g.sort_values("avg_gap_days", ascending=False)


def sector_hhi(hold: pd.DataFrame, fund: pd.DataFrame) -> pd.DataFrame:
    """Herfindahl-Hirschman Index of sector weights (0-10,000) per equity fund."""
    sector = hold.groupby(["amfi_code", "sector"])["weight_pct"].sum().reset_index()
    g = sector.groupby("amfi_code")
    out = pd.DataFrame({"hhi": g["weight_pct"].apply(lambda w: (w ** 2).sum()), "sectors": g.size()})
    top = sector.loc[g["weight_pct"].idxmax()].set_index("amfi_code")
    out["top_sector"], out["top_sector_pct"] = top["sector"], top["weight_pct"]
    out["concentration"] = np.where(out["hhi"] > 2500, "High", np.where(out["hhi"] >= 1500, "Moderate", "Low"))
    return (fund[["amfi_code", "scheme_name", "sub_category"]].merge(out.reset_index(), on="amfi_code")
            .sort_values("hhi", ascending=False).round(1))


def monte_carlo(prices: pd.Series, years: int = 5, paths: int = 2000, seed: int = RANDOM_SEED) -> pd.DataFrame:
    """Project NAV with geometric Brownian motion; returns 5/25/50/75/95 percentile bands."""
    logr = np.log(prices).diff().dropna()
    steps = np.random.default_rng(seed).normal(logr.mean(), logr.std(), (years * TRADING_DAYS, paths))
    sims = prices.iloc[-1] * np.exp(np.vstack([np.zeros(paths), steps.cumsum(axis=0)]))
    return pd.DataFrame(np.percentile(sims, [5, 25, 50, 75, 95], axis=1).T,
                        columns=["p5", "p25", "p50", "p75", "p95"])


def _port(w: np.ndarray, mu: np.ndarray, cov: np.ndarray) -> tuple[float, float]:
    return float(w @ mu), float(np.sqrt(w @ cov @ w))


def efficient_frontier(rets: pd.DataFrame, points: int = 30) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Long-only Markowitz frontier. Returns (frontier points, min-variance and max-Sharpe weights)."""
    mu, cov = rets.mean().to_numpy() * TRADING_DAYS, rets.cov().to_numpy() * TRADING_DAYS
    n = len(mu)
    x0, bounds = np.full(n, 1 / n), [(0, 1)] * n
    full = {"type": "eq", "fun": lambda w: w.sum() - 1}
    opts = {"ftol": 1e-12, "maxiter": 500}

    def solve(fun, extra=()):
        res = minimize(fun, x0, bounds=bounds, constraints=[full, *extra], options=opts)
        if not res.success:
            raise RuntimeError(f"optimiser failed: {res.message}")
        return res.x

    def variance(w):
        return w @ cov @ w

    w_min = solve(variance)
    w_max = solve(lambda w: -(w @ mu - RISK_FREE_RATE) / np.sqrt(w @ cov @ w))
    rows = []
    for target in np.linspace(w_min @ mu, mu.max(), points):
        ret, vol = _port(solve(variance, [{"type": "eq", "fun": lambda w, t=target: w @ mu - t}]), mu, cov)
        rows.append({"return_pct": ret * 100, "volatility_pct": vol * 100})
    weights = pd.DataFrame({"Min variance": w_min, "Max Sharpe": w_max}, index=rets.columns)
    stats_ = pd.DataFrame({c: dict(zip(["return", "volatility"], _port(weights[c].to_numpy(), mu, cov))) for c in weights})
    return pd.DataFrame(rows), pd.concat([weights, stats_]).round(4)


def top_equity_funds(n: int = 5) -> pd.DataFrame:
    """Best n equity funds on the scorecard."""
    card = pd.read_csv(PROCESSED_DIR / "fund_scorecard.csv", dtype={"amfi_code": str})
    return card[card["category"] == "Equity"].nsmallest(n, "rank")[["amfi_code", "scheme_name"]]


def compute_all() -> None:
    """Run every analysis and write the CSV outputs."""
    fund, nav, _ = load_prices()
    rets, tx = daily_returns(nav), load_transactions()
    names = fund[["amfi_code", "scheme_name", "sub_category", "risk_category"]]
    vc = names.merge(var_cvar(rets).rename_axis("amfi_code").reset_index(), on="amfi_code").sort_values("var_95_pct")
    vc.round(3).to_csv(PROCESSED_DIR / "var_cvar_report.csv", index=False)
    cohort_analysis(tx, fund).to_csv(PROCESSED_DIR / "cohort_analysis.csv", index=False)
    sip_continuity(tx).to_csv(PROCESSED_DIR / "sip_continuity.csv", index=False)
    hold = pd.read_csv(PROCESSED_DIR / "clean_holdings.csv", dtype={"amfi_code": str})
    sector_hhi(hold, fund).to_csv(PROCESSED_DIR / "sector_hhi.csv", index=False)
    top = top_equity_funds()
    frontier, weights = efficient_frontier(rets[top["amfi_code"]])
    frontier.round(3).to_csv(PROCESSED_DIR / "efficient_frontier.csv", index=False)
    weights.rename_axis("amfi_code").to_csv(PROCESSED_DIR / "portfolio_weights.csv")
    monte_carlo(nav[top["amfi_code"].iloc[0]]).round(3).to_csv(PROCESSED_DIR / "monte_carlo_bands.csv", index_label="day")


if __name__ == "__main__":
    compute_all()
    print("Advanced analytics written to", PROCESSED_DIR)
