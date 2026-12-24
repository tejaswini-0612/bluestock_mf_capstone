"""Checks on the formulas (against hand-worked values), cleaning rules, database and API."""
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "api")]
import advanced_analytics as aa  # noqa: E402
import compute_metrics as cm  # noqa: E402
import etl_pipeline as etl  # noqa: E402
from config import CORRECTED_SCHEMES, DB_PATH, PROCESSED_DIR  # noqa: E402
from live_nav_fetch import next_run  # noqa: E402
from recommender import recommend  # noqa: E402

DAYS = pd.bdate_range("2024-01-01", periods=253)


def test_cagr_doubling_in_one_year():
    assert cm.cagr(pd.Series(np.linspace(100, 200, 253)), 1) == pytest.approx(1.0)


def test_cagr_needs_enough_history():
    assert np.isnan(cm.cagr(pd.Series(np.linspace(100, 200, 253)), 5))


def test_max_drawdown():
    out = cm.max_drawdown(pd.Series([100, 120, 90, 125.0], index=DAYS[:4]))
    assert out["max_drawdown_pct"] == pytest.approx(-25)
    assert (out["peak_date"], out["trough_date"], out["recovery_date"]) == tuple(d.date() for d in DAYS[1:4])


def test_sharpe_and_sortino_by_hand():
    r = pd.Series([0.01, -0.02, 0.03, -0.01])
    excess = 0.0025 - 0.065 / 252
    assert cm.sharpe(r) == pytest.approx(excess / np.std(r, ddof=1) * 252 ** 0.5)
    assert cm.sortino(r) == pytest.approx(excess / np.std([-0.02, -0.01], ddof=1) * 252 ** 0.5)


def test_alpha_beta_recovers_known_line():
    m = pd.Series(np.random.default_rng(0).normal(0, 0.01, 500))
    out = cm.alpha_beta(0.0001 + 0.9 * m, m)
    assert out["beta"] == pytest.approx(0.9)
    assert out["alpha_ann_pct"] == pytest.approx(2.52)


def test_scorecard_weights_and_order():
    assert sum(cm.WEIGHTS.values()) == pytest.approx(1)
    df = pd.DataFrame({"cagr_3yr_pct": [20, 10], "sharpe": [1, 0.5], "alpha_ann_pct": [2, 1], "expense_ratio_pct": [0.5, 1.5],
                       "max_drawdown_pct": [-10, -30], "sub_category": ["A", "A"]})
    assert cm.scorecard(df)["score"].tolist() == [100, 50]


def test_var_cvar():
    out = aa.var_cvar(pd.DataFrame({"f": np.arange(-50, 51) / 1000}))
    assert out.loc["f", "var_95_pct"] == pytest.approx(-4.5)
    assert out.loc["f", "cvar_95_pct"] == pytest.approx(-4.75)


def test_hhi():
    hold = pd.DataFrame({"amfi_code": ["1"] * 3, "sector": ["IT", "IT", "Bank"], "weight_pct": [30, 20, 50.0]})
    fund = pd.DataFrame({"amfi_code": ["1"], "scheme_name": ["x"], "sub_category": ["y"]})
    assert aa.sector_hhi(hold, fund)["hhi"].iloc[0] == 5000


def test_sip_continuity_flag():
    monthly = pd.date_range("2024-01-01", periods=6, freq="30D")
    slow = pd.date_range("2024-01-01", periods=6, freq="50D")
    tx = pd.DataFrame({"investor_id": ["A"] * 6 + ["B"] * 6 + ["C"] * 2, "date": [*monthly, *slow, *monthly[:2]], "transaction_type": "SIP", "amount_inr": 500})
    assert aa.sip_continuity(tx).set_index("investor_id")["status"].to_dict() == {"A": "Regular", "B": "At-risk"}


def test_min_variance_is_lowest_risk():
    rets = pd.DataFrame(np.random.default_rng(1).normal(0.0005, [0.01, 0.02], (500, 2)), columns=["a", "b"])
    front, w = aa.efficient_frontier(rets, points=5)
    assert w.loc[["a", "b"]].sum().round(3).tolist() == [1, 1]
    assert front["volatility_pct"].is_monotonic_increasing


def test_clean_nav_rules():
    raw = pd.DataFrame({"amfi_code": ["1"] * 4, "date": ["2024-01-04", "2024-01-01", "2024-01-01", "2024-01-08"], "nav": [-1, 10, 10, 12]})
    out = etl.clean_nav(raw)
    assert out["date"].dt.weekday.max() < 5 and len(out) == 6
    assert out["nav"].tolist() == [10] * 5 + [12] and out["is_filled"].sum() == 4


def test_clean_transactions_drops_bad_rows():
    base = dict(investor_id="I", amfi_code="1", kyc_status="verified")
    raw = pd.DataFrame([{**base, "transaction_type": t, "transaction_date": d, "amount_inr": a} for t, d, a in
                        [("sip", "2024-01-01", 100), ("SIP", "bad", 100), ("gift", "2024-01-01", 100), ("Lump Sum", "2024-01-02", 0)]])
    assert etl.clean_transactions(raw)["transaction_type"].tolist() == ["SIP"]


def test_database_loaded_with_valid_keys():
    con = sqlite3.connect(DB_PATH)
    count = lambda t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    assert (count("dim_fund"), count("fact_nav"), count("fact_transactions")) == (40, 46000, 32778)
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    con.close()


def test_scorecard_file():
    card = pd.read_csv(PROCESSED_DIR / "fund_scorecard.csv")
    assert len(card) == 40 and card["score"].between(0, 100).all()


def test_recommender():
    assert set(recommend("low")["risk_category"]) == {"Low"} and len(recommend("High")) == 3
    with pytest.raises(ValueError):
        recommend("extreme")


def test_schedule_skips_weekend():
    assert next_run(datetime(2026, 1, 2, 21)) == datetime(2026, 1, 5, 20)    # Friday night to Monday


def test_corrected_codes_are_the_intended_funds():
    log = pd.read_csv(ROOT / "data" / "raw" / "live" / "live_fetch_log.csv").set_index("amfi_code")
    assert log.loc[list(CORRECTED_SCHEMES), "name_match"].all()


def test_api():
    from app import app
    c = app.test_client()
    assert len(c.get("/funds").json) == 40
    assert len(c.get("/funds/125497/nav?limit=5").json) == 5
    assert c.get("/funds/000/nav").status_code == 404
    assert len(c.get("/recommend?risk=low").json) == 3
    assert c.get("/recommend?risk=zzz").status_code == 400
