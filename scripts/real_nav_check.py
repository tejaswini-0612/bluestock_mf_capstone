"""Compare real large cap NAVs from mfapi.in with the supplied NAVs of the same six funds.

Needs the files saved by live_nav_fetch.py. Writes data/processed/real_nav_check.csv.
"""
import sys

import numpy as np
import pandas as pd

from compute_metrics import daily_returns, load_prices
from config import CORRECTED_SCHEMES, LIVE_DIR, PROCESSED_DIR, TRADING_DAYS

# real code -> code of the same fund in the supplied data (Direct plan where the data has one)
SAME_FUND = {"119018": "125497", "119598": "119552", "120586": "120504", "118632": "118633", "120465": "119093", "120152": "120841"}
NAMES = {**{str(k): v for k, v in CORRECTED_SCHEMES.items()}, "118632": "Nippon Large Cap"}


def pairwise(rets: pd.DataFrame) -> np.ndarray:
    """Correlations of every distinct pair of columns."""
    c = rets.corr().to_numpy()
    return c[np.triu_indices_from(c, 1)]


def compare() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (per-fund table, real returns, supplied returns) over the supplied data's dates."""
    missing = [c for c in SAME_FUND if not (LIVE_DIR / f"nav_{c}.csv").exists()]
    if missing:
        raise FileNotFoundError(f"run live_nav_fetch.py first, missing codes: {', '.join(missing)}")
    _, nav, _ = load_prices()
    real = pd.concat({NAMES[c]: pd.read_csv(LIVE_DIR / f"nav_{c}.csv", parse_dates=["date"]).set_index("date")["nav"] for c in SAME_FUND}, axis=1, sort=True)
    real = real.loc[nav.index[0]:nav.index[-1]].dropna()
    given = nav[list(SAME_FUND.values())].set_axis(real.columns, axis=1)
    r1, r2 = daily_returns(real), daily_returns(given)
    years = (real.index[-1] - real.index[0]).days / 365.25
    table = pd.DataFrame({
        "real_cagr_pct": ((real.iloc[-1] / real.iloc[0]) ** (1 / years) - 1) * 100,
        "supplied_cagr_pct": ((given.iloc[-1] / given.iloc[0]) ** (1 / years) - 1) * 100,
        "real_volatility_pct": r1.std() * np.sqrt(TRADING_DAYS) * 100,
        "supplied_volatility_pct": r2.std() * np.sqrt(TRADING_DAYS) * 100,
        "real_avg_correlation": (r1.corr().sum() - 1) / (r1.shape[1] - 1),
        "supplied_avg_correlation": (r2.corr().sum() - 1) / (r2.shape[1] - 1),
    }).rename_axis("fund").round(2)
    return table, r1, r2


def main() -> None:
    try:
        table, r1, r2 = compare()
    except FileNotFoundError as exc:
        sys.exit(f"ERROR: {exc}")
    table.to_csv(PROCESSED_DIR / "real_nav_check.csv")
    print(table.to_string())
    print(f"\nPairwise correlation: real {pairwise(r1).min():.2f} to {pairwise(r1).max():.2f}, supplied {pairwise(r2).min():.2f} to {pairwise(r2).max():.2f}")


if __name__ == "__main__":
    main()
