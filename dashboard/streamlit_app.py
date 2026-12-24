"""Bonus: Streamlit version of the dashboard.

Run:  streamlit run dashboard/streamlit_app.py
"""
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from config import PROCESSED_DIR as P  # noqa: E402
from recommender import RISK_MAP, recommend  # noqa: E402

st.set_page_config(page_title="Mutual Fund Analytics", layout="wide")
MAUVE = "#a05cab"
px.defaults.color_discrete_sequence = [MAUVE, "#dd6b4f", "#1f9e93", "#c9901f"]


@st.cache_data
def read(name: str) -> pd.DataFrame:
    """Read a processed CSV, parsing any date column."""
    df = pd.read_csv(P / name, dtype={"amfi_code": str})
    if "date" in df:
        df["date"] = pd.to_datetime(df["date"])
    return df


st.title("Mutual Fund Analytics")
overview, performance, investors, trends, pick = st.tabs(["Industry", "Performance", "Investors", "SIP trends", "Recommender"])

with overview:
    for col, (label, value) in zip(st.columns(4), [("Industry AUM", "Rs. 81 lakh Cr"), ("Monthly SIP inflow", "Rs. 31,002 Cr"), ("Folios", "26.12 Cr"), ("Schemes", "1,908")]):
        col.metric(label, value)
    aum = read("clean_aum.csv")
    houses = st.multiselect("Fund house", sorted(aum["fund_house"].unique()))
    year = st.selectbox("Year", sorted(aum["date"].dt.year.unique(), reverse=True))
    if houses:
        aum = aum[aum["fund_house"].isin(houses)]
    left, right = st.columns(2)
    left.plotly_chart(px.line(aum.groupby("date", as_index=False)["aum_lakh_crore"].sum(), x="date", y="aum_lakh_crore", markers=True, title="AUM of the selected houses (Rs. lakh crore)"))
    in_year = aum[aum["date"].dt.year == year]
    latest = in_year[in_year["date"] == in_year["date"].max()].sort_values("aum_lakh_crore")
    right.plotly_chart(px.bar(latest, x="aum_lakh_crore", y="fund_house", orientation="h", title=f"AUM by fund house, {latest['date'].max():%b %Y}", color_discrete_sequence=[MAUVE]))

with performance:
    card = read("fund_scorecard.csv")
    a, b, c = st.columns(3)
    f1 = a.multiselect("Fund house", sorted(card["fund_house"].unique()), key="perf_house")
    f2 = b.multiselect("Category", sorted(card["sub_category"].unique()))
    f3 = c.multiselect("Plan", ["Regular", "Direct"])
    for column, chosen in (("fund_house", f1), ("sub_category", f2), ("plan", f3)):
        if chosen:
            card = card[card[column].isin(chosen)]
    if card.empty:
        st.info("No fund matches these filters.")
    else:
        st.plotly_chart(px.scatter(card, x="cagr_3yr_pct", y="volatility_pct", size="aum_crore", color="category", hover_name="scheme_name", title="Return against risk"))
        st.dataframe(card[["rank", "scheme_name", "sub_category", "score", "cagr_3yr_pct", "volatility_pct", "sharpe", "sortino", "max_drawdown_pct", "expense_ratio_pct"]], hide_index=True)
        name = st.selectbox("NAV history", card["scheme_name"])
        nav = read("clean_nav.csv")
        st.plotly_chart(px.line(nav[nav["amfi_code"] == card.loc[card["scheme_name"] == name, "amfi_code"].iloc[0]], x="date", y="nav", title=name))

with investors:
    tx = read("clean_transactions.csv")
    for col, (label, column) in zip(st.columns(3), [("State", "state"), ("Age group", "age_group"), ("City tier", "city_tier")]):
        chosen = col.multiselect(label, sorted(tx[column].unique()))
        if chosen:
            tx = tx[tx[column].isin(chosen)]
    left, right = st.columns(2)
    left.plotly_chart(px.bar(tx.groupby("state", as_index=False)["amount_inr"].sum().sort_values("amount_inr", ascending=False), x="state", y="amount_inr", title="Amount by state (Rs.)", color_discrete_sequence=[MAUVE]))
    right.plotly_chart(px.pie(tx, names="transaction_type", values="amount_inr", hole=0.6, title="Transaction split by amount"))
    left.plotly_chart(px.bar(tx[tx["transaction_type"] == "SIP"].groupby("age_group", as_index=False)["amount_inr"].mean(), x="age_group", y="amount_inr", title="Average SIP by age (Rs.)", color_discrete_sequence=[MAUVE]))
    right.plotly_chart(px.line(tx.groupby(tx["date"].dt.to_period("M").dt.to_timestamp()).size().rename("transactions").reset_index(), x="date", y="transactions", title="Monthly transactions"))

with trends:
    sip, cat = read("clean_sip.csv"), read("clean_category_inflows.csv")
    y1, y2 = st.columns(2)
    years = y1.multiselect("Year", sorted(sip["month"].str[:4].unique()))
    cats = y2.multiselect("Category", sorted(cat["category"].unique()), key="cats")
    if years:
        sip = sip[sip["month"].str[:4].isin(years)]
    if cats:
        cat = cat[cat["category"].isin(cats)]
    st.plotly_chart(px.bar(sip, x="month", y="sip_inflow_crore", title="SIP inflow (Rs. crore)", color_discrete_sequence=[MAUVE]))
    st.plotly_chart(px.imshow(cat.pivot(index="category", columns="month", values="net_inflow_crore"), color_continuous_scale=["#fbeef6", "#d3a3d3", "#a05cab", "#4f2358"], zmin=0, zmax=10000, text_auto=",.0f", aspect="auto", title="Category inflows, FY25 (Rs. crore, colour capped at 10,000)"))

with pick:
    st.dataframe(recommend(st.radio("Risk appetite", list(RISK_MAP), index=1, horizontal=True)), hide_index=True)

st.caption("Educational project. NAV and transaction data are partly simulated. Not investment advice.")
