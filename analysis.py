"""Shared calculations for the answers, dashboard, and report."""

import numpy as np
import pandas as pd
from scipy import stats
from common import (
    ASSIGNMENT_FILE,
    CITY_NAMES,
    CUSTOMERS_FILE,
    HOUR_BANDS,
    LAUNCH_DATE,
    NIGHT_BAND,
    ORDERS_FILE,
    STORES_FILE,
    add_analysis_columns,
    add_margin,
    load_costs,
    load_orders,
)


def get_analysis_data():
    # Load cleaned orders and prepare linked refunds for the report answers.
    orders = add_analysis_columns(load_orders())
    delivered = orders.loc[orders["status"].eq("DELIVERED")].copy()
    delivered = add_margin(delivered)
    launch_orders = delivered.loc[delivered["since_launch"]].copy()
    night_orders = launch_orders.loc[launch_orders["is_night"]].copy()
    day_orders = launch_orders.loc[~launch_orders["is_night"]].copy()
    refunds = orders.loc[orders["status"].eq("REFUNDED")].copy()
    refunds["original_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    original_orders = delivered[["order_id", "created_at", "is_night", "city"]].rename(
        columns={
            "order_id": "original_order_id",
            "created_at": "original_created_at",
            "is_night": "original_is_night",
            "city": "original_city",
        }
    )
    refunds = refunds.merge(original_orders, on="original_order_id", how="left")
    refunds["since_launch"] = refunds["original_created_at"] >= LAUNCH_DATE
    launch_refunds = refunds.loc[refunds["since_launch"]].copy()
    return orders, delivered, launch_orders, night_orders, day_orders, launch_refunds


def get_data_quality():
    # Count raw problems and show how many rows remain after each cleaning step.
    raw = pd.read_csv(ORDERS_FILE)
    deduplicated = raw.drop_duplicates("order_id", keep="first")
    clean = load_orders()
    raw_city = raw["city"].astype(str)
    clean_city = clean["city"].astype(str)
    normalized_city = raw_city.str.strip().str.lower().map(CITY_NAMES).fillna(raw_city.str.strip())
    normalized_clean_city = clean_city.str.strip().str.lower().map(CITY_NAMES).fillna(clean_city.str.strip())
    raw_utc = raw["created_at"].astype(str).str.endswith("Z")
    clean_utc = clean["created_at"].astype(str).str.endswith("Z")
    return {
        "raw_rows": len(raw),
        "duplicate_rows": int(raw["order_id"].duplicated().sum()),
        "after_dedup_rows": len(deduplicated),
        "raw_test_rows": int(raw["is_test"].sum()),
        "unique_test_rows": int(deduplicated["is_test"].sum()),
        "clean_rows": len(clean),
        "raw_city_rows_changed": int(raw_city.ne(normalized_city).sum()),
        "clean_city_variants": int(clean_city.ne(normalized_clean_city).sum()),
        "raw_utc_rows": int(raw_utc.sum()),
        "clean_utc_rows": int(clean_utc.sum()),
        "delivered_rows": int(clean["status"].eq("DELIVERED").sum()),
        "non_delivered_rows": int((~clean["status"].eq("DELIVERED")).sum()),
        "refund_rows": int(clean["status"].eq("REFUNDED").sum()),
        "unlinked_refunds": int(orders_refund_unlinked(clean)),
    }


def orders_refund_unlinked(clean):
    # Check whether each refund row points to a delivered order ID.
    delivered_ids = set(clean.loc[clean["status"].eq("DELIVERED"), "order_id"])
    refund_ids = clean.loc[clean["status"].eq("REFUNDED"), "order_id"].str.replace(r"-R$", "", regex=True)
    return int((~refund_ids.isin(delivered_ids)).sum())


