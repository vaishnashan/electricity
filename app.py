import streamlit as st
import pandas as pd
import sqlite3
import os

st.set_page_config(page_title="Electricity Bills Summary", layout="wide")

DB_PATH = os.path.join(os.path.dirname(__file__), "electricity_bills.db")

MONTHS = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]

YEARS = [2024, 2025, 2026]


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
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


def save_persons(year, persons):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "UPDATE persons SET total_persons = ? WHERE year = ?",
        (int(persons), year),
    )
    conn.commit()
    conn.close()


init_db()

# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
st.title("⚡ Electricity Bills Summary")
st.caption("Edit units, amount and person count below — changes are saved automatically to the database.")

tabs = st.tabs([str(y) for y in YEARS])

yearly_summary = []

for tab, year in zip(tabs, YEARS):
    with tab:
        col1, col2 = st.columns([1, 3])
        with col1:
            saved_persons = load_persons(year)
            persons_input = st.number_input(
                f"Total persons in {year}",
                min_value=1,
                value=saved_persons,
                step=1,
                key=f"persons_{year}",
            )
            if persons_input != saved_persons:
                save_persons(year, persons_input)

        persons = persons_input

        st.markdown("**Monthly bills** (edit Units / Amount directly in the table)")
        current_df = load_year_bills(year)
        edited_df = st.data_editor(
            current_df,
            column_config={
                "Month": st.column_config.TextColumn(disabled=True),
                "Total Units": st.column_config.NumberColumn(min_value=0, step=1),
                "Total Amount": st.column_config.NumberColumn(min_value=0, step=0.01, format="%.2f"),
            },
            hide_index=True,
            use_container_width=True,
            key=f"editor_{year}",
        )

        # persist any changes back to the database
        if not edited_df.equals(current_df):
            save_year_bills(year, edited_df)

        # Calculate per-person columns
        display_df = edited_df.copy()
        display_df["Units per Person"] = (display_df["Total Units"] / persons).round(2)
        display_df["Amount per Person"] = (display_df["Total Amount"] / persons).round(2)

        st.markdown("**Calculated per-person details**")
        st.dataframe(display_df, hide_index=True, use_container_width=True)

        total_units = edited_df["Total Units"].sum()
        total_amount = edited_df["Total Amount"].sum()

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Units (Year)", f"{total_units:,.0f}")
        m2.metric("Total Amount (Year)", f"Rs. {total_amount:,.2f}")
        m3.metric("Units / Person (Year)", f"{(total_units / persons):,.2f}")
        m4.metric("Amount / Person (Year)", f"Rs. {(total_amount / persons):,.2f}")

        st.bar_chart(display_df.set_index("Month")[["Total Units", "Total Amount"]])

        yearly_summary.append({
            "Year": year,
            "Persons": persons,
            "Total Units": total_units,
            "Total Amount": total_amount,
            "Units per Person": round(total_units / persons, 2),
            "Amount per Person": round(total_amount / persons, 2),
        })

st.divider()
st.subheader("📊 Year-wise Overview")
summary_df = pd.DataFrame(yearly_summary)
st.dataframe(summary_df, hide_index=True, use_container_width=True)
st.bar_chart(summary_df.set_index("Year")[["Amount per Person"]])
