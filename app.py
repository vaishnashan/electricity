import pandas as pd
import plotly.express as px
import streamlit as st

from db import (
    MONTHS,
    database_bytes,
    format_compact,
    get_years,
    init_db,
    load_history,
    load_persons,
    load_year_bills,
    save_month_bill,
    save_persons,
    save_year_bills,
)


st.set_page_config(
    page_title="Electricity Hub",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)
init_db()

st.markdown("""
<style>
    .block-container {max-width: 1280px; padding-top: 2rem; padding-bottom: 4rem;}
    [data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.16);}
    .hero {
        padding: 2rem 2.2rem; border-radius: 24px; color: white; margin-bottom: 1.4rem;
        background: linear-gradient(125deg, #0f172a 0%, #1d4ed8 55%, #06b6d4 100%);
        box-shadow: 0 18px 50px rgba(29,78,216,.22);
    }
    .hero .eyebrow {font-size: .8rem; letter-spacing: .16em; text-transform: uppercase; opacity: .75;}
    .hero h1 {margin: .25rem 0 .35rem; font-size: clamp(2rem, 5vw, 3.4rem); line-height: 1.05;}
    .hero p {margin: 0; max-width: 700px; opacity: .88; font-size: 1.05rem;}
    div[data-testid="stMetric"] {
        border: 1px solid rgba(128,128,128,.18); border-radius: 18px; padding: 1rem 1.1rem;
        background: rgba(255,255,255,.035); box-shadow: 0 8px 25px rgba(15,23,42,.05);
    }
    div[data-testid="stMetricValue"] {white-space: normal; overflow-wrap: break-word; line-height: 1.15;}
    .section-note {color: #64748b; margin-top: -.55rem; margin-bottom: 1rem;}
    .status-pill {display:inline-block; padding:.35rem .7rem; border-radius:999px; background:#dcfce7; color:#166534; font-weight:700; font-size:.78rem;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <div class="eyebrow">Electricity operations dashboard</div>
  <h1>Clear bills. Better decisions.</h1>
  <p>Track consumption and cost, update monthly readings, and keep a reliable record for every year.</p>
</div>
""", unsafe_allow_html=True)

years = get_years()
latest_year = max(years)

with st.sidebar:
    st.markdown("## ⚡ Electricity Hub")
    st.caption("Billing and consumption workspace")
    st.markdown('<span class="status-pill">● Database connected</span>', unsafe_allow_html=True)
    st.divider()
    st.markdown("**Data safety**")
    st.caption("Download a database backup after updates, especially when this app is hosted on Streamlit Community Cloud.")
    st.download_button(
        "Download database backup",
        data=database_bytes(),
        file_name="electricity_bills_backup.db",
        mime="application/x-sqlite3",
        width="stretch",
    )

dashboard_tab, manage_tab = st.tabs(["Overview", "Add & manage data"])

with dashboard_tab:
    left, right = st.columns([3, 1])
    with left:
        st.subheader("Performance overview")
        st.markdown('<p class="section-note">A quick view of the selected year.</p>', unsafe_allow_html=True)
    with right:
        selected_year = st.selectbox("Reporting year", years, index=len(years) - 1)

    df = load_year_bills(selected_year)
    persons = load_persons(selected_year)
    active = df[(df["Total Units"] > 0) | (df["Total Amount"] > 0)]
    total_units = df["Total Units"].sum()
    total_amount = df["Total Amount"].sum()
    average_rate = total_amount / total_units if total_units else 0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total units", f"{total_units:,.0f}")
    m2.metric("Total amount", format_compact(total_amount, "Rs. "), help=f"Rs. {total_amount:,.2f}")
    m3.metric("Average rate", f"Rs. {average_rate:,.2f}", help="Amount divided by units")
    m4.metric("Months recorded", f"{len(active)} / 12")

    chart_df = active.copy()
    if chart_df.empty:
        st.info("No bills have been recorded for this year yet.")
    else:
        chart_df["Rate per Unit"] = chart_df["Total Amount"] / chart_df["Total Units"].replace(0, pd.NA)
        c1, c2 = st.columns([1.7, 1])
        with c1:
            fig = px.bar(
                chart_df,
                x="Month",
                y="Total Amount",
                color="Total Amount",
                color_continuous_scale=["#bfdbfe", "#2563eb", "#0f172a"],
                category_orders={"Month": MONTHS},
                title=f"{selected_year} monthly bill value",
            )
            fig.update_traces(hovertemplate="%{x}<br>Rs. %{y:,.2f}<extra></extra>")
            fig.update_layout(coloraxis_showscale=False, yaxis_title="Amount (Rs.)", xaxis_title=None)
            st.plotly_chart(fig, width="stretch")
        with c2:
            st.markdown("#### Year snapshot")
            st.metric("People", f"{persons:,}")
            st.metric("Units per person", f"{total_units / persons:,.2f}")
            st.metric("Amount per person", f"Rs. {total_amount / persons:,.2f}")

    with st.expander("View monthly records"):
        display = df.copy()
        display["Units / Person"] = (display["Total Units"] / persons).round(2)
        display["Amount / Person"] = (display["Total Amount"] / persons).round(2)
        st.dataframe(display, hide_index=True, width="stretch")

