"""Simple fund recommender: top 3 funds by Sharpe ratio within a risk appetite.

Usage: python scripts/recommender.py Moderate      (Low, Moderate or High)
       python scripts/recommender.py               (asks)
"""
import sys

import pandas as pd

from config import PROCESSED_DIR

RISK_MAP = {
    "Low": ["Low"],
    "Moderate": ["Moderate", "Moderately High"],
    "High": ["High", "Very High"],
}


def recommend(appetite: str, top_n: int = 3) -> pd.DataFrame:
    """Return the top_n funds by computed Sharpe whose SEBI risk category fits the appetite."""
    key = appetite.strip().title()
    if key not in RISK_MAP:
        raise ValueError(f"risk appetite must be one of {', '.join(RISK_MAP)}")
    card = pd.read_csv(PROCESSED_DIR / "fund_scorecard.csv", dtype={"amfi_code": str})
    pick = card[card["risk_category"].isin(RISK_MAP[key])].nlargest(top_n, "sharpe")
    cols = ["scheme_name", "sub_category", "risk_category", "sharpe", "cagr_3yr_pct", "max_drawdown_pct", "expense_ratio_pct"]
    return pick[cols].round(2).reset_index(drop=True)


def main() -> None:
    appetite = sys.argv[1] if len(sys.argv) > 1 else input("Risk appetite (Low/Moderate/High): ")
    try:
        table = recommend(appetite)
    except ValueError as exc:
        sys.exit(f"ERROR: {exc}")
    table.index += 1
    print(f"\nTop {len(table)} funds for a {appetite.strip().title()} risk appetite\n")
    print(table.to_string())
    print("\nEducational output based on partly simulated data. Not investment advice.")


if __name__ == "__main__":
    main()
