"""
Step 3: load the clean CSVs into a SQLite database and create the SQL views.

Output: data/upi_scorecard.db  (open it in DB Browser for SQLite, DBeaver,
        or connect Power BI to it with the SQLite ODBC driver)
        outputs/sql_results/*.csv  (each view saved as a CSV, handy for Power BI)

Run from the project root:  python scripts/03_build_database.py
"""
import sqlite3
from pathlib import Path

import pandas as pd

DB_FILE = Path("data/upi_scorecard.db")
CLEAN = Path("data/clean")
SQL = Path("sql")
RESULTS = Path("outputs/sql_results")

TABLES = ["dim_bank", "dim_month", "bank_name_map", "fact_remitter_monthly"]
VIEWS = ["v_bank_month", "v_growth", "v_td_trend", "v_type_summary", "v_spike_months", "v_scorecard"]


def main():
    DB_FILE.unlink(missing_ok=True)
    con = sqlite3.connect(DB_FILE)

    # 1. Create empty tables from our own DDL (so types and keys are ours, not pandas' guesses)
    con.executescript((SQL / "01_create_tables.sql").read_text(encoding="utf-8"))

    # 2. Load each CSV into its table (only the columns the table has)
    for table in TABLES:
        df = pd.read_csv(CLEAN / f"{table}.csv")
        cols = [r[1] for r in con.execute(f"PRAGMA table_info({table})")]
        df[[c for c in cols if c in df.columns]].to_sql(table, con, if_exists="append", index=False)
        print(f"loaded {table:24s} {len(df):5d} rows")

    # 3. Create the views
    con.executescript((SQL / "02_views.sql").read_text(encoding="utf-8"))

    # 4. Save every view as CSV
    RESULTS.mkdir(parents=True, exist_ok=True)
    for view in VIEWS:
        df = pd.read_sql(f"SELECT * FROM {view}", con)
        df.to_csv(RESULTS / f"{view}.csv", index=False)
        print(f"view   {view:24s} {len(df):5d} rows")

    print("\nTop 10 of the scorecard:")
    print(pd.read_sql("SELECT score_rank, bank_name, td_6m_pct, dr_success_6m_pct, "
                      "td_change_vs_prev_6m, reliability_score FROM v_scorecard LIMIT 10", con)
          .to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
