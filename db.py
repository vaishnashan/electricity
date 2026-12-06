import os
import sqlite3
from datetime import datetime, timezone

import pandas as pd


DB_PATH = os.path.join(os.path.dirname(__file__), "electricity_bills.db")
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
YEARS = [2024, 2025, 2026]


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bills (
                year INTEGER NOT NULL,
                month TEXT NOT NULL,
                total_units REAL NOT NULL DEFAULT 0 CHECK (total_units >= 0),
                total_amount REAL NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
                PRIMARY KEY (year, month)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS persons (
                year INTEGER PRIMARY KEY,
                total_persons INTEGER NOT NULL DEFAULT 1 CHECK (total_persons > 0)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bill_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                changed_at TEXT NOT NULL,
                year INTEGER NOT NULL,
                month TEXT NOT NULL,
                old_units REAL NOT NULL,
                old_amount REAL NOT NULL,
                new_units REAL NOT NULL,
                new_amount REAL NOT NULL,
                source TEXT NOT NULL DEFAULT 'ui'
            )
        """)
        for year in YEARS:
            _ensure_year(conn, year)


def _ensure_year(conn, year):
    year = int(year)
    for month in MONTHS:
        conn.execute(
            "INSERT OR IGNORE INTO bills (year, month, total_units, total_amount) VALUES (?, ?, 0, 0)",
            (year, month),
        )
    conn.execute(
        "INSERT OR IGNORE INTO persons (year, total_persons) VALUES (?, 1)",
        (year,),
    )


def ensure_year(year):
    with get_conn() as conn:
        _ensure_year(conn, year)


def get_years():
    with get_conn() as conn:
        rows = conn.execute("SELECT DISTINCT year FROM bills ORDER BY year").fetchall()
    return [row[0] for row in rows]


def load_year_bills(year):
    with get_conn() as conn:
        df = pd.read_sql_query(
            "SELECT month AS Month, total_units AS 'Total Units', total_amount AS 'Total Amount' "
            "FROM bills WHERE year = ?",
            conn,
            params=(int(year),),
        )
    df["Month"] = pd.Categorical(df["Month"], categories=MONTHS, ordered=True)
    df = df.sort_values("Month").reset_index(drop=True)
    df["Month"] = df["Month"].astype(str)
    return df


def load_all_bills():
    with get_conn() as conn:
        df = pd.read_sql_query(
            "SELECT year AS Year, month AS Month, total_units AS 'Total Units', "
            "total_amount AS 'Total Amount' FROM bills",
            conn,
        )
    df["Month"] = pd.Categorical(df["Month"], categories=MONTHS, ordered=True)
    df = df.sort_values(["Year", "Month"]).reset_index(drop=True)
    df["Month"] = df["Month"].astype(str)
    return df


def save_month_bill(year, month, total_units, total_amount, source="ui"):
    year = int(year)
    if month not in MONTHS:
        raise ValueError("Invalid month")
    units = float(total_units)
    amount = float(total_amount)
    if units < 0 or amount < 0:
        raise ValueError("Units and amount cannot be negative")

    with get_conn() as conn:
        _ensure_year(conn, year)
        previous = conn.execute(
            "SELECT total_units, total_amount FROM bills WHERE year = ? AND month = ?",
            (year, month),
        ).fetchone()
        old_units, old_amount = previous or (0.0, 0.0)
        conn.execute(
            "UPDATE bills SET total_units = ?, total_amount = ? WHERE year = ? AND month = ?",
            (units, amount, year, month),
        )
        if (old_units, old_amount) != (units, amount):
            conn.execute(
                """INSERT INTO bill_history
                   (changed_at, year, month, old_units, old_amount, new_units, new_amount, source)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    datetime.now(timezone.utc).isoformat(), year, month,
                    old_units, old_amount, units, amount, source,
                ),
            )


def save_year_bills(year, df, source="table editor"):
    for _, row in df.iterrows():
        save_month_bill(
            year, row["Month"], row["Total Units"], row["Total Amount"], source,
        )


def load_persons(year):
    with get_conn() as conn:
        result = conn.execute(
            "SELECT total_persons FROM persons WHERE year = ?", (int(year),)
        ).fetchone()
    return result[0] if result else 1


def load_all_persons():
    with get_conn() as conn:
        df = pd.read_sql_query(
            "SELECT year AS Year, total_persons AS Persons FROM persons", conn
        )
    return df.sort_values("Year").reset_index(drop=True)


def save_persons(year, persons):
    persons = int(persons)
    if persons < 1:
        raise ValueError("Persons must be at least 1")
    with get_conn() as conn:
        _ensure_year(conn, year)
        conn.execute(
            """INSERT INTO persons (year, total_persons) VALUES (?, ?)
               ON CONFLICT(year) DO UPDATE SET total_persons = excluded.total_persons""",
            (int(year), persons),
        )


def load_history(limit=25):
    with get_conn() as conn:
        return pd.read_sql_query(
            """SELECT changed_at AS 'Changed (UTC)', year AS Year, month AS Month,
                      old_units AS 'Old Units', new_units AS 'New Units',
                      old_amount AS 'Old Amount', new_amount AS 'New Amount', source AS Source
               FROM bill_history ORDER BY id DESC LIMIT ?""",
            conn,
            params=(int(limit),),
        )


def database_bytes():
    with open(DB_PATH, "rb") as database_file:
        return database_file.read()


def format_compact(value, prefix=""):
    value = float(value)
    sign = "-" if value < 0 else ""
    value = abs(value)
    text = f"{value / 1_000_000:,.2f}M" if value >= 1_000_000 else f"{value:,.2f}"
    return f"{sign}{prefix}{text}"
