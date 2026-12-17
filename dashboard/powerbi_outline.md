# Power BI dashboard outline

Build this yourself in Power BI Desktop. It is the part interviewers ask about most, so knowing
every measure by heart matters more than how pretty it looks.

## 1. Load the data
Get Data > Text/CSV, load these four files from `data/clean/`:
`fact_remitter_monthly.csv`, `dim_bank.csv`, `dim_month.csv`, and `outputs/scorecard.csv`
(plus `outputs/tiers.csv`, `outputs/forecast.csv`, `outputs/spikes.csv` for pages 3 to 5).

Model view (star schema):
- `dim_bank[bank_id]` 1 to many `fact_remitter_monthly[bank_id]`
- `dim_month[month_date]` 1 to many `fact_remitter_monthly[month_date]`
- `dim_bank[bank_name]` 1 to 1 `scorecard[bank_name]` and `tiers[bank_name]`
- Mark `dim_month` as a date table (Table tools > Mark as date table, column `month_date`).

## 2. DAX measures
```DAX
Total Volume (Mn) = SUM ( fact_remitter_monthly[total_volume_mn] )

Failed Payments (Mn) = SUM ( fact_remitter_monthly[failed_txn_mn] )

-- Volume-weighted TD %: big banks count more. Same as total failed / total volume.
TD % Weighted =
DIVIDE (
    SUMX ( fact_remitter_monthly, fact_remitter_monthly[total_volume_mn] * fact_remitter_monthly[td_pct] ),
    [Total Volume (Mn)]
)

Share of Top 50 % =
DIVIDE ( [Total Volume (Mn)],
         CALCULATE ( [Total Volume (Mn)], ALL ( dim_bank ) ) ) * 100

Volume Last Month =
CALCULATE ( [Total Volume (Mn)], DATEADD ( dim_month[month_date], -1, MONTH ) )

MoM Growth % = DIVIDE ( [Total Volume (Mn)] - [Volume Last Month], [Volume Last Month] ) * 100

TD % Rolling 6M =
CALCULATE ( [TD % Weighted],
            DATESINPERIOD ( dim_month[month_date], MAX ( dim_month[month_date] ), -6, MONTH ) )

Bank Count = DISTINCTCOUNT ( fact_remitter_monthly[bank_id] )

Reliability Score = AVERAGE ( scorecard[reliability_score] )
```
Add a slicer filter `dim_bank[bank_type] <> "Non-bank (PPI / card)"` at report level.

## 3. Pages
1. **Overview**
   KPI cards: Total Volume (latest month), TD % Weighted, Failed Payments, Bank Count.
   Line chart: Total Volume by month. Line chart: TD % Weighted by month.
   Slicers: month range, bank type.
2. **Reliability scorecard**
   Table from `scorecard`: rank, bank, type, TD 6M %, reversal success %, trend, score.
   Conditional formatting on score (green 70+, amber 40 to 70, red under 40).
   Bar chart: score by bank, top 15 and bottom 15 (use a Top N filter).
3. **Growth vs reliability**
   Scatter: x = `scorecard[yoy_growth_pct]`, y = `scorecard[td_6m_pct]`, size = volume,
   legend = `tiers[tier]` (Gold, Silver, Watch).
   Clustered bar: TD % Weighted by bank type.
4. **Failure spikes**
   Matrix heatmap: rows = bank (top 20), columns = month, values = TD %, background color scale.
   Table from `spikes`: month, bank, TD %, times normal, failed payments.
   Column chart: number of spiking banks per month.
5. **Bank deep dive** (one bank at a time)
   Single-select slicer on bank. Cards: rank, score, tier. Line: volume with the
   3-month forecast from `forecast.csv`. Line: TD % and TD % Rolling 6M. Line: share of top 50.

## 4. Finishing
- One color for "good" and one for "bad" across all pages.
- A text box on page 1 with the 3 key findings from `outputs/findings.md`.
- Save as `dashboard/upi_reliability.pbix`, export page screenshots to `dashboard/screenshots/`
  for the README.
