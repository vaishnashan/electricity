import pandas as pd
import plotly.express as px
import streamlit as st

from db import (
    MONTHS, database_bytes, format_compact, get_years, init_db, load_history,
    load_persons, load_year_bills, save_month_bill, save_persons, save_year_bills,
)
from ui import footer, hero, inject_styles, insight, section, sidebar_navigation, style_chart


st.set_page_config(
    page_title="Electricity Intelligence", page_icon="⚡", layout="wide",
    initial_sidebar_state="expanded",
)
init_db()
inject_styles()
sidebar_navigation("overview")

years = get_years()
latest_year = max(years)

with st.sidebar:
    st.divider()
    st.markdown('<div class="nav-label">Data protection</div>', unsafe_allow_html=True)
    st.caption("Keep an offline copy after important changes.")
    st.download_button(
        "Download database", database_bytes(), "electricity_bills_backup.db",
        "application/x-sqlite3", width="stretch",
    )

hero(
    "Electricity, made measurable.",
    "A focused view of consumption, bill value, and per-person performance—with reliable monthly record management.",
)

overview_tab, manage_tab = st.tabs(["Overview", "Manage records"])

with overview_tab:
    filter_left, filter_right = st.columns([4, 1])
    with filter_left:
        section("Performance snapshot", "Comparable operational indicators for the selected reporting year.")
    with filter_right:
        selected_year = st.selectbox("Reporting year", years, index=len(years) - 1)

    df = load_year_bills(selected_year)
    persons = load_persons(selected_year)
    active = df[(df["Total Units"] > 0) | (df["Total Amount"] > 0)].copy()
    active_months = len(active)
    total_units = float(active["Total Units"].sum())
    total_amount = float(active["Total Amount"].sum())
    average_rate = total_amount / total_units if total_units else 0

    prior_year = selected_year - 1 if selected_year - 1 in years else None
    prior_units = prior_amount = 0.0
    if prior_year and active_months:
        prior_period = load_year_bills(prior_year).iloc[:active_months]
        prior_units = float(prior_period["Total Units"].sum())
        prior_amount = float(prior_period["Total Amount"].sum())
    unit_delta = ((total_units / prior_units) - 1) * 100 if prior_units else None
    amount_delta = ((total_amount / prior_amount) - 1) * 100 if prior_amount else None

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(
        "Total consumption", f"{total_units:,.0f} units",
        f"{unit_delta:+.1f}% vs {prior_year}" if unit_delta is not None else None,
        delta_color="off",
    )
    m2.metric(
        "Total bill value", format_compact(total_amount, "Rs. "),
        f"{amount_delta:+.1f}% vs {prior_year}" if amount_delta is not None else None,
        delta_color="off",
        help=f"Rs. {total_amount:,.2f}",
    )
    m3.metric("Average unit rate", f"Rs. {average_rate:,.2f}", help="Total amount divided by total units")
    m4.metric("Data completeness", f"{active_months} of 12", f"{active_months / 12:.0%} recorded", delta_color="off")

    st.write("")
    chart_col, insight_col = st.columns([2.15, 1], gap="large")
    with chart_col:
        with st.container(border=True):
            section("Monthly performance", "Switch between bill value and electricity consumption.")
            metric_view = st.segmented_control(
                "Chart metric", ["Bill amount", "Consumption"], default="Bill amount",
                label_visibility="collapsed",
            )
            if active.empty:
                st.info("No records are available for this reporting year.")
            else:
                value_col = "Total Amount" if metric_view == "Bill amount" else "Total Units"
                color_scale = ["#DBEAFE", "#3B82F6", "#1E3A8A"]
                fig = px.bar(
                    active, x="Month", y=value_col, color=value_col,
                    color_continuous_scale=color_scale, category_orders={"Month": MONTHS},
                )
                fig.update_traces(
                    marker_line_width=0, hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>",
                )
                fig.update_layout(coloraxis_showscale=False, height=390)
                st.plotly_chart(
                    style_chart(fig, "Amount (Rs.)" if value_col == "Total Amount" else "Units"),
                    width="stretch", config={"displayModeBar": False},
                )
    with insight_col:
        with st.container(border=True):
            section("Operational notes", "Useful context from the recorded period.")
            if active.empty:
                st.caption("Insights appear once records are added.")
            else:
                peak_amount_row = active.loc[active["Total Amount"].idxmax()]
                peak_units_row = active.loc[active["Total Units"].idxmax()]
                latest_row = active.iloc[-1]
                insight("Highest bill", f"{peak_amount_row['Month']} · Rs. {peak_amount_row['Total Amount']:,.0f}")
                insight("Peak consumption", f"{peak_units_row['Month']} · {peak_units_row['Total Units']:,.0f} units")
                insight("Latest recorded", str(latest_row["Month"]))
                insight("People covered", f"{persons:,}")
                insight("Bill per person", f"Rs. {total_amount / persons:,.2f}")

    with st.expander("Monthly records and per-person breakdown"):
        display = df.copy()
        display["Units / Person"] = (display["Total Units"] / persons).round(2)
        display["Amount / Person"] = (display["Total Amount"] / persons).round(2)
        st.dataframe(display, hide_index=True, width="stretch")

