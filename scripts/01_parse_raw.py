"""
Step 1: turn the copied NPCI tables into one tidy CSV.

Input : data/raw_text/YYYY-MM.txt  (one file per month, copied from NPCI's
        "Top 50 Member Performance" page, Remitter view)
Output: data/interim/remitter_raw.csv  (one row per bank per month, values
        still as numbers but bank names NOT cleaned yet)

Each raw file looks like:
    HEADER: Sr. No. | UPI Remitter Banks | Total Volume (In Mn.) | ...
    1 State Bank of India 7,160.29 89.18% 9.72% 1.09% 20.46 91.64%

The bank name has spaces, so we read each line from the RIGHT:
the last N tokens are the numbers, the first token is the rank,
and everything in between is the bank name.

Run from the project root:  python scripts/01_parse_raw.py
"""
from pathlib import Path

import pandas as pd

RAW_DIR = Path("data/raw_text")
OUT_FILE = Path("data/interim/remitter_raw.csv")

# Map NPCI's column headers to short snake_case names we use everywhere else.
COLUMN_NAMES = {
    "Total Volume (In Mn.)": "total_volume_mn",
    "Approved %": "approved_pct",
    "BD %": "bd_pct",
    "TD%": "td_pct",
    "Total Debit Reversal Count (In Mn.)": "debit_reversal_mn",
    "Debit Reversal Success %": "debit_reversal_success_pct",
    "UDIR Auto Update SR%": "udir_auto_update_pct",   # only Aug-Oct 2026
    "UDIR Refund SR%": "udir_refund_pct",             # only Aug-Oct 2026
}


def to_number(text):
    """'7,160.29' -> 7160.29, '89.18%' -> 89.18, '-' or 'NaN' -> None."""
    text = text.replace(",", "").replace("%", "").strip()
    if text in ("-", "", "NaN"):
        return None
    return float(text)


def parse_month_file(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    header = [h.strip() for h in lines[0].replace("HEADER:", "").split("|")]
    value_cols = header[2:]                 # skip "Sr. No." and bank name
    n_values = len(value_cols)

    rows = []
    for line in lines[1:]:
        if not line.strip():
            continue
        tokens = line.split()
        rank = int(tokens[0])
        values = tokens[-n_values:]
        bank_name = " ".join(tokens[1:-n_values])
        row = {"month": path.stem, "rank_in_month": rank, "bank_name_raw": bank_name}
        for col, val in zip(value_cols, values):
            row[COLUMN_NAMES[col]] = to_number(val)
        rows.append(row)
    return rows


def main():
    all_rows = []
    for path in sorted(RAW_DIR.glob("*.txt")):
        all_rows.extend(parse_month_file(path))

    df = pd.DataFrame(all_rows)
    df["month_date"] = pd.to_datetime(df["month"] + "-01")
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_FILE, index=False)

    print(f"Parsed {df['month'].nunique()} months, {len(df)} rows -> {OUT_FILE}")
    print(df.groupby("month").size().value_counts().rename("months with this many rows"))


if __name__ == "__main__":
    main()
