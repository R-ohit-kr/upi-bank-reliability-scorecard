# UPI Bank Reliability Scorecard

Which Indian banks are the most reliable for UPI payments, which are getting worse, and does
fast growth hurt reliability? This project answers that with 59 months of public NPCI data
(January 2022 to November 2026, the top 50 sending banks each month), SQL, Python and Power BI.

![Volume and technical declines](outputs/charts/01_volume_and_td_trend.png)

**Power BI dashboard** (5 pages, dark theme):

![Power BI dashboard: Overview page](dashboard/screenshots/1_overview.jpg)

Other pages: [Reliability scorecard](dashboard/screenshots/2_reliability_scorecard.jpg) ·
[Growth vs reliability](dashboard/screenshots/3_growth_vs_reliability.jpg) ·
[Failure spikes](dashboard/screenshots/4_failure_spikes.jpg) ·
[Bank deep dive](dashboard/screenshots/5_bank_deep_dive.jpg)

## 1. Business problem
When a UPI payment fails because of the bank's or the network's systems, NPCI counts it as a
**technical decline (TD)**. Customers blame the app, merchants lose sales, and some money gets
debited without the payment going through. A product or risk team would want to know:
1. Who sends the most UPI payments, and how is their share changing?
2. Which banks are getting more or less reliable?
3. Does fast growth go with more failures?
4. Are public, private, payments, small finance and rural banks different?
5. Which banks would we rank as most reliable today, on one 0 to 100 score?
6. Which months had failure spikes, and who caused them?
7. What volume should we expect from the biggest banks over the next 3 months?

## 2. Data
NPCI UPI Ecosystem Statistics, "Top 50 Member Performance", Remitter view. One row per bank per
month: volume (millions), Approved %, Business decline %, Technical decline %, debit reversal
count and debit reversal success %. 2,950 raw rows, 2,949 after cleaning, 63 banks.
How it was collected and every fix made to it: [data/collection_notes.md](data/collection_notes.md).

## 3. Tools
Python (pandas, matplotlib, scikit-learn, statsmodels), SQL (SQLite, window functions),
Power BI (DAX), Git.

## 4. Project structure
```
data/raw_text/        59 monthly tables as copied from NPCI (untouched)
data/interim/         remitter_raw.csv: all months in one table, not yet cleaned
data/clean/           clean fact and dimension tables + bank name map + data quality log
data/upi_scorecard.db SQLite database built from the clean tables
sql/                  01_create_tables.sql (star schema), 02_views.sql (6 analysis views)
scripts/              01_parse_raw -> 02_clean -> 03_build_database -> 04_analysis
outputs/              scorecard, tiers, forecast, spikes, findings, charts, SQL view results
dashboard/            Power BI project (upi_reliability.pbip), theme, layout guide, page outline
  upi_reliability.SemanticModel/   data model as TMDL: tables, relationships, DAX measures
  upi_reliability.Report/          report pages + theme
  screenshots/                     one image per dashboard page
  upi_theme.json                   dark theme (teal = good, amber = watch, coral = bad)
  layout_guide.md                  position and chart choice for every visual on the 5 pages
```

## 5. How to run
```bash
pip install -r requirements.txt
python scripts/01_parse_raw.py       # raw text -> data/interim/remitter_raw.csv
python scripts/02_clean.py           # cleaning, bank name map, data quality log
python scripts/03_build_database.py  # SQLite tables + views, saves view results as CSV
python scripts/04_analysis.py        # charts, score, tiers, forecast, spikes, findings
```
Run from the project folder. `04_analysis.py` has `# %%` cells, so in VS Code you can run it
one cell at a time like a notebook.

**Power BI dashboard.** Open `dashboard/upi_reliability.pbip` in Power BI Desktop. The data loads
from the CSVs in `data/clean/` and `outputs/` through one parameter, `ProjectFolder`, which is set
to the folder this project was built in. After cloning, set it to your own copy of the project
(Home > Transform data > Edit parameters), then click Refresh.

## 6. Data cleaning
- Matched 167 different spellings of bank names to 63 banks (`bank_name_map.csv`).
- Fixed NPCI's own errors in the debit reversal columns: values 100 times too big (Aug 2022),
  fractions instead of % (Jun and Oct 2024), and two months where the columns were copied from an
  older month (Apr 2023, Jun 2026), which were blanked.
- Combined Fincare and AU in July 2024 into one row, weighting the % columns by volume.
- Checked Approved + BD + TD = 100% on every row.
- Added `failed_txn_mn` (volume x TD %) and `share_of_top50_pct`.

