"""Fetch live NAV history from mfapi.in and save one raw CSV per scheme.

Usage:
    python scripts/live_nav_fetch.py               # fetch once
    python scripts/live_nav_fetch.py --schedule    # keep running, fetch weekdays at 20:00

mfapi.in returns the official scheme name with the NAVs. The script compares it with the
expected name and writes the result to live_fetch_log.csv, so a wrong code is visible.
"""
import argparse
import sys
import time
from datetime import datetime, timedelta

import pandas as pd
import requests

from config import CORRECTED_SCHEMES, LIVE_DIR, LIVE_SCHEMES

API = "https://api.mfapi.in/mf/{code}"


def fetch_scheme(code: int, retries: int = 3, timeout: int = 20) -> tuple[dict, pd.DataFrame]:
    """Return (meta, NAV frame) for one scheme, retrying transient failures with backoff."""
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(API.format(code=code), timeout=timeout)
            resp.raise_for_status()
            payload = resp.json()
            break
        except (requests.RequestException, ValueError):
            if attempt == retries:
                raise
            time.sleep(2 ** attempt)
    if not payload.get("data"):
        raise ValueError(f"no NAV data returned for {code}")
    df = pd.DataFrame(payload["data"])
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    df = df.dropna().sort_values("date").reset_index(drop=True)
    df.insert(0, "amfi_code", str(code))
    return payload.get("meta", {}), df


def fetch_all() -> int:
    """Fetch every configured scheme. Returns the number that succeeded."""
    log = []
    for code, expected in {**LIVE_SCHEMES, **CORRECTED_SCHEMES}.items():
        try:
            meta, df = fetch_scheme(code)
        except (requests.RequestException, ValueError) as exc:
            print(f"  {code} {expected}: FAILED ({type(exc).__name__})")
            log.append({"amfi_code": code, "expected": expected, "api_scheme_name": "", "name_match": False,
                        "rows": 0, "latest_date": "", "latest_nav": "", "status": "failed"})
            continue
        LIVE_DIR.mkdir(parents=True, exist_ok=True)
        df.to_csv(LIVE_DIR / f"nav_{code}.csv", index=False)
        name = meta.get("scheme_name", "")
        match = all(word in name.lower() for word in expected.lower().split())
        last = df.iloc[-1]
        print(f"  {code}: {len(df)} rows, latest {last.nav} on {last.date:%Y-%m-%d} | {name}"
              + ("" if match else f"  <-- expected '{expected}'"))
        log.append({"amfi_code": code, "expected": expected, "api_scheme_name": name, "name_match": match,
                    "rows": len(df), "latest_date": f"{last.date:%Y-%m-%d}", "latest_nav": last.nav, "status": "ok"})
    ok = sum(r["status"] == "ok" for r in log)
    if ok:      # keep the previous files and log when the API is unreachable
        pd.DataFrame(log).to_csv(LIVE_DIR / "live_fetch_log.csv", index=False)
    return ok


def next_run(now: datetime) -> datetime:
    """Next weekday 20:00 strictly after `now`."""
    run = now.replace(hour=20, minute=0, second=0, microsecond=0)
    while run <= now or run.weekday() >= 5:
        run += timedelta(days=1)
    return run


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--schedule", action="store_true", help="run every weekday at 20:00 local time")
    args = ap.parse_args()
    if not args.schedule:
        ok = fetch_all()
        print(f"{ok}/{len(LIVE_SCHEMES) + len(CORRECTED_SCHEMES)} schemes fetched into {LIVE_DIR}")
        sys.exit(0 if ok else 1)
    while True:
        run = next_run(datetime.now())
        print(f"Next fetch: {run:%a %Y-%m-%d %H:%M}")
        time.sleep(max((run - datetime.now()).total_seconds(), 0))
        fetch_all()


if __name__ == "__main__":
    main()