with manage_tab:
    section("Record management", "Add one bill quickly or review an entire reporting year.")
    with st.container(border=True):
        section("Monthly entry", "Existing year/month combinations are updated safely—never duplicated.")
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
        state = "Existing record—saving will update this month." if existing_units or existing_amount else "Empty period—ready for a new bill."
        st.markdown(f'<div class="record-state">{state}</div>', unsafe_allow_html=True)

        with st.form(f"bill_form_{entry_year}_{entry_month}"):
            f1, f2, f3 = st.columns(3)
            with f1:
                units = st.number_input("Total units", min_value=0.0, value=existing_units, step=1.0, format="%.0f")
            with f2:
                amount = st.number_input("Total amount (Rs.)", min_value=0.0, value=existing_amount, step=0.01, format="%.2f")
            with f3:
                people = st.number_input("People covered", min_value=1, value=int(existing_persons), step=1)
            save = st.form_submit_button("Save monthly bill", type="primary", width="stretch")
        if save:
            save_month_bill(entry_year, entry_month, units, amount)
            save_persons(entry_year, people)
            st.success(f"Saved {entry_month} {entry_year}: {units:,.0f} units · Rs. {amount:,.2f}")

    st.write("")
    with st.expander("Advanced: edit a full year"):
        edit_years = get_years()
        edit_year = st.selectbox("Year to edit", edit_years, index=len(edit_years) - 1, key="edit_year")
        current_df = load_year_bills(edit_year)
        edited_df = st.data_editor(
            current_df,
            column_config={
                "Month": st.column_config.TextColumn(disabled=True),
                "Total Units": st.column_config.NumberColumn(min_value=0, step=1, format="%.0f"),
                "Total Amount": st.column_config.NumberColumn(min_value=0, step=0.01, format="%.2f"),
            },
            disabled=["Month"], hide_index=True, width="stretch", key=f"editor_{edit_year}",
        )
        save_col, export_col = st.columns([1, 3])
        with save_col:
            if st.button("Save year", type="primary", width="stretch"):
                save_year_bills(edit_year, edited_df)
                st.success(f"Saved all {edit_year} changes.")
        with export_col:
            st.download_button(
                "Export year as CSV", edited_df.to_csv(index=False).encode("utf-8"),
                f"electricity_bills_{edit_year}.csv", "text/csv",
            )

    with st.expander("Audit trail"):
        history = load_history()
        if history.empty:
            st.caption("New edits will appear here.")
        else:
            st.dataframe(history, hide_index=True, width="stretch")

footer()
