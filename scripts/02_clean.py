"""
Step 2: clean the parsed data and build the tables for SQL and Power BI.

Input : data/interim/remitter_raw.csv          (from 01_parse_raw.py)
Output: data/clean/upi_top50_remitter_monthly.csv   one tidy table, 1 row per bank per month
        data/clean/bank_name_map.csv  raw NPCI spelling -> one clean name + bank type
        data/clean/dim_bank.csv, dim_month.csv, fact_remitter_monthly.csv  (star schema)
        data/clean/data_quality_log.csv  every value we changed or flagged, and why

What "cleaning" means here (say this in an interview):
  1. NPCI spells the same bank many ways ("HDFC BANK LTD", "Hdfc Bank Ltd.").
     We build a normalised key and map every spelling to ONE name.
  2. Some months have broken Debit Reversal Success % values:
       - Aug 2022 values are 100x too big (9123% instead of 91.23%)  -> divide by 100
       - Jun 2024 and Oct 2024 are fractions (0.97% instead of 97%)   -> multiply by 100
       - Apr 2023 and Jun 2026 repeat an earlier month's reversal columns exactly -> set to blank
  3. After a merger two rows can map to the same bank in one month
     (Jul 2024: "AU Small Finance Bank" and "AU ... (Erstwhile Fincare)") -> combine them.

Run from the project root:  python scripts/02_clean.py
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

IN_FILE = Path("data/interim/remitter_raw.csv")
OUT_DIR = Path("data/clean")

# --- 1. Bank names ----------------------------------------------------------

# A few banks were renamed, or NPCI used a short name. Key = normalised name.
ALIASES = {
    "au small finance bank erstwhile fincare": "AU Small Finance Bank",
    "andhra pradesh grameena vikas bank imps": "Andhra Pradesh Grameena Vikas Bank",
    "baroda u p bank": "Baroda U.P. Bank",
    "baroda up gramin bank": "Baroda U.P. Bank",
    "baroda uttar pradesh gramin bank": "Baroda U.P. Bank",
    "baroda u p bank erstwhile baroda uttar pradesh gramin bank": "Baroda U.P. Bank",
    "saraswat co operative bank": "Saraswat Co-operative Bank",
    "slice small finance bank": "slice Small Finance Bank",
    "indusind bank": "IndusInd Bank",
    "karnataka gramin bank erstwhile pragathi krishna gramin bank": "Karnataka Gramin Bank",
    "pragathi krishna gramin bank": "Karnataka Gramin Bank",
    "citi bank": "Citibank",
    "citibank": "Citibank",
    "dbs bank": "DBS Bank India",
    "dbs bank india": "DBS Bank India",
    "equitas bank": "Equitas Small Finance Bank",
    "fino payments bank fip": "Fino Payments Bank",
    "idfc bank": "IDFC FIRST Bank",
    "idfc first bank": "IDFC FIRST Bank",
    "india post payment bank": "India Post Payments Bank",
    "india post payments bank": "India Post Payments Bank",
    "jammu and kashmir bank": "Jammu & Kashmir Bank",
    "jammu & kashmir bank": "Jammu & Kashmir Bank",
    "rbl": "RBL Bank",
    "saraswat bank": "Saraswat Co-operative Bank",
    "north east small finance bank": "slice Small Finance Bank",
    "slice small finance bank north east small finance bank": "slice Small Finance Bank",
    "standard chartered": "Standard Chartered Bank",
    "tri o tech solutions private ppi": "Tri O Tech Solutions",
    "tri o tech solutions private": "Tri O Tech Solutions",
    "one mobikwik systems": "One MobiKwik Systems",
    "hdfc bank credit card hcb": "HDFC Bank Credit Card",
    "punjab & sind bank": "Punjab and Sind Bank",
}

# Bank type per clean name. Anything not listed falls back to keyword rules below.
PUBLIC_SECTOR = {
    "State Bank of India", "Bank of Baroda", "Punjab National Bank", "Canara Bank",
    "Union Bank of India", "Bank of India", "Indian Bank", "Indian Overseas Bank",
    "Central Bank of India", "UCO Bank", "Bank of Maharashtra", "Punjab and Sind Bank",
}
FOREIGN = {"Citibank", "DBS Bank India", "Standard Chartered Bank"}
NON_BANK = {"Tri O Tech Solutions", "One MobiKwik Systems", "HDFC Bank Credit Card"}


def name_key(raw):
    """Lower-case, drop punctuation and legal words, so spellings line up."""
    k = raw.lower().replace("&", " & ")
    k = re.sub(r"[().,\-]", " ", k)
    k = re.sub(r"\b(the|ltd|limited|pvt)\b", " ", k)
    return re.sub(r"\s+", " ", k).strip()


def nice_name(raw):
    """Readable default name: Title Case, but keep short words and acronyms tidy."""
    words = name_key(raw).split()
    keep_upper = {"hdfc", "icici", "idbi", "uco", "rbl", "au", "nsdl", "esaf", "sbi"}
    out = []
    for w in words:
        if w in keep_upper:
            out.append(w.upper())
        elif w in {"of", "and"}:
            out.append(w)
        else:
            out.append(w.capitalize())
    return " ".join(out)


def bank_type(name):
    if name in PUBLIC_SECTOR:
        return "Public sector"
    if name in FOREIGN:
        return "Foreign"
    if name in NON_BANK:
        return "Non-bank (PPI / card)"
    n = name.lower()
    if "payments bank" in n:
        return "Payments bank"
    if "small finance" in n:
        return "Small finance"
    if re.search(r"gramin|grameena|kshetriya|u\.p\. bank", n):
        return "Regional rural"
    if "co-operative" in n or "cooperative" in n:
        return "Co-operative"
    return "Private"


def build_name_map(raw_names):
    rows = []
    for raw in sorted(set(raw_names)):
        key = name_key(raw)
        clean = ALIASES.get(key, nice_name(raw))
        rows.append({"raw_name": raw, "name_key": key, "bank_name": clean})
    m = pd.DataFrame(rows)
    m["bank_type"] = m["bank_name"].map(bank_type)
    return m


# --- 2. Data quality fixes -----------------------------------------------------

def fix_debit_reversal(df, log):
    col = "debit_reversal_success_pct"
    month_median = df.groupby("month")[col].transform("median")

    too_big = df[col] > 100                       # Aug 2022: 9123% -> 91.23%
    df.loc[too_big, col] = df.loc[too_big, col] / 100
    log.append(df.loc[too_big, ["month", "bank_name"]].assign(issue="success % over 100, divided by 100"))

    fraction = (month_median <= 1.5) & df[col].notna()   # Jun/Oct 2024: 0.97% -> 97%
    df.loc[fraction, col] = df.loc[fraction, col] * 100
    log.append(df.loc[fraction, ["month", "bank_name"]].assign(issue="whole month stored as a fraction, multiplied by 100"))

    # A month whose reversal columns are an exact copy of an earlier month.
    pairs = df[["month", "bank_name", "debit_reversal_mn", col]].copy()
    pairs["sig"] = pairs["debit_reversal_mn"].astype(str) + "|" + pairs[col].round(2).astype(str)
    sigs = pairs.groupby("month")["sig"].apply(set)
    months = sorted(sigs.index)
    for i, later in enumerate(months):
        for earlier in months[:i]:
            overlap = len(sigs[later] & sigs[earlier]) / len(sigs[later])
            if overlap >= 0.6:
                bad = df["month"] == later
                df.loc[bad, ["debit_reversal_mn", col]] = np.nan
                log.append(df.loc[bad, ["month", "bank_name"]].assign(
                    issue=f"reversal columns copy {earlier} ({overlap:.0%} identical), set blank"))
                break

    # Single odd values are kept but flagged, so the score can use medians.
    odd = df[col].notna() & (df[col] < 5) & (df["debit_reversal_mn"] > 0.05)
    df["dr_success_suspect"] = odd
    log.append(df.loc[odd, ["month", "bank_name"]].assign(issue="success % under 5% with real reversal volume, flagged"))
    return df


def combine_duplicates(df, log):
    """Two raw rows that map to the same bank in one month -> one row."""
    dup = df.duplicated(["month", "bank_name"], keep=False)
    if not dup.any():
        return df
    log.append(df.loc[dup, ["month", "bank_name"]].drop_duplicates().assign(issue="two rows for one bank after a merger, combined"))

    def merge(g):
        w = g["total_volume_mn"]
        out = {
            "rank_in_month": g["rank_in_month"].min(),
            "total_volume_mn": w.sum(),
            "debit_reversal_mn": g["debit_reversal_mn"].sum(min_count=1),
            "dr_success_suspect": g["dr_success_suspect"].any(),
        }
        for c in ["approved_pct", "bd_pct", "td_pct"]:
            out[c] = np.average(g[c], weights=w)          # volume-weighted
        drw = g["debit_reversal_mn"].fillna(0)
        out["debit_reversal_success_pct"] = (
            np.average(g["debit_reversal_success_pct"], weights=drw) if drw.sum() > 0 else np.nan)
        for c in ["udir_auto_update_pct", "udir_refund_pct"]:
            out[c] = g[c].mean()
        return pd.Series(out)

    keys = ["month", "month_date", "bank_name", "bank_type"]
    merged = df[dup].groupby(keys).apply(merge, include_groups=False).reset_index()
    return pd.concat([df[~dup], merged], ignore_index=True)


# --- 3. Main -------------------------------------------------------------------

def main():
    df = pd.read_csv(IN_FILE, parse_dates=["month_date"])

    name_map = build_name_map(df["bank_name_raw"])
    df = df.merge(name_map[["raw_name", "bank_name", "bank_type"]],
                  left_on="bank_name_raw", right_on="raw_name").drop(columns="raw_name")

    log = []
    df = fix_debit_reversal(df, log)
    df = df.drop(columns="bank_name_raw")
    df = combine_duplicates(df, log)

    # Sanity checks: 50 rows a month, and approved + BD + TD is about 100%.
    total = df["approved_pct"] + df["bd_pct"] + df["td_pct"]
    assert (total - 100).abs().max() < 1, "approved + BD + TD should add to ~100%"
    print("Rows per month:", df.groupby("month").size().value_counts().to_dict())

    # Extra columns that SQL and Power BI will use a lot.
    df["failed_txn_mn"] = df["total_volume_mn"] * df["td_pct"] / 100
    df["share_of_top50_pct"] = 100 * df["total_volume_mn"] / df.groupby("month")["total_volume_mn"].transform("sum")

    # Star schema ---------------------------------------------------------
    latest = df["month_date"].max()
    banks = (df.groupby(["bank_name", "bank_type"])
               .agg(first_month=("month_date", "min"), last_month=("month_date", "max"),
                    months_in_top50=("month", "nunique"))
               .reset_index().sort_values("bank_name"))
    banks["is_active"] = banks["last_month"] == latest
    banks.insert(0, "bank_id", range(1, len(banks) + 1))

    months = pd.DataFrame({"month_date": sorted(df["month_date"].unique())})
    months["year"] = months["month_date"].dt.year
    months["month_num"] = months["month_date"].dt.month
    months["month_name"] = months["month_date"].dt.strftime("%b %Y")
    fy_start = np.where(months["month_num"] >= 4, months["year"], months["year"] - 1)
    months["fiscal_year"] = [f"FY{str(y)[2:]}-{str(y + 1)[2:]}" for y in fy_start]
    months["quarter"] = "Q" + months["month_date"].dt.quarter.astype(str)

    df = df.merge(banks[["bank_id", "bank_name"]], on="bank_name")
    cols = ["month_date", "bank_id", "bank_name", "bank_type", "rank_in_month",
            "total_volume_mn", "approved_pct", "bd_pct", "td_pct",
            "debit_reversal_mn", "debit_reversal_success_pct", "dr_success_suspect",
            "udir_auto_update_pct", "udir_refund_pct", "failed_txn_mn", "share_of_top50_pct"]
    df = df[cols].sort_values(["month_date", "rank_in_month"])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_DIR / "upi_top50_remitter_monthly.csv", index=False, date_format="%Y-%m-%d", float_format="%.4f")
    df.drop(columns=["bank_name", "bank_type"]).to_csv(
        OUT_DIR / "fact_remitter_monthly.csv", index=False, date_format="%Y-%m-%d", float_format="%.4f")
    banks.to_csv(OUT_DIR / "dim_bank.csv", index=False, date_format="%Y-%m-%d")
    months.to_csv(OUT_DIR / "dim_month.csv", index=False, date_format="%Y-%m-%d")
    name_map.merge(banks[["bank_id", "bank_name"]], on="bank_name").to_csv(
        OUT_DIR / "bank_name_map.csv", index=False)
    pd.concat(log, ignore_index=True).to_csv(OUT_DIR / "data_quality_log.csv", index=False)

    print(f"{len(df)} rows, {df['bank_id'].nunique()} banks, {df['month_date'].nunique()} months -> {OUT_DIR}/")


if __name__ == "__main__":
    main()
