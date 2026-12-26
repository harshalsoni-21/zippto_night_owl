"""A small, filterable Streamlit dashboard for Zippto Night Owl."""

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from common import (
    ASSIGNMENT_FILE,
    CUSTOMERS_FILE,
    GREEN,
    HOUR_BANDS,
    INDIGO,
    LAUNCH_DATE,
    NIGHT_BAND,
    ORANGE,
    RED,
    STORES_FILE,
    add_analysis_columns,
    add_margin,
    load_costs,
    load_orders,
)

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")


@st.cache_data
def get_data():
    # Load cleaned orders, assignments, stores, and raw cleaning counts.
    all_orders = add_analysis_columns(load_orders())
    delivered = all_orders.loc[all_orders["status"].eq("DELIVERED")].copy()
    delivered = add_margin(delivered)
    assignments = pd.read_csv(ASSIGNMENT_FILE)
    customers = pd.read_csv(CUSTOMERS_FILE)
    stores = pd.read_csv(STORES_FILE)
    return all_orders, delivered, assignments, customers, stores


def money(value):
    # Format rupee values for the cards and charts.
    return f"₹{value:,.2f}"


def add_chart_layout(figure, x_title, y_title):
    # Use short axis labels and a light chart background.
    figure.update_layout(
        title_font_size=18,
        xaxis_title=x_title,
        yaxis_title=y_title,
        legend_title_text="",
        margin=dict(l=10, r=10, t=55, b=10),
        plot_bgcolor="white",
        paper_bgcolor="white",
    )
    figure.update_xaxes(showgrid=False)
    figure.update_yaxes(gridcolor="#E5E7EB", zerolinecolor="#9CA3AF")
    return figure


def get_filter_rows(delivered, assignments, cities, bands, weeks, group_name):
    # Apply the same city, hour, week, and experiment filters to every tab.
    rows = delivered.loc[delivered["since_launch"]].copy()
    rows = rows.loc[
        rows["city"].isin(cities)
        & rows["hour_band"].isin(bands)
        & rows["week"].isin(weeks)
    ]
    if group_name != "All groups":
        group_customers = assignments.loc[
            assignments["experiment_group"].eq(group_name), "customer_id"
        ]
        rows = rows.loc[rows["customer_id"].isin(group_customers)]
    return rows


def get_store_cost(stores, selected_cities, selected_weeks, all_delivered):
    # Count enabled store-nights even when no selected order was placed.
    enabled = stores.loc[
        stores["night_enabled"].astype(str).str.lower().eq("true")
        & stores["city"].isin(selected_cities)
    ]
    date_max = all_delivered.loc[all_delivered["since_launch"], "created_at"].max().normalize()
    calendar = pd.date_range(LAUNCH_DATE.normalize(), date_max, freq="D")
    calendar_frame = pd.DataFrame({"date": calendar})
    local_dates = calendar_frame["date"].dt.tz_localize(None)
    calendar_frame["week"] = local_dates.dt.to_period("W-SUN").astype(str)
    night_count = int(calendar_frame["week"].isin(selected_weeks).sum())
    cost_sheet, _ = load_costs()
    total_cost = (
        len(enabled)
        * night_count
        * cost_sheet["night_store_cost_per_store_per_night_inr"]
    )
    return total_cost, enabled


def get_filtered_kpis(rows, all_rows, stores, cities, bands, weeks):
    # Calculate the six headline values from the visible filtered orders.
    order_count = len(rows)
    if order_count == 0:
        return 0, 0, 0, 0, 0, 0
    gmv = rows["gmv"].sum()
    night_rows = rows.loc[rows["hour_band"].eq(NIGHT_BAND)]
    if NIGHT_BAND in bands and len(night_rows):
        fixed_cost, _ = get_store_cost(stores, cities, weeks, all_rows)
        all_night = all_rows.loc[
            all_rows["since_launch"]
            & all_rows["city"].isin(cities)
            & all_rows["week"].isin(weeks)
            & all_rows["hour_band"].eq(NIGHT_BAND)
        ]
        if len(all_night):
            fixed_cost = fixed_cost * len(night_rows) / len(all_night)
        else:
            fixed_cost = 0
    else:
        fixed_cost = 0
    margin_per_order = (rows["margin"].sum() - fixed_cost) / order_count
    counts_by_customer = rows.groupby("customer_id")["order_id"].count()
    repeat_rate = counts_by_customer.ge(2).mean()
    on_time = rows["delivered_minutes"].le(rows["promised_minutes"]).mean()
    return order_count, gmv, gmv / order_count, margin_per_order, repeat_rate, on_time


def show_cards(kpis):
    # Show six filtered measures in two rows of three bordered cards.
    labels = ["Orders", "GMV", "Average order value", "Margin per order", "Repeat rate", "On-time"]
    values = [
        f"{kpis[0]:,}",
        money(kpis[1]),
        money(kpis[2]),
        money(kpis[3]),
        f"{kpis[4]:.2%}",
        f"{kpis[5]:.2%}",
    ]
    for start in [0, 3]:
        columns = st.columns(3)
        for column, label, value in zip(columns, labels[start : start + 3], values[start : start + 3]):
            with column:
                with st.container(border=True):
                    st.metric(label, value)


