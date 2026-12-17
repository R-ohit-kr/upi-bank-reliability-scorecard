-- UPI Bank Reliability Scorecard: analysis views
-- Each view answers one business question from the plan. Runs in SQLite 3.25+
-- (window functions). Same SQL works in MySQL 8 with tiny changes (date functions).

-- 1. v_bank_month: one readable row per bank per month (joins the star schema).
--    Q1 "Who sends the most UPI payments and how is their share changing?"
DROP VIEW IF EXISTS v_bank_month;
CREATE VIEW v_bank_month AS
SELECT
    f.month_date,
    m.month_name,
    b.bank_id,
    b.bank_name,
    b.bank_type,
    f.rank_in_month,
    f.total_volume_mn,
    f.td_pct,
    f.bd_pct,
    f.failed_txn_mn,
    f.debit_reversal_success_pct,
    f.dr_success_suspect,
    -- share of the top 50 recomputed with a window function (should match share_of_top50_pct)
    ROUND(100.0 * f.total_volume_mn / SUM(f.total_volume_mn) OVER (PARTITION BY f.month_date), 3)
        AS share_of_top50_pct
FROM fact_remitter_monthly f
JOIN dim_bank  b ON b.bank_id = f.bank_id
JOIN dim_month m ON m.month_date = f.month_date;


-- 2. v_growth: month-on-month and year-on-year volume growth per bank, using LAG().
--    Q3 "Does fast growth hurt reliability?" starts here.
DROP VIEW IF EXISTS v_growth;
CREATE VIEW v_growth AS
WITH lagged AS (
    SELECT
        bank_id, bank_name, month_date, total_volume_mn, td_pct,
        LAG(total_volume_mn, 1)  OVER w AS volume_prev_month,
        LAG(total_volume_mn, 12) OVER w AS volume_same_month_last_year,
        LAG(month_date, 12)      OVER w AS month_12_rows_back
    FROM v_bank_month
    WINDOW w AS (PARTITION BY bank_id ORDER BY month_date)
)
SELECT
    bank_id, bank_name, month_date, total_volume_mn, td_pct,
    ROUND(100.0 * (total_volume_mn / volume_prev_month - 1), 2) AS mom_growth_pct,
    -- only call it YoY growth if the row 12 back really is 12 months earlier
    CASE WHEN month_12_rows_back = DATE(month_date, '-12 months')
         THEN ROUND(100.0 * (total_volume_mn / volume_same_month_last_year - 1), 2)
    END AS yoy_growth_pct
FROM lagged;


-- 3. v_td_trend: average TD % for the last 6 months vs the 6 months before.
--    Q2 "Which banks are getting worse?"
DROP VIEW IF EXISTS v_td_trend;
CREATE VIEW v_td_trend AS
WITH latest AS (SELECT MAX(month_date) AS max_month FROM fact_remitter_monthly),
windows AS (
    SELECT
        v.bank_id, v.bank_name, v.bank_type,
        CASE
            WHEN v.month_date >  DATE(l.max_month, '-6 months')  THEN 'last_6'
            WHEN v.month_date >  DATE(l.max_month, '-12 months') THEN 'prev_6'
        END AS period,
        v.td_pct, v.total_volume_mn
    FROM v_bank_month v CROSS JOIN latest l
)
SELECT
    bank_id, bank_name, bank_type,
    COUNT(CASE WHEN period = 'last_6' THEN 1 END)                 AS months_last_6,
    ROUND(AVG(CASE WHEN period = 'last_6' THEN td_pct END), 3)    AS td_last_6,
    ROUND(AVG(CASE WHEN period = 'prev_6' THEN td_pct END), 3)    AS td_prev_6,
    ROUND(AVG(CASE WHEN period = 'last_6' THEN td_pct END)
        - AVG(CASE WHEN period = 'prev_6' THEN td_pct END), 3)    AS td_change   -- positive = worse
FROM windows
WHERE period IS NOT NULL
GROUP BY bank_id, bank_name, bank_type;


-- 4. v_type_summary: volume-weighted TD % by bank type per month.
--    Q4 "Are public, private, payments and small finance banks different?"
--    Volume-weighted = total failed payments / total payments, so big banks count more.
DROP VIEW IF EXISTS v_type_summary;
CREATE VIEW v_type_summary AS
SELECT
    month_date,
    bank_type,
    COUNT(*)                                             AS banks,
    ROUND(SUM(total_volume_mn), 2)                       AS volume_mn,
    ROUND(SUM(failed_txn_mn), 3)                         AS failed_txn_mn,
    ROUND(100.0 * SUM(failed_txn_mn) / SUM(total_volume_mn), 3) AS weighted_td_pct
