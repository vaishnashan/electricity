import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from db import get_years, init_db, load_year_bills, load_persons, MONTHS
from ui import footer, hero, inject_styles, sidebar_navigation, style_chart

st.set_page_config(page_title="Monthly Trends", layout="wide", page_icon="📊")
init_db()
inject_styles()
sidebar_navigation("monthly")

hero("Monthly performance", "Follow consumption, bill value, per-person impact, and effective unit rates across the year.")

year = st.selectbox("Select year", get_years(), index=len(get_years()) - 1)
df = load_year_bills(year)
persons = load_persons(year)

df["Units per Person"] = (df["Total Units"] / persons).round(2)
df["Amount per Person"] = (df["Total Amount"] / persons).round(2)

# --- Units & Amount side by side, both with data labels & correct month order ---
c1, c2 = st.columns(2)

with c1:
    fig_units = px.bar(
        df, x="Month", y="Total Units", text="Total Units",
        category_orders={"Month": MONTHS},
        title=f"{year} — Total Units by Month", color_discrete_sequence=["#1f77b4"],
    )
    fig_units.update_traces(texttemplate="%{text:,.0f}", textposition="outside")
    st.plotly_chart(style_chart(fig_units, "Units"), width="stretch", config={"displayModeBar": False})

with c2:
    fig_amount = px.bar(
        df, x="Month", y="Total Amount", text="Total Amount",
        category_orders={"Month": MONTHS},
        title=f"{year} — Total Amount by Month", color_discrete_sequence=["#ff7f0e"],
    )
    fig_amount.update_traces(texttemplate="Rs. %{text:,.0f}", textposition="outside")
    st.plotly_chart(style_chart(fig_amount, "Amount (Rs.)"), width="stretch", config={"displayModeBar": False})

st.divider()

# --- Combined units + amount trend line (dual axis) ---
st.subheader("Units vs Amount trend")
fig_dual = go.Figure()
fig_dual.add_trace(go.Bar(
    x=df["Month"], y=df["Total Units"], name="Total Units",
    text=df["Total Units"], texttemplate="%{text:,.0f}", textposition="outside",
    yaxis="y1", marker_color="#1f77b4",
))
fig_dual.add_trace(go.Scatter(
    x=df["Month"], y=df["Total Amount"], name="Total Amount",
    text=df["Total Amount"], texttemplate="Rs. %{text:,.0f}",
    mode="lines+markers+text", textposition="top center",
    yaxis="y2", line=dict(color="#d62728", width=3),
))
fig_dual.update_layout(
    xaxis=dict(categoryorder="array", categoryarray=MONTHS, title="Month"),
    yaxis=dict(title="Total Units"),
    yaxis2=dict(title="Total Amount (Rs.)", overlaying="y", side="right"),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
)
st.plotly_chart(style_chart(fig_dual, show_legend=True), width="stretch", config={"displayModeBar": False})

st.divider()

# --- Per-person view ---
st.subheader(f"Per-person breakdown ({persons} persons)")
fig_pp = px.bar(
    df, x="Month", y=["Units per Person", "Amount per Person"],
    barmode="group", category_orders={"Month": MONTHS},
    title=f"{year} — Per-Person Units & Amount",
)
fig_pp.update_traces(texttemplate="%{y:,.1f}", textposition="outside")
st.plotly_chart(style_chart(fig_pp, show_legend=True), width="stretch", config={"displayModeBar": False})

# --- Cost per unit (efficiency indicator) ---
st.subheader("Cost per unit (Rs. per unit consumed)")
df["Cost per Unit"] = (df["Total Amount"] / df["Total Units"].replace(0, 1)).round(2)
fig_cpu = px.line(
    df, x="Month", y="Cost per Unit", markers=True,
    category_orders={"Month": MONTHS}, title=f"{year} — Rate (Rs./Unit) Trend",
)
fig_cpu.update_traces(text=df["Cost per Unit"], texttemplate="%{text:.2f}", textposition="top center")
st.plotly_chart(style_chart(fig_cpu, "Rs. per unit"), width="stretch", config={"displayModeBar": False})

with st.expander("View raw data"):
    st.dataframe(df, hide_index=True, width="stretch")

footer()
