-- 10 analytical queries for bluestock_mf.db. Results: query_results.md (python scripts/run_queries.py)

-- Q1. Top 5 funds by AUM
SELECT f.scheme_name, f.fund_house, p.aum_crore
FROM fact_performance p JOIN dim_fund f USING (amfi_code)
ORDER BY p.aum_crore DESC
LIMIT 5;

-- Q2. Average NAV per month, HDFC Top 100 Direct (125497), latest 6 months
SELECT d.year_month, ROUND(AVG(n.nav), 2) AS avg_nav, COUNT(*) AS trading_days
FROM fact_nav n JOIN dim_date d ON d.date = n.date
WHERE n.amfi_code = '125497'
GROUP BY d.year_month
ORDER BY d.year_month DESC
LIMIT 6;

-- Q3. SIP inflow by year with YoY growth
WITH yearly AS (
    SELECT SUBSTR(month, 1, 4) AS year, SUM(sip_inflow_crore) AS inflow_crore
    FROM fact_sip_industry GROUP BY 1
)
SELECT year, inflow_crore,
       ROUND(100.0 * (inflow_crore / LAG(inflow_crore) OVER (ORDER BY year) - 1), 1) AS yoy_growth_pct
FROM yearly;

-- Q4. Transactions by state (amounts in Rs. crore)
SELECT state, COUNT(*) AS transactions, COUNT(DISTINCT investor_id) AS investors,
       ROUND(SUM(CASE WHEN transaction_type <> 'Redemption' THEN amount_inr END) / 1e7, 2) AS invested_crore,
       ROUND(SUM(CASE WHEN transaction_type = 'Redemption' THEN amount_inr END) / 1e7, 2) AS redeemed_crore
FROM fact_transactions
GROUP BY state
ORDER BY invested_crore DESC;

-- Q5. Funds with an expense ratio below 1%
SELECT scheme_name, sub_category, plan, expense_ratio_pct
FROM dim_fund
WHERE expense_ratio_pct < 1
ORDER BY expense_ratio_pct;

-- Q6. AUM growth and Dec 2025 share by fund house (share of these 10 houses)
SELECT fund_house,
       MAX(CASE WHEN date = '2022-03-31' THEN aum_lakh_crore END) AS aum_mar22_lakh_cr,
       MAX(CASE WHEN date = '2025-12-31' THEN aum_lakh_crore END) AS aum_dec25_lakh_cr,
       ROUND(100.0 * MAX(CASE WHEN date = '2025-12-31' THEN aum_crore END)
             / MAX(CASE WHEN date = '2022-03-31' THEN aum_crore END) - 100, 1) AS growth_pct,
       ROUND(100.0 * MAX(CASE WHEN date = '2025-12-31' THEN aum_crore END)
             / (SELECT SUM(aum_crore) FROM fact_aum WHERE date = '2025-12-31'), 1) AS share_pct
FROM fact_aum
GROUP BY fund_house
ORDER BY aum_dec25_lakh_cr DESC;

-- Q7. SIP ticket size by age group
SELECT age_group, COUNT(*) AS sip_count, ROUND(AVG(amount_inr)) AS avg_sip_inr
FROM fact_transactions
WHERE transaction_type = 'SIP'
GROUP BY age_group
ORDER BY age_group;

-- Q8. Best fund in each sub-category by 1-year NAV growth (last 252 rows)
WITH ranked AS (
    SELECT amfi_code, nav, ROW_NUMBER() OVER (PARTITION BY amfi_code ORDER BY date DESC) AS rn FROM fact_nav
), growth AS (
    SELECT amfi_code, 100.0 * (MAX(CASE WHEN rn = 1 THEN nav END) / MAX(CASE WHEN rn = 253 THEN nav END) - 1) AS ret_1yr
    FROM ranked WHERE rn IN (1, 253) GROUP BY amfi_code
), best AS (
    SELECT f.sub_category, f.scheme_name, ROUND(g.ret_1yr, 2) AS return_1yr_pct,
           RANK() OVER (PARTITION BY f.sub_category ORDER BY g.ret_1yr DESC) AS rk
    FROM growth g JOIN dim_fund f USING (amfi_code)
)
SELECT sub_category, scheme_name, return_1yr_pct FROM best WHERE rk = 1 ORDER BY return_1yr_pct DESC;

-- Q9. Net inflow by category, FY25
SELECT category, SUM(net_inflow_crore) AS net_inflow_crore,
       ROUND(100.0 * SUM(net_inflow_crore) / (SELECT SUM(net_inflow_crore) FROM fact_category_inflow), 1) AS share_pct
FROM fact_category_inflow
GROUP BY category
ORDER BY net_inflow_crore DESC;

-- Q10. Investors who redeemed more than they invested, by city tier
WITH inv AS (
    SELECT investor_id, city_tier,
           SUM(CASE WHEN transaction_type = 'Redemption' THEN -amount_inr ELSE amount_inr END) AS net_inr
    FROM fact_transactions GROUP BY investor_id, city_tier
)
SELECT city_tier, COUNT(*) AS investors, SUM(net_inr < 0) AS net_redeemers,
       ROUND(100.0 * SUM(net_inr < 0) / COUNT(*), 1) AS net_redeemer_pct
FROM inv
GROUP BY city_tier;