def get_margin_by_band_city():
    # Calculate margin per order for every city and local-time band.
    _, delivered, launch_orders, _, _, _ = get_analysis_data()
    stores = pd.read_csv(STORES_FILE)
    cost_sheet, _ = load_costs()
    enabled_stores = stores.loc[stores["night_enabled"].astype(str).str.lower().eq("true")]
    launch_dates = pd.date_range(
        LAUNCH_DATE.normalize(), launch_orders["created_at"].max().normalize(), freq="D"
    )
    city_names = sorted(delivered["city"].dropna().unique())
    rows = []
    for city in city_names:
        city_orders = launch_orders.loc[launch_orders["city"].eq(city)]
        city_store_count = int(enabled_stores["city"].eq(city).sum())
        for band_name, start_hour, end_hour in HOUR_BANDS:
            band_orders = city_orders.loc[city_orders["created_at"].dt.hour.between(start_hour, end_hour - 1)]
            store_cost = 0.0
            if band_name == NIGHT_BAND:
                store_cost = (
                    city_store_count
                    * len(launch_dates)
                    * cost_sheet["night_store_cost_per_store_per_night_inr"]
                )
            order_count = len(band_orders)
            margin_total = band_orders["margin"].sum() - store_cost
            margin_per_order = margin_total / order_count if order_count else np.nan
            rows.append(
                {
                    "city": city,
                    "hour_band": band_name,
                    "orders": order_count,
                    "gmv": band_orders["gmv"].sum(),
                    "margin_per_order": margin_per_order,
                    "store_cost": store_cost,
                }
            )
    return pd.DataFrame(rows)


def mean_difference(first, second):
    # Return a Welch confidence interval and p-value for two user-level means.
    first = np.asarray(first, dtype=float)
    second = np.asarray(second, dtype=float)
    difference = first.mean() - second.mean()
    first_var = first.var(ddof=1) / len(first)
    second_var = second.var(ddof=1) / len(second)
    standard_error = np.sqrt(first_var + second_var)
    first_df = first_var**2 / (len(first) - 1)
    second_df = second_var**2 / (len(second) - 1)
    degrees = (first_var + second_var) ** 2 / (first_df + second_df)
    critical = stats.t.ppf(0.975, degrees)
    test = stats.ttest_ind(first, second, equal_var=False)
    return difference, difference - critical * standard_error, difference + critical * standard_error, float(test.pvalue)


def ratio_group(data, numerator, denominator):
    # Estimate a ratio and its customer-cluster standard error.
    total_denominator = data[denominator].sum()
    estimate = data[numerator].sum() / total_denominator
    influence = data[numerator] - estimate * data[denominator]
    mean_denominator = data[denominator].mean()
    standard_error = influence.std(ddof=1) / np.sqrt(len(data)) / mean_denominator
    return estimate, standard_error


def ratio_difference(first, second):
    # Compare two customer-cluster ratios with a normal confidence interval.
    first_rate, first_error = first
    second_rate, second_error = second
    difference = first_rate - second_rate
    standard_error = np.sqrt(first_error**2 + second_error**2)
    z_score = difference / standard_error
    p_value = 2 * stats.norm.sf(abs(z_score))
    return difference, difference - 1.96 * standard_error, difference + 1.96 * standard_error, float(p_value)