def get_weekly_margin(rows, all_rows, stores, cities, weeks):
    # Subtract allocated night-store cost from each selected week's margin.
    weekly = rows.groupby("week").agg(order_count=("order_id", "count"), margin_sum=("margin", "sum"))
    if weekly.empty:
        return weekly.reset_index()
    if NIGHT_BAND in rows["hour_band"].unique():
        fixed_cost, _ = get_store_cost(stores, cities, weeks, all_rows)
        selected_night = rows.loc[rows["hour_band"].eq(NIGHT_BAND)]
        all_night = all_rows.loc[
            all_rows["since_launch"]
            & all_rows["city"].isin(cities)
            & all_rows["week"].isin(weeks)
            & all_rows["hour_band"].eq(NIGHT_BAND)
        ]
        per_order_store_cost = fixed_cost / len(all_night) if len(all_night) else 0
        weekly_cost = selected_night.groupby("week").size() * per_order_store_cost
        weekly["margin_per_order"] = (
            weekly["margin_sum"] - weekly_cost.reindex(weekly.index).fillna(0)
        ) / weekly["order_count"]
    else:
        weekly["margin_per_order"] = weekly["margin_sum"] / weekly["order_count"]
    return weekly.reset_index()


def show_overview(rows, all_rows, stores, cities, bands, weeks):
    # Compare weekly demand and margin for the current filter selection.
    if rows.empty:
        st.info("No delivered orders match these filters.")
        return
    weekly_orders = rows.groupby("week", as_index=False)["order_id"].count()
    order_chart = px.line(
        weekly_orders,
        x="week",
        y="order_id",
        markers=True,
        title="Delivered orders by week",
        color_discrete_sequence=[INDIGO],
    )
    st.plotly_chart(add_chart_layout(order_chart, "Week", "Orders"), width="stretch")
    if len(weekly_orders):
        delta = weekly_orders["order_id"].iloc[-1] - weekly_orders["order_id"].iloc[0]
        st.caption(f"What this means: orders changed by {delta:+,.0f} from the first to last shown week.")

    # Show contribution margin after the selected share of fixed night costs.
    weekly_margin = get_weekly_margin(rows, all_rows, stores, cities, weeks)
    margin_chart = px.line(
        weekly_margin,
        x="week",
        y="margin_per_order",
        markers=True,
        title="Margin per order by week",
        color_discrete_sequence=[ORANGE],
    )
    margin_chart.update_yaxes(tickprefix="₹")
    st.plotly_chart(add_chart_layout(margin_chart, "Week", "Margin per order (₹)"), width="stretch")
    if len(weekly_margin):
        st.caption(f"What this means: the latest shown weekly margin is {money(weekly_margin['margin_per_order'].iloc[-1])} per order.")

    # Compare filtered margin by city and use red for losses, green for profit.
    city_margin = rows.groupby("city").agg(order_count=("order_id", "count"), margin_sum=("margin", "sum"))
    if NIGHT_BAND in bands:
        fixed_cost, enabled_stores = get_store_cost(stores, cities, weeks, all_rows)
        night_counts = rows.loc[rows["hour_band"].eq(NIGHT_BAND)].groupby("city").size()
        all_night = all_rows.loc[
            all_rows["since_launch"]
            & all_rows["city"].isin(cities)
            & all_rows["week"].isin(weeks)
            & all_rows["hour_band"].eq(NIGHT_BAND)
        ]
        per_order_store_cost = fixed_cost / len(all_night) if len(all_night) else 0
        city_costs = night_counts * per_order_store_cost
        city_margin["margin_sum"] = city_margin["margin_sum"] - city_costs.reindex(city_margin.index).fillna(0)
    city_margin["margin_per_order"] = city_margin["margin_sum"] / city_margin["order_count"]
    city_margin["result"] = np.where(city_margin["margin_per_order"] < 0, "Loss", "Profit")
    city_chart = px.bar(
        city_margin.reset_index(),
        x="city",
        y="margin_per_order",
        color="result",
        color_discrete_map={"Profit": GREEN, "Loss": RED},
        title="Margin per order by city",
    )
    city_chart.update_yaxes(tickprefix="₹")
    st.plotly_chart(add_chart_layout(city_chart, "City", "Margin per order (₹)"), width="stretch")
    if len(city_margin):
        lowest = city_margin["margin_per_order"].idxmin()
        st.caption(f"What this means: {lowest} has the lowest selected margin at {money(city_margin.loc[lowest, 'margin_per_order'])}.")


