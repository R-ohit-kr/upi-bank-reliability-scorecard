# Power BI layout guide: UPI Bank Reliability Scorecard

Five pages, 1280 x 720 canvas. Every position below is `x, y, width, height` in pixels
(Format pane > General > Properties > Size and Position). The model, measures and theme are
already built; this guide covers only what goes on the canvas.

## 0. One-time setup

1. **Open** `dashboard/upi_reliability.pbip` (a Power BI project: the model lives in
   `upi_reliability.SemanticModel/`, the pages in `upi_reliability.Report/`). If visuals are empty,
   Home > Refresh. Ctrl+S saves straight back to these files. For a single shareable file:
   File > Save as > `dashboard/upi_reliability.pbix`.
2. **Theme.** Already applied in the project. If it is ever lost: View > Themes > Browse for themes >
   `dashboard/upi_theme.json`.
3. **Canvas.** The 5 pages already exist at 1280 x 720. For a new page: Format pane (click empty
   canvas) > Canvas settings > Type `Custom`, 1280 x 720. Vertical alignment `Top`.
4. **Report-level filter** (Filters pane > Filters on all pages): `dim_bank[bank_type]`,
   Basic filtering, select all **except** `Non-bank (PPI / card)`. Wallets and card issuers have
   0% TD and are not banks; the README numbers (26.8 bn in Nov 2026) exclude them.
5. **Page-level filter on pages 1 to 4:** `dim_month[is_forecast]` = `False`. `dim_month` also holds
   the 3 forecast months (Dec 2026 to Feb 2027) so page 5 can draw actual and forecast on one axis.
   Without this filter, a year slicer would offer 2027.
6. **Month axes:** use `dim_month[month_date]` with the X axis set to *Continuous* for trend lines
   (smooth time axis, no label clutter). Use `dim_month[month_name]` (already sorted by
   `month_index`, so Jan 2022 to Nov 2026 in order) for categorical axes and tables.

### Colour rules (use everywhere)
| Meaning | Colour | Used for |
|---|---|---|
| Good | Teal `#14B8A6` | volume, Gold tier, score 70+ |
| Watch | Amber `#F59E0B` | score 40 to 70, Watch tier, forecast |
| Bad | Coral `#F43F5E` | TD %, failures, spikes, score under 40 |
| Neutral | Slate `#94A3B8` | Silver tier, rolling averages, secondary lines |

## 1. Shared frame (copy to every page)

Build it once on page 1, select all four items, copy, and paste onto pages 2 to 5
(Ctrl+V keeps the same positions).

| Item | Visual | x, y, w, h | Settings |
|---|---|---|---|
| Header band | Shape > Rectangle | 0, 0, 1280, 64 | Fill `#1E293B`, no border, corners 0 |
| Page title | Text box | 16, 6, 620, 30 | 18 pt Segoe UI Bold, white |
| Insight line | Text box | 16, 34, 620, 24 | 11 pt Segoe UI, `#CBD5E1` (text per page below) |
| Navigation bar | Insert > Buttons > Navigator > **Page navigator** | 660, 16, 604, 32 | Auto-creates one button per page and highlights the current one. Theme colours: default `#1E293B`, hover `#334155`, selected teal |

The Page navigator is better than 5 separate buttons: it updates itself when you rename or add
pages. If you want manual buttons instead: 5 blank buttons, each 116 x 32, at x = 660, 782,
904, 1026, 1148 (y = 16), Action > Type `Page navigation` > Destination = the page.

Content area for every page: x 16 to 1264, y 76 to 704. Gaps between visuals are 16 px.

---

## Page 1: Overview

**Title:** `UPI Overview`
**Insight:** `Monthly UPI volume grew 5.4x since Jan 2022 while the technical decline rate fell from 1.07% to 0.27%.`