def get_experiment_analysis():
    # Build assigned-user outcomes and check baseline group balance.
    orders, delivered, _, _, _, _ = get_analysis_data()
    assignment = pd.read_csv(ASSIGNMENT_FILE)
    customers = pd.read_csv(CUSTOMERS_FILE)
    night_orders = delivered.loc[delivered["since_launch"] & delivered["is_night"]].copy()
    joined = night_orders.merge(
        assignment[["customer_id", "experiment_group"]], on="customer_id", how="inner"
    )
    group_sizes = assignment.groupby("experiment_group")["customer_id"].nunique()
    per_user = assignment[["customer_id", "experiment_group"]].copy()
    outcomes = joined.groupby("customer_id").agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        margin=("margin", "sum"),
    )
    per_user = per_user.merge(outcomes, on="customer_id", how="left").fillna(
        {"orders": 0, "gmv": 0, "margin": 0}
    )
    per_user["orders"] = per_user["orders"].astype(int)
    groups = {
        name: per_user.loc[per_user["experiment_group"].eq(name)].copy()
        for name in ["free_delivery", "control"]
    }
    converted = {name: int(group["orders"].gt(0).sum()) for name, group in groups.items()}
    conversion = {name: converted[name] / len(groups[name]) for name in groups}
    conversion_diff = conversion["free_delivery"] - conversion["control"]
    conversion_se = np.sqrt(
        conversion["free_delivery"] * (1 - conversion["free_delivery"]) / len(groups["free_delivery"])
        + conversion["control"] * (1 - conversion["control"]) / len(groups["control"])
    )
    conversion_z = conversion_diff / conversion_se
    conversion_result = (
        conversion_diff,
        conversion_diff - 1.96 * conversion_se,
        conversion_diff + 1.96 * conversion_se,
        float(2 * stats.norm.sf(abs(conversion_z))),
    )
    frequency_result = mean_difference(groups["free_delivery"]["orders"], groups["control"]["orders"])
    frequency = {name: group["orders"].mean() for name, group in groups.items()}
    lift = (frequency["free_delivery"] / frequency["control"] - 1) * 100
    log_lift_error = np.sqrt(
        groups["free_delivery"]["orders"].var(ddof=1)
        / len(groups["free_delivery"])
        / frequency["free_delivery"] ** 2
        + groups["control"]["orders"].var(ddof=1)
        / len(groups["control"])
        / frequency["control"] ** 2
    )
    lift_ci = (
        (np.exp(np.log(1 + lift / 100) - 1.96 * log_lift_error) - 1) * 100,
        (np.exp(np.log(1 + lift / 100) + 1.96 * log_lift_error) - 1) * 100,
    )
    aov_ratios = {
        name: ratio_group(group, "gmv", "orders") for name, group in groups.items()
    }
    aov_result = ratio_difference(aov_ratios["free_delivery"], aov_ratios["control"])
    margin_ratios = {
        name: ratio_group(group, "margin", "orders") for name, group in groups.items()
    }
    stores = pd.read_csv(STORES_FILE)
    cost_sheet, _ = load_costs()
    launch_start = LAUNCH_DATE.normalize()
    launch_end = delivered.loc[delivered["since_launch"], "created_at"].max().normalize()
    nights = len(pd.date_range(launch_start, launch_end, freq="D"))
    store_count = int(stores["night_enabled"].astype(str).str.lower().eq("true").sum())
    store_cost = nights * store_count * cost_sheet["night_store_cost_per_store_per_night_inr"]
    all_night_count = len(night_orders)
    shared_cost_per_order = store_cost / all_night_count
    margin_rates = {
        name: margin_ratios[name][0] - shared_cost_per_order for name in groups
    }
    margin_result = ratio_difference(margin_ratios["free_delivery"], margin_ratios["control"])

    # Check assignment balance on group size, city, and pre-launch night activity.
    free_count = int(group_sizes["free_delivery"])
    size_p = float(stats.binomtest(free_count, n=len(assignment), p=0.5).pvalue)
    customer_groups = assignment.merge(customers[["customer_id", "city"]], on="customer_id", how="left")
    city_table = pd.crosstab(customer_groups["experiment_group"], customer_groups["city"])
    city_p = float(stats.chi2_contingency(city_table)[1])
    pre_launch = delivered.loc[delivered["created_at"] < LAUNCH_DATE]
    baseline_counts = pre_launch.groupby("customer_id")["order_id"].count()
    baseline = assignment[["customer_id", "experiment_group"]].merge(
        baseline_counts.rename("baseline_orders"), on="customer_id", how="left"
    ).fillna({"baseline_orders": 0})
    baseline_p = float(
        stats.ttest_ind(
            baseline.loc[baseline["experiment_group"].eq("free_delivery"), "baseline_orders"],
            baseline.loc[baseline["experiment_group"].eq("control"), "baseline_orders"],
            equal_var=False,
        ).pvalue
    )

    # Summarize weekly order rates to look for a novelty pattern.
    weekly = joined.groupby(["week", "experiment_group"]).size().unstack(fill_value=0)
    for name in ["free_delivery", "control"]:
        if name not in weekly:
            weekly[name] = 0
        weekly[name] = weekly[name] / group_sizes[name]
    weekly["lift_percent"] = (weekly["free_delivery"] / weekly["control"] - 1) * 100
    weekly = weekly.reset_index()
    last_weeks_average = float(weekly["lift_percent"].tail(3).mean())
    return {
        "assignment": assignment,
        "group_sizes": group_sizes,
        "conversion": conversion,
        "conversion_diff": conversion_result,
        "frequency": frequency,
        "frequency_diff": frequency_result,
        "lift": lift,
        "lift_ci": lift_ci,
        "aov": {name: aov_ratios[name][0] for name in aov_ratios},
        "aov_diff": aov_result,
        "margin": margin_rates,
        "margin_diff": margin_result,
        "randomization": {
            "size_p": size_p,
            "city_p": city_p,
            "baseline_p": baseline_p,
            "baseline_mean": baseline.groupby("experiment_group")["baseline_orders"].mean(),
        },
        "weekly": weekly,
        "first_week_lift": float(weekly["lift_percent"].iloc[0]),
        "last_three_week_lift": last_weeks_average,
        "night_orders": night_orders,
    }