## 7. Method
**SQL views** (`sql/02_views.sql`): bank-month detail with share via `SUM() OVER`, month-on-month
and year-on-year growth via `LAG()`, TD trend (last 6 vs previous 6 months), volume-weighted TD by
bank type, spike months via a rolling window, and the scorecard via `PERCENT_RANK()` and `RANK()`.

**Reliability score (0 to 100)**, last 6 months, banks present all 6 months:

| Part | Weight | Better when |
|---|---|---|
| Technical decline % (volume weighted) | 60% | lower |
| Debit reversal success % | 25% | higher |
| TD trend vs the 6 months before | 15% | falling |

Each part is turned into a percentile first, so parts on different scales can be added.
Business declines are left out because they are mostly customer side (wrong PIN, limits).
Wallets and card issuers are left out because they are not banks.

**K-means tiers**: banks grouped on average TD, TD variability and debit reversal success over the
last 12 months (suspect reversal values left out, as in the score), named Gold, Silver, Watch by
average TD. Growth is not a feature: the tiers are about reliability, and growth is tested on its
own. The elbow's sharpest bend is at k = 2, which splits the Watch banks from the rest; k = 3 keeps
that split and divides the rest into Gold and Silver.

**Holt-Winters forecast**: damped additive trend, multiplicative yearly seasonality, top 10 banks.
Last 6 months held back to measure error (MAPE), then refit on all data for 3 months ahead.

**Spikes**: a bank-month whose TD % is more than 2 times the bank's median of the 12 months before
(and at least 0.5%). The SQL view `v_spike_months` finds fewer (209 vs 320) because SQLite has no
median, so it compares against the trailing average instead, and one bad month raises the average
more than the median.

**Power BI model**: star schema with `fact_remitter_monthly` in the centre, `dim_bank` and
`dim_month` (marked as the date table) as dimensions, and the Python outputs (scorecard, tiers,
spikes, forecast) linked to the dimensions, all single-direction. `dim_month` also holds the 3
forecast months, so actual and forecast volume share one time axis. The 26 DAX measures sit in one
`_Measures` table, in folders Volume, Reliability, Growth and Ranking. Every one was checked against
the Python results: for example, TD % Weighted gives 1.07% (Jan 2022) and 0.27% (Nov 2026), and
`Rank by Reliability` (RANKX) matches the Python rank for all 48 banks. Wallets and card issuers
(bank type "Non-bank") are filtered out at report level, as in the Python analysis.
Pages: Overview, Reliability scorecard, Growth vs reliability, Failure spikes, Bank deep dive.

## 8. Key findings (Nov 2026 data)
- Monthly UPI payments from the top 50 banks grew about **5.4 times**, from 4.9 bn (Jan 2022) to
  26.8 bn (Nov 2026), while the volume-weighted technical decline rate fell from **1.07% to 0.27%**.
- The top 5 senders (SBI, Bank of Baroda, HDFC Bank, Union Bank of India, PNB) send **51%** of
  top 50 volume.
- By type, private banks fail least (0.10% TD) and regional rural banks most (1.74%), over the
  last 12 months.
- **Most reliable** (Jun to Nov 2026): slice Small Finance Bank, HDFC Bank, Axis Bank.
  **Least reliable**: ESAF Small Finance Bank, Punjab and Sind Bank, Telangana Grameena Bank.
  SBI, the biggest sender, ranks 30th of 48.
- Faster growth goes with slightly more failures (Spearman 0.32), so growth alone doesn't explain it.
- K-means puts 19 banks in Gold, 18 in Silver and 7 in the Watch tier: 3 regional rural banks,
  2 public sector banks (Central Bank of India, Punjab and Sind Bank), ESAF Small Finance Bank and
  NSDL Payments Bank.
- The forecast's average hold-out error is **2.2%** (0.8% to 5.0%) for the top 10 banks.
- 320 spike bank-months. The biggest: SBI in Oct 2023, TD 2.93%, about 86 million failed payments.
  Sep 2022 and Aug 2025 had 14 banks spiking at once, which points to network-wide issues.

Full list: [outputs/findings.md](outputs/findings.md). The SQL view and the Python score agree on
the top 3; the order can differ by a place because the SQL trend uses a simple average.

## 9. Recommendations
- Payment apps could route or warn by bank: show a "bank having issues" message when a bank's TD
  is above its normal level, using the spike rule.
- Watch tier banks should be the first priority for NPCI and bank tech teams.
- Track debit reversal success alongside TD; a failed payment hurts much more when the refund is slow.

## 10. Limitations
- Top 50 banks only, monthly level, so short outages inside a month are averaged out.
- TD % can't tell bank-side failures from NPCI-side failures.
- Rural bank mergers in 2025 break some bank histories.
- Some NPCI values were wrong at source and had to be fixed or blanked (see collection notes).
