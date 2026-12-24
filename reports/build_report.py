"""Build reports/Final_Report.pdf from the processed CSVs and saved figures (ReportLab)."""
import sys
from pathlib import Path

import pandas as pd
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, ListFlowable, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from config import FIG_DIR, PROCESSED_DIR as P, REPORTS_DIR  # noqa: E402

PLUM, MAUVE, MUTED, LINE = (colors.HexColor(c) for c in ("#5a2a5e", "#a05cab", "#75667a", "#e8d8e5"))
W = A4[0] - 4 * cm
BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=10, leading=14.5, spaceAfter=7, alignment=TA_LEFT, textColor=colors.HexColor("#2e2233"))
H1 = ParagraphStyle("h1", parent=BODY, fontName="Helvetica-Bold", fontSize=18, leading=22, spaceAfter=10, textColor=PLUM)
H2 = ParagraphStyle("h2", parent=BODY, fontName="Helvetica-Bold", fontSize=12, leading=15, spaceBefore=8, spaceAfter=5, textColor=PLUM)
CAP = ParagraphStyle("cap", parent=BODY, fontSize=8.5, leading=11, textColor=MUTED, spaceAfter=10)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8.5, leading=11, spaceAfter=0)
HEAD = ParagraphStyle("head", parent=CELL, fontName="Helvetica-Bold", textColor=colors.white)
NOTE = ParagraphStyle("note", parent=BODY, backColor=colors.HexColor("#fbeef6"), borderPadding=8, spaceBefore=8, spaceAfter=14)


class Doc(BaseDocTemplate):
    """Document with a cover, page footers and a table of contents fed by H1 headings."""

    def __init__(self, path: Path):
        super().__init__(str(path), pagesize=A4, title="Mutual Fund Analytics Platform: Final Report", author="Tejaswini Jaiswal")
        frame = Frame(2 * cm, 2 * cm, W, A4[1] - 4 * cm, id="f", leftPadding=0, rightPadding=0)
        self.addPageTemplates([PageTemplate("cover", [frame], onPage=self.cover), PageTemplate("main", [frame], onPage=self.footer)])

    @staticmethod
    def cover(c, _):
        c.setFillColor(colors.HexColor("#f3dcec"))
        c.rect(0, 0, *A4, stroke=0, fill=1)
        c.setFillColor(PLUM)
        c.setFont("Helvetica-Bold", 32)
        c.drawString(2 * cm, 19 * cm, "Mutual Fund")
        c.drawString(2 * cm, 17.6 * cm, "Analytics Platform")
        c.setFont("Helvetica", 14)
        c.drawString(2 * cm, 16.2 * cm, "Final capstone report")
        c.setFont("Helvetica", 11)
        for i, line in enumerate(["Prepared by Tejaswini Jaiswal, Data Analyst Intern", "Bluestock Fintech", "December 2026"]):
            c.drawString(2 * cm, 5 * cm - i * 0.6 * cm, line)

    @staticmethod
    def footer(c, doc):
        c.setFont("Helvetica", 8)
        c.setFillColor(MUTED)
        c.drawString(2 * cm, 1.2 * cm, "Mutual Fund Analytics Platform | Final report | Tejaswini Jaiswal")
        c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, str(doc.page))

    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name == "h1" and f.getPlainText() != "Contents":
            key = f"s{self.page}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(f.getPlainText(), key, 0)
            self.notify("TOCEntry", (0, f.getPlainText(), self.page, key))


def p(text, style=BODY):
    return Paragraph(text, style)


def bullets(items):
    return ListFlowable([p(i) for i in items], bulletType="bullet", bulletFontSize=7, bulletOffsetY=-3, leftIndent=14)


def fig(path, caption, width=W, max_h=9.2 * cm):
    w, h = PILImage.open(path).size
    scale = min(width / w, max_h / h)
    return KeepTogether([Image(str(path), w * scale, h * scale), Spacer(1, 3), p(caption, CAP)])


