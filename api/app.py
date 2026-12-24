"""Read-only Flask API over bluestock_mf.db.

Run:  python api/app.py       then open http://127.0.0.1:5000/
"""
import sqlite3
import sys
from pathlib import Path

from flask import Flask, abort, jsonify, request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from config import DB_PATH  # noqa: E402
from recommender import RISK_MAP, recommend  # noqa: E402

app = Flask(__name__)


def query(sql: str, params: tuple = ()) -> list[dict]:
    """Run a read-only query and return rows as dicts."""
    con = sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql, params)]
    finally:
        con.close()


@app.get("/")
def index():
    """List the endpoints."""
    return jsonify(endpoints=["/funds?category=Equity", "/funds/<amfi_code>/nav?limit=30", "/recommend?risk=Moderate", "/sip/yearly"])


@app.get("/funds")
def funds():
    """All schemes, optionally filtered by category."""
    cat = request.args.get("category")
    sql = "SELECT amfi_code, scheme_name, fund_house, category, sub_category, plan, expense_ratio_pct FROM dim_fund"
    return jsonify(query(sql + " WHERE category = ?", (cat,)) if cat else query(sql))


@app.get("/funds/<code>/nav")
def nav(code: str):
    """Latest NAVs for one scheme, newest first (limit 1 to 2000, default 30)."""
    limit = min(max(request.args.get("limit", 30, type=int), 1), 2000)
    rows = query("SELECT date, nav, daily_return_pct FROM fact_nav WHERE amfi_code = ? ORDER BY date DESC LIMIT ?", (code, limit))
    if not rows:
        abort(404, description=f"unknown amfi_code {code}")
    return jsonify(rows)


@app.get("/recommend")
def recommend_funds():
    """Top 3 funds for a risk appetite."""
    risk = request.args.get("risk", "Moderate").title()
    if risk not in RISK_MAP:
        abort(400, description=f"risk must be one of {', '.join(RISK_MAP)}")
    return jsonify(recommend(risk).to_dict(orient="records"))


@app.get("/sip/yearly")
def sip_yearly():
    """Total SIP inflow by year."""
    return jsonify(query("SELECT SUBSTR(month, 1, 4) AS year, SUM(sip_inflow_crore) AS inflow_crore FROM fact_sip_industry GROUP BY 1"))


@app.errorhandler(400)
@app.errorhandler(404)
def handle_error(err):
    """Errors as JSON."""
    return jsonify(error=err.description), err.code


if __name__ == "__main__":
    app.run()