| Visual | Type | x, y, w, h | Fields |
|---|---|---|---|
| KPI 1 | Card (new) | 16, 76, 232, 96 | `Latest Month Volume (Mn)`; label "Monthly payments (Mn), latest month"; reference label `MoM Growth %` |
| KPI 2 | Card (new) | 264, 76, 232, 96 | `TD % Weighted`; label "Technical decline rate"; value colour coral |
| KPI 3 | Card (new) | 512, 76, 232, 96 | `Failed Payments (Mn)`; label "Failed payments (Mn)" |
| KPI 4 | Card (new) | 760, 76, 232, 96 | `Bank Count`; label "Banks in top 50" |
| Year slicer | Slicer, Tile style | 1008, 76, 256, 40 | `dim_month[year]`, single select off, header off |
| Bank type slicer | Slicer, Dropdown | 1008, 124, 256, 48 | `dim_bank[bank_type]`, "Select all" on |
| Volume trend | Line chart | 16, 188, 776, 516 | X `dim_month[month_date]` (continuous); Y `Total Volume (Mn)` (teal); secondary Y `TD % Weighted` (coral). Title "Volume up, failures down" |
| Top 10 banks | Clustered bar chart | 808, 188, 456, 516 | Y `dim_bank[bank_name]`; X `Total Volume (Mn)`; tooltips `Share of Top 50 %`, `TD % Weighted`; Filters on this visual: `bank_name` Top N = 10 by `Total Volume (Mn)`; data labels on |

**Best chart types and why**
- **Cards** for KPIs: four numbers to read in 2 seconds; the MoM reference label adds direction without another visual.
- **Line chart with a secondary axis** for the trend: one picture of the whole story, with volume rising and TD falling over the same 59 months. The axes need different scales, so use two axes rather than two charts.
- **Horizontal bar** for the top 10: long bank names read better on the Y axis, and bars sorted by length make ranking obvious. Don't use a pie: 10 slices can't be compared.
- **Tile slicer** for year: only 5 values, one click each. **Dropdown** for bank type: 7 values, saves space.

---

## Page 2: Reliability scorecard

**Title:** `Reliability Scorecard (Jun to Nov 2026)`
**Insight:** `slice SFB, HDFC Bank and Axis Bank are the most reliable; SBI, the biggest sender, ranks only 30th of 48.`

| Visual | Type | x, y, w, h | Fields |
|---|---|---|---|
| Scorecard table | Table | 16, 76, 800, 628 | `Rank by Reliability`, `dim_bank[bank_name]`, `dim_bank[bank_type]`, `dim_bank[tier]`, `Reliability Score`, `scorecard[td_6m_pct]`, `scorecard[dr_success_6m_pct]`, `scorecard[td_change]`, `scorecard[volume_6m_mn]`. Visual filter: `Reliability Score` is not blank. Sort by `Rank by Reliability` ascending |
| Best bank | Card (new) | 832, 76, 208, 96 | `Best Bank`; label "Most reliable"; value teal |
| Worst bank | Card (new) | 1056, 76, 208, 96 | `Worst Bank`; label "Least reliable"; value coral |
| Top 10 | Clustered bar chart | 832, 188, 432, 250 | Y `dim_bank[bank_name]`, X `Reliability Score`; Top N 10 by `Reliability Score`; title "10 most reliable" |
| Bottom 10 | Clustered bar chart | 832, 454, 432, 250 | Same, Top N **Bottom** 10; title "10 least reliable" |

**Rename columns in the table** (double-click the field in the Visualizations pane):
`td_6m_pct` to "TD 6M (%)", `dr_success_6m_pct` to "Refund success (%)", `td_change` to "TD change (pts)",
`volume_6m_mn` to "Volume 6M (Mn)". These columns are already in percentage points (0.017 = 0.017%).

**Conditional formatting on Reliability Score** (table: right-click `Reliability Score` > Conditional
formatting > Background colour > Format style `Rules`, based on `Reliability Score`):

| If value | and | Colour |
|---|---|---|
| >= 70 (Number) | <= 100 | Teal `#14B8A6` |
| >= 40 (Number) | < 70 | Amber `#F59E0B` |
| >= 0 (Number) | < 40 | Coral `#F43F5E` |

Set Font colour to `#0F172A` on that column so the numbers stay readable on the coloured cells.
Apply the **same rules** to both bar charts: Format > Bars > Colour > fx > Rules on `Reliability Score`.
Optional: on `td_change`, Icons > Rules: below 0 green down arrow (improving), above 0 red up arrow.

**Best chart types and why**
- **Table with colour rules**: a scorecard is a lookup ("where is my bank?"), and a table is the only
  visual that shows rank, type, tier and the 3 score inputs side by side. Coloured cells make the
  green/amber/red bands scannable.