FROM v_bank_month
GROUP BY month_date, bank_type;


-- 5. v_spike_months: bank-months where TD % is more than double the bank's
--    average TD % over the 12 months before it (SQLite has no MEDIAN, so we use
--    the trailing average; the Python step uses the true median).
--    Q6 "Which months had failure spikes, and who caused them?"
DROP VIEW IF EXISTS v_spike_months;
CREATE VIEW v_spike_months AS
WITH trailing AS (
    SELECT
        bank_id, bank_name, bank_type, month_date, td_pct, total_volume_mn, failed_txn_mn,
        AVG(td_pct) OVER (PARTITION BY bank_id ORDER BY month_date
                          ROWS BETWEEN 12 PRECEDING AND 1 PRECEDING) AS td_avg_prev_12,
        COUNT(*)    OVER (PARTITION BY bank_id ORDER BY month_date
                          ROWS BETWEEN 12 PRECEDING AND 1 PRECEDING) AS months_of_history
    FROM v_bank_month
)
SELECT *, ROUND(td_pct / td_avg_prev_12, 2) AS times_normal
FROM trailing
WHERE months_of_history >= 6          -- need some history first
  AND td_avg_prev_12 > 0
  AND td_pct > 2 * td_avg_prev_12
  AND td_pct >= 0.5;                  -- ignore tiny moves like 0.01% -> 0.03%


-- 6. v_scorecard: 0 to 100 reliability score per bank, latest 6 months, ranked.
--    Q5 + Q7. Score = 60% TD level + 25% debit reversal success + 15% TD trend.
--    Each part is turned into a percentile (0 to 1) first with PERCENT_RANK(),
--    so parts on different scales can be added. BD % is left out on purpose:
--    it is mostly customer mistakes (wrong PIN, limits), not bank systems.
DROP VIEW IF EXISTS v_scorecard;
CREATE VIEW v_scorecard AS
WITH latest AS (SELECT MAX(month_date) AS max_month FROM fact_remitter_monthly),
last6 AS (
    SELECT
        v.bank_id,
        SUM(v.total_volume_mn)                                        AS volume_6m_mn,
        SUM(v.failed_txn_mn) * 100.0 / SUM(v.total_volume_mn)         AS td_6m,
        AVG(CASE WHEN v.dr_success_suspect = 0 THEN v.debit_reversal_success_pct END) AS dr_success_6m,
        COUNT(*)                                                       AS months_present
    FROM v_bank_month v CROSS JOIN latest l
    WHERE v.month_date > DATE(l.max_month, '-6 months')
    GROUP BY v.bank_id
),
base AS (
    SELECT
        b.bank_id, b.bank_name, b.bank_type,
        s.volume_6m_mn, s.td_6m, s.dr_success_6m,
        COALESCE(t.td_change, 0) AS td_change
    FROM last6 s
    JOIN dim_bank  b ON b.bank_id = s.bank_id
    LEFT JOIN v_td_trend t ON t.bank_id = s.bank_id
    WHERE s.months_present = 6                      -- in the top 50 all 6 months
      AND b.bank_type <> 'Non-bank (PPI / card)'    -- wallets/cards report 100% approved, no reversals
      AND s.dr_success_6m IS NOT NULL
),
pct AS (
    SELECT *,
        PERCENT_RANK() OVER (ORDER BY td_6m DESC)        AS p_td,     -- lower TD -> higher percentile
        PERCENT_RANK() OVER (ORDER BY dr_success_6m)     AS p_dr,     -- higher success -> higher
        PERCENT_RANK() OVER (ORDER BY td_change DESC)    AS p_trend   -- falling TD -> higher
    FROM base
)
SELECT
    RANK() OVER (ORDER BY 0.60 * p_td + 0.25 * p_dr + 0.15 * p_trend DESC) AS score_rank,
    bank_id, bank_name, bank_type,
    ROUND(volume_6m_mn, 1)   AS volume_6m_mn,
    ROUND(td_6m, 3)          AS td_6m_pct,
    ROUND(dr_success_6m, 2)  AS dr_success_6m_pct,
    ROUND(td_change, 3)      AS td_change_vs_prev_6m,
    ROUND(100 * (0.60 * p_td + 0.25 * p_dr + 0.15 * p_trend), 1) AS reliability_score
FROM pct
ORDER BY score_rank;
