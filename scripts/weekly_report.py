"""Bonus: weekly HTML performance summary, saved to reports/weekly_report.html and optionally emailed.

Usage: python scripts/weekly_report.py
       python scripts/weekly_report.py --send      (needs SMTP_HOST, SMTP_USER, SMTP_PASSWORD and REPORT_TO)
"""
import argparse
import os
import smtplib
import sys
from email.message import EmailMessage

import pandas as pd

from compute_metrics import load_prices
from config import REPORTS_DIR


def build_html() -> str:
    """Weekly return table: top 5, bottom 5 and the benchmarks."""
    fund, nav, bench = load_prices()
    week = ((nav.iloc[-1] / nav.iloc[-6] - 1) * 100).rename("1 week %")
    month = ((nav.iloc[-1] / nav.iloc[-22] - 1) * 100).rename("1 month %")
    table = fund[["amfi_code", "scheme_name", "sub_category"]].set_index("amfi_code").join([week, month]).round(2)
    table = table.rename(columns={"scheme_name": "Scheme", "sub_category": "Category"}).sort_values("1 week %", ascending=False)
    idx = pd.DataFrame({"1 week %": (bench.iloc[-1] / bench.iloc[-6] - 1) * 100, "1 month %": (bench.iloc[-1] / bench.iloc[-22] - 1) * 100}).round(2)
    style = "<style>body{font-family:Segoe UI,Arial,sans-serif;color:#2e2233}table{border-collapse:collapse;margin-bottom:20px}td,th{padding:6px 10px;border-bottom:1px solid #eddfea;text-align:left}</style>"
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'>{style}</head><body><h2>Weekly mutual fund summary, {nav.index[-1]:%d %b %Y}</h2>"
            f"<p>{(week > 0).sum()} of {len(week)} schemes rose this week. Median move: {week.median():.2f}%.</p>"
            f"<h3>Top 5</h3>{table.head(5).to_html(index=False, border=0)}<h3>Bottom 5</h3>{table.tail(5).to_html(index=False, border=0)}"
            f"<h3>Benchmarks</h3>{idx.to_html(border=0)}<p>Prepared by Tejaswini Jaiswal. Educational use only. Not investment advice.</p></body></html>")


def send(html: str) -> None:
    """Email the report using SMTP settings from environment variables."""
    names = ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "REPORT_TO")
    missing = [n for n in names if not os.getenv(n)]
    if missing:
        sys.exit(f"ERROR: set these environment variables first: {', '.join(missing)}")
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = "Weekly mutual fund summary", os.environ["SMTP_USER"], os.environ["REPORT_TO"]
    msg.set_content("Open this email in an HTML-capable client.")
    msg.add_alternative(html, subtype="html")
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587"))) as smtp:
        smtp.starttls()
        smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(msg)


def main() -> None:
    ap = argparse.ArgumentParser(description="Weekly HTML performance summary")
    ap.add_argument("--send", action="store_true", help="email the report as well as saving it")
    args = ap.parse_args()
    html = build_html()
    out = REPORTS_DIR / "weekly_report.html"
    out.write_text(html, encoding="utf-8")
    print("Saved", out)
    if args.send:
        send(html)
        print("Sent to", os.environ["REPORT_TO"])


if __name__ == "__main__":
    main()
