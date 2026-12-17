# How the data was collected

**Source:** NPCI, UPI Ecosystem Statistics, tab "Top 50 Member Performance", Remitter view
(https://www.npci.org.in/product/ecosystem-statistics/upi). Public monthly data.

**Months:** January 2022 to November 2026, 59 months, 50 banks per month, 2,950 raw rows. No month is missing.

**Method:** The page's download button did not work for these months, so each month's table was
copied from the web page in a browser (the table loads 10 rows, then more on scroll) and saved
as plain text in `data/raw_text/YYYY-MM.txt`, exactly as shown. The site sometimes gave a server
error (500); trying again worked. `scripts/01_parse_raw.py` turns these text files into one CSV.

**Columns NPCI gives (Remitter view):** Total Volume (Mn), Approved %, BD % (business declines),
TD % (technical declines), Debit Reversal Count (Mn), Debit Reversal Success %.
August to October 2026 also have UDIR Auto Update SR % and UDIR Refund SR %.

## Problems in the source and how `scripts/02_clean.py` fixes them
Every fix is written to `data/clean/data_quality_log.csv`.

| Problem | Months | Fix |
|---|---|---|
| Debit reversal success over 100 (e.g. 9,850 for 98.50) | Aug 2022 (48 rows) | divided by 100 |
| Debit reversal success given as a fraction (0.985) | Jun 2024, Oct 2024 (100 rows) | multiplied by 100 |
| Debit reversal columns copied from an older month | Apr 2023 (copy of Apr 2022), Jun 2026 (copy of Mar 2026) | both reversal columns set to blank for that month |
| Debit reversal success under 5% with real reversal volume | 37 rows | kept, flagged `dr_success_suspect = True`, left out of the score |
| Same bank twice in one month (Fincare merging into AU) | Jul 2024 | combined into one row (volumes added, % weighted by volume), so that month has 49 rows |
| Same bank, many spellings ("Citi Bank", "CITIBANK N.A.", "IDFC Bank") | all | `bank_name_map.csv` maps 167 spellings to 63 banks |
| "-" or "NaN" values | Tri O Tech (a wallet, not a bank) | kept as blank |

A check confirms Approved % + BD % + TD % is within 1 point of 100 for every row.

## Things to keep in mind
- Regional rural banks merged in 2025 (one bank per state). The new banks (Uttar Pradesh Gramin Bank,
  Rajasthan Gramin Bank, Andhra Pradesh Grameena Bank and others) are kept separate from the old ones.
- Fincare Small Finance Bank merged into AU Small Finance Bank in April 2024.
- Paytm Payments Bank leaves the top 50 after March 2024 (RBI restrictions).
- Tri O Tech, One MobiKwik and HDFC Bank Credit Card are wallets or card issuers, typed
  "Non-bank (PPI / card)" and left out of the bank comparisons.
- This is the top 50 only, not all UPI banks. Shares are "share of the top 50".