def show_experiment(rows, assignments, customers, cities, group_name):
    # Show group frequency and weekly lift for the selected experiment slice.
    rows = rows.loc[rows["hour_band"].eq(NIGHT_BAND)]
    if rows.empty:
        st.info(f"Select the {NIGHT_BAND} hour band to see the night-delivery experiment.")
        return
    rows = rows.merge(
        assignments[["customer_id", "experiment_group"]], on="customer_id", how="inner"
    )
    city_customers = customers.loc[customers["city"].isin(cities), "customer_id"]
    selected_assignments = assignments.loc[assignments["customer_id"].isin(city_customers)]
    assigned_users = selected_assignments.groupby("experiment_group")["customer_id"].nunique()
    group_orders = rows.groupby("customer_id").size().rename("night_orders").reset_index()
    tagged = selected_assignments[["customer_id", "experiment_group"]].merge(
        group_orders, on="customer_id", how="left"
    ).fillna({"night_orders": 0})
    tagged["night_orders"] = tagged["night_orders"].astype(int)
    group_rates = tagged.groupby("experiment_group")["night_orders"].sum() / assigned_users
    chart_rows = pd.DataFrame(
        {
            "Group": ["Free delivery", "Control"],
            "Orders per assigned user": [group_rates.get("free_delivery", 0), group_rates.get("control", 0)],
        }
    )
    if group_name != "All groups":
        chart_rows = chart_rows.loc[
            chart_rows["Group"].eq("Free delivery" if group_name == "free_delivery" else "Control")
        ]
    rate_chart = px.bar(
        chart_rows,
        x="Group",
        y="Orders per assigned user",
        color="Group",
        color_discrete_map={"Free delivery": INDIGO, "Control": ORANGE},
        title="Night orders per assigned user",
    )
    st.plotly_chart(add_chart_layout(rate_chart, "Experiment group", "Orders per user"), width="stretch")
    if group_name == "All groups":
        lift = (group_rates["free_delivery"] / group_rates["control"] - 1) * 100
        st.caption(f"What this means: free delivery has {lift:.2f}% more selected night orders per assigned user.")

    # Compare weekly rates using all assigned users as each denominator.
    weekly = rows.groupby(["week", "experiment_group"]).size().unstack(fill_value=0)
    for group in ["free_delivery", "control"]:
        if group not in weekly:
            weekly[group] = 0
        weekly[group] = weekly[group] / assigned_users[group]
    weekly["lift"] = (weekly["free_delivery"] / weekly["control"] - 1) * 100
    weekly = weekly.reset_index()
    lift_chart = px.line(
        weekly,
        x="week",
        y="lift",
        markers=True,
        title="Weekly lift for free delivery",
        color_discrete_sequence=[ORANGE],
    )
    lift_chart.update_yaxes(ticksuffix="%")
    st.plotly_chart(add_chart_layout(lift_chart, "Week", "Lift (%)"), width="stretch")
    if len(weekly):
        st.caption(f"What this means: the latest shown weekly lift is {weekly['lift'].iloc[-1]:.2f}%.")


def show_drill_down(rows):
    # Keep the order-level table and a simple next-week forecast.
    st.subheader("Order details")
    st.dataframe(
        rows[["order_id", "created_at", "city", "hour_band", "week", "gmv", "discount", "delivery_fee", "margin"]]
        .sort_values("created_at", ascending=False),
        width="stretch",
        hide_index=True,
    )
    weekly = rows.groupby("week")["order_id"].count().reset_index()
    if len(weekly) >= 2:
        weekly["week_number"] = range(len(weekly))
        slope, intercept = np.polyfit(weekly["week_number"], weekly["order_id"], 1)
        forecast = max(0, slope * len(weekly) + intercept)
        st.subheader("Simple next-week forecast")
        st.metric("Estimated orders", f"{forecast:,.0f}")
        st.caption("What this means: this straight-line estimate can miss seasonal changes.")


def main():
    # Collect the four requested filters and apply them to all tabs.
    _, delivered, assignments, customers, stores = get_data()
    st.title("Zippto Night Owl")
    st.caption("Night delivery performance and free-delivery experiment")
    city_options = sorted(delivered["city"].dropna().unique().tolist())
    week_options = sorted(delivered.loc[delivered["since_launch"], "week"].unique().tolist())
    band_options = [band[0] for band in HOUR_BANDS]
    cities = st.sidebar.multiselect("City", city_options, default=city_options)
    bands = st.sidebar.multiselect("Hour band", band_options, default=band_options)
    weeks = st.sidebar.multiselect("Week", week_options, default=week_options)
    group_label = st.sidebar.selectbox("Experiment group", ["All groups", "Free delivery", "Control"])
    group_name = {"All groups": "All groups", "Free delivery": "free_delivery", "Control": "control"}[group_label]
    rows = get_filter_rows(delivered, assignments, cities, bands, weeks, group_name)
    experiment_rows = get_filter_rows(delivered, assignments, cities, bands, weeks, "All groups")

    # Display orders, value, unit economics, repeat behavior, and service quality.
    show_cards(get_filtered_kpis(rows, delivered, stores, cities, bands, weeks))
    overview_tab, experiment_tab, drill_tab = st.tabs(["Overview", "Experiment", "Drill-down"])
    with overview_tab:
        show_overview(rows, delivered, stores, cities, bands, weeks)
    with experiment_tab:
        show_experiment(experiment_rows, assignments, customers, cities, group_name)
    with drill_tab:
        show_drill_down(rows)


if __name__ == "__main__":
    main()
