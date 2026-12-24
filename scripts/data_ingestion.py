"""Day 1: load the 10 raw CSVs, profile them and write a data quality report."""
import sys

import pandas as pd

from config import PROCESSED_DIR, RAW_DIR, RAW_FILES


def load_raw() -> dict[str, pd.DataFrame]:
    """Read every raw CSV into a dict. Raises FileNotFoundError listing anything missing."""
    missing = [f for f in RAW_FILES.values() if not (RAW_DIR / f).exists()]
    if missing:
        raise FileNotFoundError(f"Missing in {RAW_DIR}: {', '.join(missing)}")
    return {
        name: pd.read_csv(RAW_DIR / f, dtype={"amfi_code": str})
        for name, f in RAW_FILES.items()
    }


def quality_report(raw: dict[str, pd.DataFrame]) -> str:
    """Row counts, nulls, duplicates, AMFI code checks and known anomalies, as text."""
    lines = ["DATA QUALITY REPORT", "=" * 60, "", f"{'dataset':<18}{'rows':>8}{'cols':>6}{'nulls':>7}{'dupes':>7}"]
    for name, df in raw.items():
        lines.append(f"{name:<18}{len(df):>8}{df.shape[1]:>6}{int(df.isna().sum().sum()):>7}{int(df.duplicated().sum()):>7}")
    lines.append("(the 12 SIP nulls are 2022 YoY growth, which has no prior year to compare with)")

    master = set(raw["fund_master"]["amfi_code"])
    lines += ["", "AMFI CODE VALIDATION (against fund_master)"]
    for name in ("nav_history", "performance", "transactions", "holdings"):
        codes = set(raw[name]["amfi_code"])
        lines.append(f"  {name:<14} unknown codes: {sorted(codes - master) or 'none'} | master codes absent: {len(master - codes)}")

    sip = raw["sip"]
    q1, q3 = sip["new_sip_accounts_lakh"].quantile([0.25, 0.75])
    out = sip[sip["new_sip_accounts_lakh"] > q3 + 3 * (q3 - q1)]
    lines += ["", "OUTLIERS"]
    lines += [f"  new_sip_accounts_lakh = {r.new_sip_accounts_lakh} in {r.month} (others: {q1:.1f}-{q3:.1f} lakh IQR); kept, flagged"
              for r in out.itertuples()]
    return "\n".join(lines) + "\n"


def main() -> None:
    raw = load_raw()
    for name, df in raw.items():
        print(f"\n=== {name} {df.shape} ===\n{df.dtypes.to_string()}\n{df.head(3).to_string()}")
    master = raw["fund_master"]
    print("\n=== fund_master categories ===")
    for col in ("fund_house", "category", "sub_category", "risk_category"):
        print(f"{col}: {sorted(master[col].unique())}")
    report = quality_report(raw)
    (PROCESSED_DIR / "data_quality_report.txt").write_text(report, encoding="utf-8")
    print("\n" + report)


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as exc:
        sys.exit(f"ERROR: {exc}")