- **Two bar charts (top and bottom 10)**: you can't read 48 bars at once. Splitting into the two
  ends answers "who is best and who is worst" directly.
- **Cards** for best and worst: the headline answer, which also updates with the page filters.

---

## Page 3: Growth vs reliability

**Title:** `Does Growth Hurt Reliability?`
**Insight:** `Faster growth goes with slightly more failures (Spearman 0.32); regional rural banks fail 17x more often than private banks.`

| Visual | Type | x, y, w, h | Fields |
|---|---|---|---|
| Growth vs TD | Scatter chart | 16, 76, 800, 628 | Values `dim_bank[bank_name]`; X `Volume YoY %`; Y `TD % Weighted`; Size `Total Volume (Mn)`; Legend `dim_bank[tier]`. Y axis scale type `Log`. Analytics pane: X average line and Y average line (dashed slate) to make 4 quadrants. Visual filter `dim_bank[tier]` is not "Not tiered" |
| Year slicer | Slicer, Tile | 832, 76, 432, 48 | `dim_month[year]`, single select **on**, default `2026` (YoY then compares Jan-Nov 2026 with Jan-Nov 2025) |
| TD by type | Clustered bar chart | 832, 140, 432, 300 | Y `dim_bank[bank_type]`; X `TD % Weighted`; sort descending; bars coral; data labels on |
| Watch list | Table | 832, 456, 432, 248 | `dim_bank[bank_name]`, `Volume YoY %`, `TD % Weighted`, `Reliability Score`; visual filter `dim_bank[tier]` = Watch; title "Watch tier banks" |

Tier colours (Format > Markers > Colours): Gold teal `#14B8A6`, Silver slate `#94A3B8`, Watch amber `#F59E0B`.

**Best chart types and why**
- **Scatter (bubble) chart**: the question is about the relationship between two measures across
  banks, which is exactly what a scatter shows. Bubble size adds scale (a big bank with high TD matters
  more), and tier colour shows that the clustering agrees with the picture. Use a log Y axis because
  TD runs from 0.01% (private) to over 1% (rural); on a linear axis, half the banks pile up on the floor.
- **Bar chart by type**: a quick comparison across 7 categories, sorted so the worst type is on top.
- **Table of the Watch tier**: the 7 banks a reader should act on, listed by name.

---

## Page 4: Failure spikes

**Title:** `Failure Spikes`
**Insight:** `320 spike bank-months; Sep 2022 and Aug 2025 saw 14 banks spike at once, pointing to network-wide issues.`

| Visual | Type | x, y, w, h | Fields |
|---|---|---|---|
| Bank slicer | Slicer, Dropdown | 16, 76, 300, 56 | `dim_bank[bank_name]`, single select on, default `State Bank of India` |
| Spike count card | Card (new) | 332, 76, 236, 56 | `Spike Count`; label "Spike months for this bank" |
| TD with spike markers | Line chart | 16, 148, 816, 268 | X `dim_month[month_date]` (continuous); Y `TD % Weighted` and `Spike TD %`. Format > Lines: `TD % Weighted` teal 2 px; `Spike TD %` stroke width **0**, markers on, circle size 8, coral. Also add `TD % Rolling 6M` as a dashed slate line |
| Spiking banks per month | Clustered column chart | 16, 432, 816, 272 | X `dim_month[month_date]` (continuous); Y `Spike Count`; columns coral; Analytics: constant line at 10 labelled "network-wide?" |
| Spikes table | Table | 848, 76, 416, 628 | `dim_month[month_name]`, `dim_bank[bank_name]`, `spikes[td_pct]`, `spikes[times_normal]`, `spikes[failed_txn_mn]`; sort by `failed_txn_mn` descending. Rename to "Month", "Bank", "TD %", "x normal", "Failed (Mn)". Data bars on `failed_txn_mn` (coral) |

**Interactions** (select the bank slicer > Format > Edit interactions): set the
*Spiking banks per month* column chart to **None**, so it always shows all banks. Leave the line chart
and the spikes table filtered by the slicer.

**Best chart types and why**
- **Line with marker-only series**: TD % is a time series, so it's a line. The spike months are plotted as a
  second series with no line and only markers, which puts a red dot exactly where the bank broke
  its normal pattern. You see both the spike and its context.
