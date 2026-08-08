import sqlite3
import os
import pandas as pd

DB_PATH = os.path.join(os.path.dirname(__file__), "electricity_bills.db")

MONTHS = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]

YEARS = [2024, 2025, 2026]


def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS bills (
            year INTEGER,
            month TEXT,
            total_units REAL DEFAULT 0,
            total_amount REAL DEFAULT 0,
            PRIMARY KEY (year, month)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS persons (
            year INTEGER PRIMARY KEY,
            total_persons INTEGER DEFAULT 1
        )
    """)
    conn.commit()

    for year in YEARS:
        for month in MONTHS:
            cur.execute(
                "INSERT OR IGNORE INTO bills (year, month, total_units, total_amount) VALUES (?, ?, 0, 0)",
                (year, month),
            )
        cur.execute(
            "INSERT OR IGNORE INTO persons (year, total_persons) VALUES (?, 1)",
            (year,),
        )
    conn.commit()
    conn.close()


def load_year_bills(year):
    conn = get_conn()
    df = pd.read_sql_query(
        "SELECT month AS Month, total_units AS 'Total Units', total_amount AS 'Total Amount' "
        "FROM bills WHERE year = ?",
        conn, params=(year,),
    )
    conn.close()
    df["Month"] = pd.Categorical(df["Month"], categories=MONTHS, ordered=True)
    df = df.sort_values("Month").reset_index(drop=True)
    df["Month"] = df["Month"].astype(str)
    return df


def load_all_bills():
    conn = get_conn()
    df = pd.read_sql_query(
        "SELECT year AS Year, month AS Month, total_units AS 'Total Units', "
        "total_amount AS 'Total Amount' FROM bills",
        conn,
    )
    conn.close()
    df["Month"] = pd.Categorical(df["Month"], categories=MONTHS, ordered=True)
    df = df.sort_values(["Year", "Month"]).reset_index(drop=True)
    df["Month"] = df["Month"].astype(str)
    return df


def save_year_bills(year, df):
    conn = get_conn()
    cur = conn.cursor()
    for _, row in df.iterrows():
        cur.execute(
            "UPDATE bills SET total_units = ?, total_amount = ? WHERE year = ? AND month = ?",
            (float(row["Total Units"]), float(row["Total Amount"]), year, row["Month"]),
        )
    conn.commit()
    conn.close()


def load_persons(year):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT total_persons FROM persons WHERE year = ?", (year,))
    result = cur.fetchone()
    conn.close()
    return result[0] if result else 1


def load_all_persons():
    conn = get_conn()
    df = pd.read_sql_query("SELECT year AS Year, total_persons AS Persons FROM persons", conn)
    conn.close()
    return df.sort_values("Year").reset_index(drop=True)


def save_persons(year, persons):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "UPDATE persons SET total_persons = ? WHERE year = ?",
        (int(persons), year),
    )
    conn.commit()
    conn.close()


def format_compact(value, prefix=""):
    """Format only genuinely large numbers (>= 1 million) compactly
    (e.g. 10,091,437.83 -> 10.09M) so they fit inside st.metric widgets
    without being cut off with '...'. Smaller values keep full precision."""
    value = float(value)
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000:
        text = f"{value / 1_000_000:,.2f}M"
    else:
        text = f"{value:,.2f}"
    return f"{sign}{prefix}{text}"
