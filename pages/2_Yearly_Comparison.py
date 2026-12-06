import calendar
import streamlit as st
import pandas as pd
import plotly.express as px
from db import init_db, load_all_bills, load_all_persons, MONTHS
from ui import footer, hero, inject_styles, sidebar_navigation, style_chart

st.set_page_config(page_title="Yearly Comparison", layout="wide", page_icon="📈")
init_db()
inject_styles()
sidebar_navigation("yearly")

hero("Year-over-year intelligence", "Compare annual consumption, cost, people served, and unit-rate performance on one consistent view.")

bills = load_all_bills()
persons_df = load_all_persons()

# ---- Build yearly summary ----
yearly = bills.groupby("Year", as_index=False)[["Total Units", "Total Amount"]].sum()
yearly = yearly.merge(persons_df, on="Year", how="left")
yearly["Units per Person"] = (yearly["Total Units"] / yearly["Persons"]).round(2)
yearly["Amount per Person"] = (yearly["Total Amount"] / yearly["Persons"]).round(2)
yearly["Rate (Rs./Unit)"] = (yearly["Total Amount"] / yearly["Total Units"].replace(0, 1)).round(2)

# ---- Days in year (only counting months that actually have data entered,
# so a still-in-progress year like the current one isn't divided by 365/366
# and doesn't understate the per-day figures) ----
def _days_for_year(year):
    active_months = bills[
        (bills["Year"] == year) & ((bills["Total Units"] > 0) | (bills["Total Amount"] > 0))
    ]["Month"]
    total_days = 0
    for m in active_months:
        month_num = MONTHS.index(m) + 1
        total_days += calendar.monthrange(int(year), month_num)[1]
    return total_days if total_days > 0 else 1

yearly["Days"] = yearly["Year"].apply(_days_for_year)
yearly["Units per Person/Day"] = (yearly["Units per Person"] / yearly["Days"]).round(2)
yearly["Amount per Person/Day"] = (yearly["Amount per Person"] / yearly["Days"]).round(2)

yearly["Year"] = yearly["Year"].astype(str)

st.subheader("Summary table")
display_cols = [
    "Year", "Total Units", "Total Amount", "Persons", "Days",
    "Units per Person", "Units per Person/Day",
    "Amount per Person", "Amount per Person/Day",
    "Rate (Rs./Unit)",
]
st.dataframe(yearly[display_cols], hide_index=True, width="stretch")

c1, c2 = st.columns(2)
with c1:
    fig_units = px.bar(
        yearly, x="Year", y="Total Units", text="Total Units",
        title="Total Units by Year", color_discrete_sequence=["#1f77b4"],
    )
    fig_units.update_traces(texttemplate="%{text:,.0f}", textposition="outside")
    st.plotly_chart(style_chart(fig_units, "Units"), width="stretch", config={"displayModeBar": False})

with c2:
    fig_amount = px.bar(
        yearly, x="Year", y="Total Amount", text="Total Amount",
        title="Total Amount by Year", color_discrete_sequence=["#ff7f0e"],
    )
    fig_amount.update_traces(texttemplate="Rs. %{text:,.0f}", textposition="outside")
    st.plotly_chart(style_chart(fig_amount, "Amount (Rs.)"), width="stretch", config={"displayModeBar": False})

c3, c4 = st.columns(2)
with c3:
    fig_upp = px.bar(
        yearly, x="Year", y="Units per Person", text="Units per Person",
        title="Units per Person by Year", color_discrete_sequence=["#2ca02c"],
    )
    fig_upp.update_traces(texttemplate="%{text:.1f}", textposition="outside")
    st.plotly_chart(style_chart(fig_upp, "Units per person"), width="stretch", config={"displayModeBar": False})

with c4:
    fig_app = px.bar(
        yearly, x="Year", y="Amount per Person", text="Amount per Person",
        title="Amount per Person by Year", color_discrete_sequence=["#d62728"],
    )
    fig_app.update_traces(texttemplate="Rs. %{text:,.0f}", textposition="outside")
    st.plotly_chart(style_chart(fig_app, "Amount per person (Rs.)"), width="stretch", config={"displayModeBar": False})

st.divider()

# ---- Rate trend across years ----
st.subheader("Electricity rate trend (Rs. per unit)")
fig_rate = px.line(
    yearly, x="Year", y="Rate (Rs./Unit)", markers=True, text="Rate (Rs./Unit)",
    title="Average Rate per Unit — Year over Year",
)
fig_rate.update_traces(texttemplate="%{text:.2f}", textposition="top center", line=dict(width=3))
st.plotly_chart(style_chart(fig_rate, "Rs. per unit"), width="stretch", config={"displayModeBar": False})

st.divider()

# ---- Month-by-month comparison across all years (grouped) ----
st.subheader("Month-by-month comparison across years")
metric_choice = st.radio("Metric", ["Total Units", "Total Amount"], horizontal=True)
bills_wide = bills.copy()
bills_wide["Year"] = bills_wide["Year"].astype(str)
fig_grouped = px.bar(
    bills_wide, x="Month", y=metric_choice, color="Year", barmode="group",
    category_orders={"Month": MONTHS},
    title=f"{metric_choice} — Month by Month, All Years",
)
fig_grouped.update_traces(texttemplate="%{y:,.0f}", textposition="outside")
st.plotly_chart(style_chart(fig_grouped, metric_choice, show_legend=True), width="stretch", config={"displayModeBar": False})

st.divider()

# ---- Persons trend ----
st.subheader("Persons per year")
persons_df_disp = persons_df.copy()
persons_df_disp["Year"] = persons_df_disp["Year"].astype(str)
fig_persons = px.bar(
    persons_df_disp, x="Year", y="Persons", text="Persons",
    title="Total Persons by Year", color_discrete_sequence=["#9467bd"],
)
fig_persons.update_traces(texttemplate="%{text}", textposition="outside")
st.plotly_chart(style_chart(fig_persons, "People"), width="stretch", config={"displayModeBar": False})

footer()