- **Column chart of spike counts**: counts per discrete month suit columns, and the tall bars stand out
  as the network-wide months.
- **Table with data bars**: the detail list, ranked by real-world impact (failed payments), and
  bars show size without another chart.

---

## Page 5: Bank deep dive

**Title:** `Bank Deep Dive`
**Insight:** a **dynamic** subtitle: replace the insight text box with a Card (new) at 16, 34, 620, 24
showing the measure `Bank Headline` (no label, 11 pt, `#CBD5E1`, background off). It reads e.g.
`State Bank of India · reliability rank 30 of 48 · score 43.3 · Gold tier`.

Do **not** add the `is_forecast` page filter on this page.

| Visual | Type | x, y, w, h | Fields |
|---|---|---|---|
| Bank slicer | Slicer, Dropdown | 16, 76, 288, 88 | `dim_bank[bank_name]`, single select on, default `State Bank of India`, search on |
| Rank card | Card (new) | 320, 76, 224, 88 | `Rank by Reliability`; label "Reliability rank" |
| Score card | Card (new) | 560, 76, 224, 88 | `Reliability Score`; conditional font colour, same 70/40 rules as page 2 |
| Tier card | Card (new) | 800, 76, 224, 88 | `dim_bank[tier]` (First); label "K-means tier" |
| 6M TD card | Card (new) | 1040, 76, 224, 88 | `TD % Rolling 6M`; label "TD %, last 6 months" |
| Volume + forecast | Line chart | 16, 180, 816, 252 | X `dim_month[month_date]` (continuous); Y `Total Volume (Mn)` (teal, solid) and `Forecast Volume (Mn)` (amber, **dashed**, markers on). Title "Volume and 3-month forecast" |
| Share of top 50 | Line chart | 848, 180, 416, 252 | X `dim_month[month_date]`; Y `Share of Top 50 %` (teal); visual filter `is_forecast` = False |
| TD trend | Line chart | 16, 448, 816, 256 | X `dim_month[month_date]`; Y `TD % Weighted` (coral), `TD % Rolling 6M` (slate, dashed), `Spike TD %` (markers only, as on page 4); visual filter `is_forecast` = False |
| MoM card | Card (new) | 848, 448, 200, 120 | `MoM Growth %`; label "MoM growth, latest month" |
| YoY card | Card (new) | 1064, 448, 200, 120 | `Volume YoY %` with a visual filter `dim_month[year]` = 2026; label "YoY growth, 2026" |
| Forecast error card | Card (new) | 848, 584, 200, 120 | `forecast[holdout_mape_pct]` (Average); label "Forecast error (MAPE %)"; shows blank for banks outside the top 10, which is correct |
| Spikes card | Card (new) | 1064, 584, 200, 120 | `Spike Count`; label "Spike months since 2022" |

The forecast exists for the top 10 banks only. `Forecast Volume (Mn)` also returns the Nov 2026
actual, so the dashed line starts from the last real point instead of floating.

**Best chart types and why**
- **Single-select dropdown slicer**: the page is "one bank at a time", and with 63 banks a dropdown with
  search beats a list.
- **Line with a dashed forecast series**: the standard way to show a projection; the dash and the colour change
  tell the reader where the data stops and the model starts.
- **Separate small line for share**: share moves in tenths of a percent; on the volume chart's axis
  it would be a flat line.
- **TD with rolling 6M overlay and spike markers**: the raw line is noisy, the 6-month line shows
  the trend that the score uses, and the markers point to the incidents.
- **Cards** for rank, score, tier and growth: single values to read at a glance, with no axis needed.

---

## Finishing checklist
- [ ] Theme applied, all pages 1280 x 720, header band + title + insight + Page navigator on every page.
- [ ] Report filter excludes `Non-bank (PPI / card)`; pages 1 to 4 filter `is_forecast` = False.
- [ ] Same teal/amber/coral meaning on every page.
- [ ] Alt text on every visual (Format > General > Alt text): one sentence on what it shows.
- [ ] Tooltips: add `TD % Weighted` and `Share of Top 50 %` to the tooltips of every bank-level visual.
- [ ] Export each page (File > Export > PDF, or screenshot) to `dashboard/screenshots/` for the README.