def table(rows, widths, right_from=1):
    data = [[p(str(c), HEAD) for c in rows[0]]] + [[p(str(c), CELL) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=[w * W for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), PLUM), ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return KeepTogether([t, Spacer(1, 10)])


def short(s):
    return s.replace(" - Growth", "").replace(" Plan", "").replace(" Fund", "").replace(" - ", " ")


def story():
    card = pd.read_csv(P / "fund_scorecard.csv")
    rec = pd.read_csv(P / "metric_reconciliation.csv")
    var = pd.read_csv(P / "var_cvar_report.csv")
    coh = pd.read_csv(P / "cohort_analysis.csv")
    cont = pd.read_csv(P / "sip_continuity.csv")
    hhi = pd.read_csv(P / "sector_hhi.csv")
    mc = pd.read_csv(P / "monte_carlo_bands.csv").iloc[-1]
    port = pd.read_csv(P / "portfolio_weights.csv", index_col=0)
    real = pd.read_csv(P / "real_nav_check.csv")
    risk = (cont["status"] == "At-risk").mean()
    f = lambda n: FIG_DIR / f"{n}.png"
    shots = ROOT / "dashboard" / "screenshots"
    top = card.iloc[0]
    toc = TableOfContents()
    toc.levelStyles = [ParagraphStyle("toc", parent=BODY, fontSize=11, leading=20)]

    s = [NextPageTemplate("main"), PageBreak(), p("Contents", H1), toc, PageBreak()]

    s += [p("1. Executive summary", H1),
          p("This project turns ten mutual fund datasets into a working analytics platform: an automated ETL pipeline, a SQLite star schema, five analysis notebooks, a fund scorecard and a four-page interactive dashboard. It covers 40 schemes from 10 fund houses, 46,000 NAV records and 32,778 investor transactions."),
          p("What the industry data shows", H2),
          bullets(["Assets at the 10 fund houses <b>doubled</b>, from Rs. 30.2 lakh crore in March 2022 to Rs. 62.7 lakh crore in December 2025. SBI leads with Rs. 12.5 lakh crore.",
                   "Monthly SIP inflow grew <b>2.7 times</b> in four years to Rs. 31,002 crore. Yearly growth slowed from 46% in 2024 to 24% in 2025.",
                   "Folios almost doubled, from 13.26 to 26.12 crore. Equity held steady at 70% of them."]),
          p("What the fund analysis shows", H2),
          bullets([f"<b>{short(top.scheme_name)}</b> tops the scorecard with {top.score} out of 100 and a Sharpe ratio of {top.sharpe:.2f}.",
                   f"All six small cap funds have the highest one-day Value at Risk, up to {-var['var_95_pct'].min():.1f}%.",
                   f"{(hhi['hhi'] > 2500).sum()} of {len(hhi)} equity funds are highly concentrated by sector."]),
          p("<b>The most important caveat.</b> The supplied NAV histories are simulated, and each fund was simulated separately. Fund returns have almost no correlation with each other or with NIFTY 100, so beta is close to zero for every scheme. The methods are correct and tested, but the fund rankings must not be used for investment decisions. Section 6 gives the evidence, including a comparison with real NAVs.", NOTE),
          PageBreak()]

    s += [p("2. Business problem and objectives", H1),
          p("Investors and advisers struggle to compare funds because the data sits in separate places and formats, and because risk-adjusted measures take effort to compute. The brief names five problems. The table shows how each one is addressed."),
          table([["Problem", "What was built"],
                 ["Fragmented data", "One ETL script loads 10 sources into a single SQLite database with 11 tables"],
                 ["Funds hard to compare", "Return, Sharpe, Sortino, alpha, beta and drawdown for all 40 schemes, combined in a 0 to 100 scorecard"],
                 ["No benchmark tracking", "Tracking error and information ratio against NIFTY 100, plus a selectable benchmark in the dashboard"],
                 ["Unclear investor behaviour", "Analysis by state, city tier, age and joining year, with a SIP continuity flag"],
                 ["Slow static reports", "A four-page interactive dashboard and an automated weekly HTML summary"]], [0.3, 0.7]),
          p("Objectives and status", H2),
          table([["Objective", "Status", "Where"],
                 ["O1 ETL pipeline", "Done", "scripts/etl_pipeline.py"], ["O2 SQL schema", "Done", "sql/schema.sql"],
                 ["O3 EDA on NAV and AUM", "Done", "notebooks/03_eda_analysis.ipynb"], ["O4 Performance and risk metrics", "Done", "notebooks/04_performance_analytics.ipynb"],
                 ["O5 Interactive dashboard", "Done", "dashboard/"], ["O6 Investor patterns", "Done", "notebooks 03 and 05"],
                 ["O7 Funds against benchmarks", "Done, limited by the data (section 6)", "data/processed/alpha_beta.csv"], ["O8 Report and slides", "Done", "reports/"]], [0.36, 0.3, 0.34]),
          PageBreak()]

    s += [p("3. Data", H1),
          p("Ten CSV files were supplied. According to the brief, AUM, SIP and folio figures come from AMFI publications, NAVs are anchored to real values and simulated forward, and investor transactions are synthetic."),
          table([["Dataset", "Rows", "Content", "Nature"],
                 ["Fund master", "40", "Scheme, house, category, expense, risk", "Reference"], ["NAV history", "46,000", "Daily NAV, 3 Jan 2022 to 29 May 2026", "Simulated from anchors"],
                 ["AUM by fund house", "90", "10 houses, 9 dates, 2022 to 2025", "Published"], ["SIP inflows", "48", "Monthly inflow, accounts, SIP AUM", "Published"],
                 ["Category inflows", "144", "12 categories, FY25", "Not stated"], ["Folio count", "21", "Total and by type", "Published"],
                 ["Scheme performance", "40", "Supplied returns and ratios", "Does not match NAVs"], ["Transactions", "32,778", "5,000 investors, Jan 2024 to May 2025", "Synthetic"],
                 ["Portfolio holdings", "322", "Top stocks of 34 equity schemes", "Not stated"], ["Benchmark indices", "8,050", "7 indices, daily", "Behaves as simulated"]], [0.23, 0.11, 0.41, 0.25]),
          p("Data quality results", H2),
          bullets(["No duplicate rows, no unknown AMFI codes and no non-positive NAVs or amounts.", "The only blanks are the 12 year-on-year growth values for 2022, which have no prior year.",
                   "<b>One outlier:</b> new SIP accounts show 46.0 lakh in April 2025 against a normal range of 8 to 10 lakh. It is kept and flagged as a suspected data error.",
                   "Six debt schemes have no holdings, as expected for an equity holdings file.",
                   "<b>Wrong scheme codes:</b> five of the six AMFI codes named in the brief belong to other schemes on mfapi.in (section 6).",
                   "There is no industry-wide AUM series. The dashboard line therefore shows the 10 fund houses, and the Rs. 81 lakh crore industry figure is quoted from the brief."]),
          PageBreak()]

    s += [p("4. ETL pipeline and database", H1),
          p("One command, <font face='Courier'>python run_pipeline.py</font>, rebuilds everything from the raw files in about ten seconds."),
          table([["Stage", "What happens"],
                 ["Extract", "Load the 10 CSVs, with a clear error if any is missing. A separate script fetches live NAVs from mfapi.in with retries and can run every weekday at 8 PM."],
                 ["Transform", "Parse dates, remove duplicates, reject non-positive values, forward-fill market holidays, standardise transaction types, check expense ratios (0.1% to 2.5%), recompute SIP growth and validate every AMFI code."],
                 ["Load", "Create the tables from schema.sql with keys and check rules, load them, and confirm that row counts match."],
                 ["Analyse", "Compute metrics and advanced analytics, and write them as CSV files."], ["Visualise", "Feed the notebooks, the Power BI dashboard and the web dashboard."]], [0.16, 0.84]),
          p("Design decisions", H2),
          bullets(["<b>Holidays are filled on weekdays only.</b> Filling weekends would add days with zero return and understate annual volatility.",
                   "<b>Outliers are flagged, not changed,</b> so the source data stays traceable.",
                   "<b>All paths come from the project folder,</b> so the code runs on any computer."]),
          p("Star schema", H2),
          table([["Table", "Rows", "Key"], ["dim_fund", "40", "amfi_code"], ["dim_date", "1,612", "date_id"], ["fact_nav", "46,000", "amfi_code + date"], ["fact_transactions", "32,778", "tx_id"],
                 ["fact_performance", "40", "amfi_code"], ["fact_portfolio", "322", "amfi_code + stock_symbol"], ["fact_aum", "90", "fund_house + date"], ["fact_sip_industry", "48", "month"],
                 ["fact_category_inflow", "144", "month + category"], ["fact_folio", "21", "month"], ["fact_benchmark", "8,050", "index_name + date"]], [0.4, 0.2, 0.4]),
          p("The database passes SQLite's integrity and foreign key checks. Ten analytical queries and their results are in the sql folder."), PageBreak()]

    s += [p("5. Exploratory analysis", H1), p("Industry growth", H2),
          fig(f("03_aum_by_fund_house"), "Figure 1. AUM by fund house at the last reported date of each year."),
          p("SBI, ICICI Prudential and HDFC together hold 52% of the group's assets. Nippon India gained the most share since March 2022 (+2.2 points), while Axis lost the most (-2.7 points)."),
          fig(f("05_sip_inflow"), "Figure 2. Monthly SIP inflow.", max_h=7.4 * cm),
          p("SIP inflow rose 2.7 times while active accounts rose 1.9 times, so the average contribution per account also increased."), PageBreak(),
          p("Where the money went", H2),
          fig(f("07_category_heatmap"), "Figure 3. Net inflow by category in FY25, in Rs. crore."),
          p("Liquid funds took 48% of net inflow in FY25. They mostly hold short-term cash, so this is not a sign of investor preference for growth. Among the other categories, Sectoral/Thematic led with Rs. 1.04 lakh crore."),
          fig(f("08_folio_growth"), "Figure 4. Folios by fund type.", max_h=7.4 * cm), PageBreak(),
          p("Investor behaviour", H2),
          fig(f("10_sip_by_age"), "Figure 5. SIP amount by age group, on a log scale.", max_h=7.2 * cm),
          p("Age has almost no link with SIP size: the average runs only from Rs. 10,886 to Rs. 11,575. Ages 26 to 35 are the largest group, with 41% of investors."),
          fig(f("11_geography"), "Figure 6. SIP amount by state, and money invested by city tier.", max_h=7.4 * cm),
          p("States contribute almost equally, and T30 cities provide 66% of money invested. Redemptions equal 55% of money invested. The even spread reflects how the sample was generated."), PageBreak(),
          p("Fund behaviour", H2),
          fig(f("01_nav_trends"), "Figure 7. Growth of all 40 schemes since 3 January 2022.", max_h=7.6 * cm),
          p("The median equity scheme returned 18.0% in 2023 and 7.7% in 2024. The data begins in 2022, so the COVID recovery mentioned in the brief cannot be shown."),
          fig(f("15_sector_allocation"), "Figure 8. Average sector weights across 34 equity portfolios.", max_h=8 * cm),
          p("Banking (19%), IT (13%) and Pharma (12%) are the largest sectors. Bharti Airtel is the most widely held stock, in 15 of 34 schemes."), PageBreak()]

    s += [p("6. Performance analysis", H1),
          table([["Metric", "Definition used"], ["CAGR", "(end NAV / start NAV)^(252 / trading days) - 1"], ["Sharpe", "(mean daily return - 6.5% / 252) / standard deviation x sqrt(252)"],
                 ["Sortino", "Same numerator, standard deviation of negative days only"], ["Alpha and beta", "Regression on NIFTY 100 daily returns; alpha is the intercept x 252"], ["Maximum drawdown", "Largest fall from a previous peak"]], [0.25, 0.75]),
          p("Fund scorecard", H2),
          p("Score = 30% three-year return + 25% Sharpe + 20% alpha + 15% expense ratio + 10% drawdown. Each part is a percentile rank among the 40 schemes."),
          table([["Rank", "Scheme", "Score", "3Y CAGR", "Sharpe", "Max drawdown", "Expense"]] + [[r["rank"], short(r.scheme_name), r.score, f"{r.cagr_3yr_pct:.1f}%", f"{r.sharpe:.2f}", f"{r.max_drawdown_pct:.1f}%", f"{r.expense_ratio_pct:.2f}%"] for _, r in card.head(10).iterrows()],
                [0.08, 0.38, 0.1, 0.12, 0.1, 0.12, 0.1]),
          p("Five-year CAGR is not reported because the history covers 1,150 trading rows and five years needs 1,260."),
          PageBreak(),
          fig(f("18_sharpe_sortino"), "Figure 9. Sharpe and Sortino ratios for all schemes.", max_h=12 * cm),
          p(f"{(card['sharpe'] > 1).sum()} schemes have a Sharpe ratio above 1 and {(card['sharpe'] < 0).sum()} fall below zero. Most debt funds are in the second group because they returned less than the 6.5% risk-free rate."),
          fig(f("benchmark_chart"), "Figure 10. Top five funds against NIFTY 50 and NIFTY 100 over three years.", max_h=8 * cm), PageBreak(),
          p("How far can these results be trusted?", H2),
          p("Four checks show that each NAV series was simulated on its own, without a link to the market or to other funds."),
          bullets(["<b>No correlation.</b> Among ten sampled funds the largest correlation is 0.07. Real equity funds that hold similar stocks move closely together.",
                   f"<b>Beta is zero.</b> It runs from {card['beta'].min():.2f} to {card['beta'].max():.2f}, when equity funds normally sit near 1. NIFTY 100 explains at most {card['r_squared'].max() * 100:.1f}% of any fund's daily movement.",
                   "<b>Regular plans beat Direct plans</b> in 4 of 7 pairs. Both hold the same portfolio and Direct costs less, so this cannot happen in reality.",
                   "<b>Supplied ratios do not match the NAVs.</b> The table below compares them."]),
          table([["Metric", "Computed median", "Supplied median", "Correlation"]] + [[r.metric, f"{r.computed_median:.2f}", f"{r.supplied_median:.2f}", f"{r.correlation:.2f}"] for r in rec.itertuples()], [0.34, 0.22, 0.22, 0.22]),
          p("Volatility agrees almost exactly, which confirms that the return calculation is right. The regression code was also tested on data with a known beta and recovered it. With beta near zero, alpha is simply the fund's average return, so it should not be read as manager skill."),
          PageBreak(),
          p("Check against real NAVs", H2),
          p("The live fetch script downloaded the real history of six large cap funds from mfapi.in. The table compares it with the supplied series of the same funds over the same dates."),
          table([["Fund", "Real CAGR", "Supplied CAGR", "Real average correlation", "Supplied average correlation"]] + [[r.fund, f"{r.real_cagr_pct:.1f}%", f"{r.supplied_cagr_pct:.1f}%", f"{r.real_avg_correlation:.2f}", f"{abs(r.supplied_avg_correlation):.2f}"] for r in real.itertuples()], [0.28, 0.15, 0.17, 0.2, 0.2]),
          p("Real funds move almost in step, with every pair correlated at 0.95 or more. The supplied series are unrelated, and all six grew faster than the real funds."),
          p("<b>The scheme codes also need correcting.</b> Five of the six AMFI codes in the brief belong to other schemes on mfapi.in. Code 125497, for example, is SBI Small Cap and not HDFC Top 100. Corrected codes are in scripts/config.py, and both sets of downloads are in data/raw/live."),
          fig(f("14_correlation"), "Figure 11. Correlation of daily returns in the supplied data.", max_h=10.5 * cm), PageBreak()]

    s += [p("7. Advanced analytics", H1), p("Value at Risk", H2),
          fig(f("21_var_cvar"), "Figure 12. One-day VaR and CVaR at 95% confidence.", max_h=10.6 * cm),
          p(f"Small cap funds carry the most tail risk. {short(var.iloc[0].scheme_name)} loses {-var.iloc[0].var_95_pct:.1f}% or more on one day in twenty, and {-var.iloc[0].cvar_95_pct:.1f}% on average on those days. Liquid funds barely move."),
          fig(f("rolling_sharpe_chart"), "Figure 13. Rolling 90-day Sharpe ratio of the top five equity funds.", max_h=9 * cm), PageBreak(),
          p("Investor cohorts and SIP continuity", H2),
          table([["First year", "Investors", "Average SIP", "Total invested", "Top category"]] + [[r.cohort, f"{r.investors:,}", f"Rs. {r.avg_sip_inr:,.0f}", f"Rs. {r.total_invested_cr:.1f} crore", r.top_category] for r in coh.itertuples()], [0.18, 0.18, 0.22, 0.24, 0.18]),
          p("The 2025 group is small and has had under five months to invest, so its totals are not comparable. Its average SIP is higher than the 2024 group's."),
          p(f"Of {len(cont):,} investors with six or more SIPs, {risk:.0%} average more than 35 days between instalments and are flagged at-risk. A rule that flags nearly everyone cannot guide action. The cause is that synthetic SIP dates are random and not monthly."),
          p("Sector concentration", H2),
          fig(f("23_sector_hhi"), "Figure 14. Sector concentration by fund. Coral marks an HHI above 2,500.", max_h=10.5 * cm),
          p(f"{short(hhi.iloc[0].scheme_name)} is the most concentrated, with {hhi.iloc[0].top_sector_pct:.0f}% in {hhi.iloc[0].top_sector}."), PageBreak(),
          p("Projection and portfolio mix (bonus)", H2),
          fig(f("24_monte_carlo"), "Figure 15. Monte Carlo projection from 2,000 paths.", max_h=7.2 * cm),
          p(f"The 90% range after five years is Rs. {mc.p5:,.0f} to Rs. {mc.p95:,.0f}, with a median of Rs. {mc.p50:,.0f}. The model assumes that past growth of about 30% a year continues, which is not realistic."),
          fig(f("25_efficient_frontier"), "Figure 16. Efficient frontier of the top five equity funds.", max_h=7.2 * cm),
          p(f"The best mix cuts volatility to {port.loc['volatility', 'Max Sharpe'] * 100:.1f}%, about half that of any single fund. This overstates the benefit, because real equity funds are strongly correlated."),
          p("Fund recommender", H2),
          p("The recommender takes a Low, Moderate or High risk appetite and returns the three matching funds with the best Sharpe ratio."), PageBreak()]

    s += [p("8. Dashboard", H1),
          p("The dashboard has four pages, each with at least two slicers. It is delivered as a Power BI file (dashboard/bluestock_mf_dashboard.pbix) and as a web page that opens in any browser. The screenshots below are from the web version."),
          fig(shots / "1_industry_overview.png", "Page 1. Industry overview: headline figures, AUM trend and AUM by fund house.", max_h=9.4 * cm),
          fig(shots / "2_fund_performance.png", "Page 2. Fund performance: risk against return, fund against benchmark, sortable scorecard.", max_h=9.4 * cm), PageBreak(),
          fig(shots / "3_investor_analytics.png", "Page 3. Investor analytics: state, transaction type, age group and monthly volume.", max_h=10.6 * cm),
          fig(shots / "4_sip_market_trends.png", "Page 4. SIP and market trends: SIP inflow with NIFTY 50, top categories and the inflow heatmap.", max_h=10.6 * cm), PageBreak()]

    s += [p("9. Recommendations", H1),
          bullets(["<b>Load real NAV history before using any fund ranking.</b> Correct the AMFI codes of all 40 schemes first, then extend the fetch script to them and save the result in the format of 02_nav_history.csv. The pipeline can then rebuild every metric.",
                   "<b>Prepare for slower SIP growth.</b> Growth fell from 46% to 24%. Raising the average instalment, for example with step-up SIPs, matters more as new accounts become harder to win.",
                   "<b>Show risk next to return.</b> Small cap funds can rank well on return and still have the worst daily losses. VaR and drawdown belong on every fund page.",
                   "<b>Add a sector concentration warning</b> for funds with an HHI above 2,500.",
                   "<b>Redefine the at-risk SIP rule.</b> Compare each investor's latest gap with their own normal gap, and test it on real SIP dates.",
                   "<b>Do not target SIP campaigns by age alone.</b> Nothing in this sample supports it."]),
          Spacer(1, 10), p("10. Limitations", H1),
          bullets(["NAVs and benchmark indices are simulated and independent, so alpha, beta, tracking error and diversification results do not describe real funds.",
                   "Transactions are synthetic. Investor findings demonstrate the method only.",
                   "NAV history covers 4.4 years, too short for five-year returns.",
                   "The data has about 261 weekday rows a year, while the brief's formulas use 252. Annualised figures are therefore slightly low.",
                   "The benchmarks supplied are treated as price series. A real comparison should use total return indices.",
                   "Three-year returns, Sharpe and alpha overlap, so the scorecard rewards strong past returns more than its weights suggest."]),
          Spacer(1, 8), p("This report is for educational purposes and is not investment advice. Mutual fund investments are subject to market risks.", CAP)]
    return s


if __name__ == "__main__":
    out = REPORTS_DIR / "Final_Report.pdf"
    Doc(out).multiBuild(story())
    print("Saved", out)