def get_answers():
    # Calculate all 12 answers from the cleaned project tables.
    orders, delivered, launch_orders, night, day, refunds = get_analysis_data()
    stores = pd.read_csv(STORES_FILE)
    cost_sheet, _ = load_costs()
    city_gmv = launch_orders.groupby("city")["gmv"].sum()
    city_refunds = refunds.groupby("original_city")["gmv"].sum()
    city_net_gmv = city_gmv.add(city_refunds, fill_value=0).sort_values(ascending=False)
    night_refunds = refunds.loc[refunds["original_is_night"], "gmv"].sum()
    day_refunds = refunds.loc[~refunds["original_is_night"], "gmv"].sum()
    enabled_stores = stores.loc[stores["night_enabled"].astype(str).str.lower().eq("true")]
    launch_dates = pd.date_range(
        LAUNCH_DATE.normalize(), launch_orders["created_at"].max().normalize(), freq="D"
    )
    store_cost = (
        len(launch_dates)
        * len(enabled_stores)
        * cost_sheet["night_store_cost_per_store_per_night_inr"]
    )
    night_margin = (night["margin"].sum() - store_cost) / len(night)
    night_by_store = night.merge(
        enabled_stores[["store_id", "city"]], on="store_id", suffixes=("", "_store")
    )
    night_by_store["city"] = night_by_store["city_store"]
    city_store_cost = (
        enabled_stores.groupby("city").size()
        * len(launch_dates)
        * cost_sheet["night_store_cost_per_store_per_night_inr"]
    )
    city_margin_total = night_by_store.groupby("city")["margin"].sum().sub(city_store_cost, fill_value=0)
    city_margin_count = night_by_store.groupby("city")["order_id"].count()
    city_margin = (city_margin_total / city_margin_count).dropna().sort_values()
    repeat_counts = night.groupby("customer_id")["order_id"].count()
    raw = pd.read_csv(ORDERS_FILE, usecols=["order_id", "created_at"])
    experiment = get_experiment_analysis()
    return {
        "delivered_count": int(delivered.shape[0]),
        "net_gmv_by_city": city_net_gmv,
        "night_share": len(night) / len(launch_orders),
        "night_aov": night["gmv"].mean(),
        "day_aov": day["gmv"].mean(),
        "night_on_time": night["delivered_minutes"].le(night["promised_minutes"]).mean(),
        "day_on_time": day["delivered_minutes"].le(day["promised_minutes"]).mean(),
        "night_margin": night_margin,
        "day_margin": day["margin"].mean(),
        "lowest_city": city_margin.index[0],
        "lowest_city_margin": city_margin.iloc[0],
        "night_repeat_rate": repeat_counts.ge(2).mean(),
        "night_refund_rate": abs(night_refunds) / night["gmv"].sum(),
        "day_refund_rate": abs(day_refunds) / day["gmv"].sum(),
        "duplicate_rows": int(raw["order_id"].duplicated().sum()),
        "utc_rows": int(raw["created_at"].astype(str).str.endswith("Z").sum()),
        "experiment": experiment,
        "raw_rows": len(raw),
    }