with manage_tab:
    st.subheader("Add or update a monthly bill")
    st.markdown('<p class="section-note">Choose a period, verify the existing values, then save. Re-saving a month updates it instead of creating a duplicate.</p>', unsafe_allow_html=True)

    picker1, picker2 = st.columns(2)
    with picker1:
        entry_year = st.number_input("Year", min_value=2024, max_value=2100, value=latest_year, step=1)
    with picker2:
        entry_month = st.selectbox("Month", MONTHS)

    existing_df = load_year_bills(entry_year)
    existing_row = existing_df[existing_df["Month"] == entry_month]
    existing_units = float(existing_row["Total Units"].iloc[0]) if not existing_row.empty else 0.0
    existing_amount = float(existing_row["Total Amount"].iloc[0]) if not existing_row.empty else 0.0
    existing_persons = load_persons(entry_year)

    with st.form(f"bill_form_{entry_year}_{entry_month}"):
        f1, f2, f3 = st.columns(3)
        with f1:
            units = st.number_input("Total units", min_value=0.0, value=existing_units, step=1.0, format="%.0f")
        with f2:
            amount = st.number_input("Total amount (Rs.)", min_value=0.0, value=existing_amount, step=0.01, format="%.2f")
        with f3:
            people = st.number_input("People in this year", min_value=1, value=int(existing_persons), step=1)
        save = st.form_submit_button("Save monthly bill", type="primary", width="stretch")

    if save:
        save_month_bill(entry_year, entry_month, units, amount)
        save_persons(entry_year, people)
        st.success(f"Saved {entry_month} {entry_year}: {units:,.0f} units and Rs. {amount:,.2f}.")
        st.rerun()

    st.divider()
    st.subheader("Edit a full year")
    edit_year = st.selectbox("Year to edit", get_years(), index=len(get_years()) - 1, key="edit_year")
    current_df = load_year_bills(edit_year)
    edited_df = st.data_editor(
        current_df,
        column_config={
            "Month": st.column_config.TextColumn(disabled=True),
            "Total Units": st.column_config.NumberColumn(min_value=0, step=1, format="%.0f"),
            "Total Amount": st.column_config.NumberColumn(min_value=0, step=0.01, format="%.2f"),
        },
        disabled=["Month"],
        hide_index=True,
        width="stretch",
        key=f"editor_{edit_year}",
    )
    action1, action2 = st.columns([1, 3])
    with action1:
        if st.button("Save table changes", type="primary", width="stretch"):
            save_year_bills(edit_year, edited_df)
            st.success(f"Saved all changes for {edit_year}.")
            st.rerun()
    with action2:
        st.download_button(
            "Download year as CSV",
            data=edited_df.to_csv(index=False).encode("utf-8"),
            file_name=f"electricity_bills_{edit_year}.csv",
            mime="text/csv",
        )

    with st.expander("Recent change history"):
        history = load_history()
        if history.empty:
            st.caption("Change tracking starts with the next saved update.")
        else:
            st.dataframe(history, hide_index=True, width="stretch")
