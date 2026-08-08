import streamlit as st
import plotly.express as px
from db import init_db, load_year_bills, save_year_bills, load_persons, save_persons, YEARS, MONTHS, format_compact

st.set_page_config(page_title="Electricity Bills Summary", layout="wide", page_icon="⚡")

init_db()

# Let metric values wrap instead of being cut off with "..." on narrow columns
st.markdown("""
<style>
div[data-testid="stMetricValue"] {
    white-space: normal;
    overflow-wrap: break-word;
    line-height: 1.2;
}
</style>
""", unsafe_allow_html=True)

st.title("⚡ Electricity Bills Summary")
st.caption("Edit units, amount and person count below — changes are saved automatically to the database.")
st.info("📈 Check the **Monthly Trends** and **Yearly Comparison** pages in the sidebar for charts and insights.")

tabs = st.tabs([str(y) for y in YEARS])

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

        if not edited_df.equals(current_df):
            save_year_bills(year, edited_df)

        display_df = edited_df.copy()
        display_df["Units per Person"] = (display_df["Total Units"] / persons).round(2)
        display_df["Amount per Person"] = (display_df["Total Amount"] / persons).round(2)

        st.markdown("**Calculated per-person details**")
        st.dataframe(display_df, hide_index=True, use_container_width=True)

        total_units = edited_df["Total Units"].sum()
        total_amount = edited_df["Total Amount"].sum()

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Units (Year)", f"{total_units:,.0f}")
        m2.metric("Total Amount (Year)", format_compact(total_amount, "Rs. "), help=f"Rs. {total_amount:,.2f}")
        m3.metric("Units / Person (Year)", f"{(total_units / persons):,.2f}")
        m4.metric("Amount / Person (Year)", format_compact(total_amount / persons, "Rs. "),
                   help=f"Rs. {(total_amount / persons):,.2f}")

        # Quick preview chart - correctly ordered months, with values on top
        fig = px.bar(
            display_df, x="Month", y="Total Amount",
            text="Total Amount",
            category_orders={"Month": MONTHS},
            title=f"{year} — Total Amount by Month",
        )
        fig.update_traces(texttemplate="%{text:,.0f}", textposition="outside")
        fig.update_layout(yaxis_title="Total Amount (Rs.)", uniformtext_minsize=8)
        st.plotly_chart(fig, use_container_width=True)
