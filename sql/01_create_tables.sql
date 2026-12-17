-- UPI Bank Reliability Scorecard: table design (star schema)
-- Written for SQLite (scripts/03_build_database.py runs it).
-- For MySQL: change BOOLEAN/REAL as you like; the rest is standard SQL.
--
-- One fact table (bank x month numbers) + two dimension tables (bank, month).
-- bank_name_map keeps every spelling NPCI used, so the cleaning is auditable.

DROP TABLE IF EXISTS fact_remitter_monthly;
DROP TABLE IF EXISTS bank_name_map;
DROP TABLE IF EXISTS dim_bank;
DROP TABLE IF EXISTS dim_month;

CREATE TABLE dim_bank (
    bank_id          INTEGER PRIMARY KEY,
    bank_name        VARCHAR(100) NOT NULL,   -- one clean spelling
    bank_type        VARCHAR(30),             -- Public sector, Private, Payments bank, Small finance,
                                              -- Regional rural, Co-operative, Foreign, Non-bank (PPI / card)
    first_month      DATE,                    -- first month seen in the top 50
    last_month       DATE,                    -- last month seen in the top 50
    months_in_top50  INTEGER,
    is_active        BOOLEAN                  -- in the top 50 in the latest month
);

CREATE TABLE bank_name_map (
    raw_name    VARCHAR(120) PRIMARY KEY,     -- spelling exactly as NPCI wrote it
    name_key    VARCHAR(120),                 -- lower-case key used for matching
    bank_name   VARCHAR(100),
    bank_type   VARCHAR(30),
    bank_id     INTEGER REFERENCES dim_bank(bank_id)
);

CREATE TABLE dim_month (
    month_date   DATE PRIMARY KEY,            -- first day of the month, e.g. 2026-11-01
    year         INTEGER,
    month_num    INTEGER,
    month_name   VARCHAR(10),                 -- 'Nov 2026'
    fiscal_year  VARCHAR(9),                  -- 'FY26-27' (April to March)
    quarter      VARCHAR(2)
);

CREATE TABLE fact_remitter_monthly (
    month_date                  DATE    REFERENCES dim_month(month_date),
    bank_id                     INTEGER REFERENCES dim_bank(bank_id),
    rank_in_month               INTEGER,
    total_volume_mn             REAL,     -- UPI payments sent, millions
    approved_pct                REAL,
    bd_pct                      REAL,     -- business declines (wrong PIN, limits): mostly customer side
    td_pct                      REAL,     -- technical declines (bank or NPCI systems): the reliability measure
    debit_reversal_mn           REAL,     -- money debited but payment failed, millions of cases
    debit_reversal_success_pct  REAL,     -- % of those returned automatically
    dr_success_suspect          BOOLEAN,  -- odd source value, see data_quality_log.csv
    udir_auto_update_pct        REAL,     -- only Aug to Oct 2026
    udir_refund_pct             REAL,     -- only Aug to Oct 2026
    failed_txn_mn               REAL,     -- total_volume_mn * td_pct / 100
    share_of_top50_pct          REAL,     -- bank volume / all top 50 volume that month
    PRIMARY KEY (bank_id, month_date)
);
