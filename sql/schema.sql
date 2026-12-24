-- Bluestock MF star schema (SQLite). Units are in the column names.
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS fact_benchmark;
DROP TABLE IF EXISTS fact_category_inflow;
DROP TABLE IF EXISTS fact_folio;
DROP TABLE IF EXISTS fact_sip_industry;
DROP TABLE IF EXISTS fact_aum;
DROP TABLE IF EXISTS fact_portfolio;
DROP TABLE IF EXISTS fact_performance;
DROP TABLE IF EXISTS fact_transactions;
DROP TABLE IF EXISTS fact_nav;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_fund;

CREATE TABLE dim_fund (
    amfi_code           TEXT PRIMARY KEY,
    fund_house          TEXT NOT NULL,
    scheme_name         TEXT NOT NULL,
    category            TEXT NOT NULL,
    sub_category        TEXT NOT NULL,
    plan                TEXT NOT NULL CHECK (plan IN ('Regular', 'Direct')),
    launch_date         DATE,
    benchmark           TEXT,
    expense_ratio_pct   REAL CHECK (expense_ratio_pct BETWEEN 0.1 AND 2.5),
    exit_load_pct       REAL,
    min_sip_amount      INTEGER,
    min_lumpsum_amount  INTEGER,
    fund_manager        TEXT,
    risk_category       TEXT,
    sebi_category_code  TEXT
);

CREATE TABLE dim_date (
    date_id     INTEGER PRIMARY KEY,      -- yyyymmdd
    date        DATE NOT NULL UNIQUE,
    year        INTEGER NOT NULL,
    quarter     INTEGER NOT NULL,
    month       INTEGER NOT NULL,
    month_name  TEXT NOT NULL,
    year_month  TEXT NOT NULL,
    month_start DATE NOT NULL,
    fiscal_year TEXT NOT NULL,            -- Indian FY, April to March
    is_weekday  INTEGER NOT NULL
);

CREATE TABLE fact_nav (
    amfi_code        TEXT NOT NULL REFERENCES dim_fund (amfi_code),
    date             DATE NOT NULL REFERENCES dim_date (date),
    nav              REAL NOT NULL CHECK (nav > 0),
    daily_return_pct REAL,
    is_filled        INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (amfi_code, date)
);

CREATE TABLE fact_transactions (
    tx_id              INTEGER PRIMARY KEY,
    investor_id        TEXT NOT NULL,
    date               DATE NOT NULL REFERENCES dim_date (date),
    amfi_code          TEXT NOT NULL REFERENCES dim_fund (amfi_code),
    transaction_type   TEXT NOT NULL CHECK (transaction_type IN ('SIP', 'Lumpsum', 'Redemption')),
    amount_inr         INTEGER NOT NULL CHECK (amount_inr > 0),
    state              TEXT,
    city               TEXT,
    city_tier          TEXT CHECK (city_tier IN ('T30', 'B30')),
    age_group          TEXT,
    gender             TEXT,
    annual_income_lakh REAL,
    payment_mode       TEXT,
    kyc_status         TEXT CHECK (kyc_status IN ('Verified', 'Pending'))
);

-- Metrics as published in 07_scheme_performance.csv. Metrics computed from NAV are in data/processed/.
CREATE TABLE fact_performance (
    amfi_code            TEXT PRIMARY KEY REFERENCES dim_fund (amfi_code),
    as_of_date           DATE NOT NULL,
    return_1yr_pct       REAL,
    return_3yr_pct       REAL,
    return_5yr_pct       REAL,
    benchmark_3yr_pct    REAL,
    alpha                REAL,
    beta                 REAL,
    sharpe_ratio         REAL,
    sortino_ratio        REAL,
    std_dev_ann_pct      REAL,
    max_drawdown_pct     REAL CHECK (max_drawdown_pct <= 0),
    aum_crore            REAL,
    expense_ratio_pct    REAL,
    morningstar_rating   INTEGER CHECK (morningstar_rating BETWEEN 1 AND 5),
    risk_grade           TEXT,
    negative_sharpe_flag INTEGER NOT NULL
);

CREATE TABLE fact_portfolio (
    amfi_code         TEXT NOT NULL REFERENCES dim_fund (amfi_code),
    stock_symbol      TEXT NOT NULL,
    stock_name        TEXT,
    sector            TEXT,
    weight_pct        REAL,
    market_value_cr   REAL,
    current_price_inr REAL,
    portfolio_date    DATE,
    PRIMARY KEY (amfi_code, stock_symbol)
);

CREATE TABLE fact_aum (
    fund_house     TEXT NOT NULL,
    date           DATE NOT NULL,
    aum_lakh_crore REAL,
    aum_crore      REAL,
    num_schemes    INTEGER,
    PRIMARY KEY (fund_house, date)
);

CREATE TABLE fact_sip_industry (
    month                     TEXT PRIMARY KEY,
    sip_inflow_crore          REAL,
    active_sip_accounts_crore REAL,
    new_sip_accounts_lakh     REAL,
    sip_aum_lakh_crore        REAL,
    yoy_growth_pct            REAL,
    is_new_accounts_outlier   INTEGER NOT NULL
);

CREATE TABLE fact_category_inflow (
    month            TEXT NOT NULL,
    category         TEXT NOT NULL,
    net_inflow_crore REAL,
    PRIMARY KEY (month, category)
);

CREATE TABLE fact_folio (
    month                TEXT PRIMARY KEY,
    total_folios_crore   REAL,
    equity_folios_crore  REAL,
    debt_folios_crore    REAL,
    hybrid_folios_crore  REAL,
    others_folios_crore  REAL
);

CREATE TABLE fact_benchmark (
    index_name       TEXT NOT NULL,
    date             DATE NOT NULL REFERENCES dim_date (date),
    close_value      REAL NOT NULL CHECK (close_value > 0),
    daily_return_pct REAL,
    PRIMARY KEY (index_name, date)
);

CREATE INDEX idx_nav_date       ON fact_nav (date);
CREATE INDEX idx_tx_fund_date   ON fact_transactions (amfi_code, date);
CREATE INDEX idx_tx_investor    ON fact_transactions (investor_id);
CREATE INDEX idx_tx_state       ON fact_transactions (state);
