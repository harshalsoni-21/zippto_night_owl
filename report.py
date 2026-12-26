"""Write README.md from the results calculated by analysis.py."""

from analysis import get_answers, get_data_quality, get_margin_by_band_city
from common import BASE_DIR


def money(value):
    # Format report amounts as Indian rupees.
    return f"₹{value:,.2f}"


def percent(value):
    # Format ratios as percentages.
    return f"{value:.2%}"


def p_value(value):
    # Avoid printing a rounded zero when a p-value is extremely small.
    if value < 1e-300:
        return "<1e-300"
    return f"{value:.4g}"


def p_statement(value):
    # Format p-values as a short statement in the memo.
    if value < 1e-300:
        return "p < 1e-300"
    return f"p = {value:.4g}"


def query_block(query):
    # Keep each answer next to a readable pandas query.
    return f"```python\n{query}\n```"


def build_report():
    # Calculate all report tables from the same source functions as the scripts.
    answers = get_answers()
    quality = get_data_quality()
    margin_table = get_margin_by_band_city()
    experiment = answers["experiment"]
    randomization = experiment["randomization"]
    groups = experiment["group_sizes"]

    # Give the CFO a short decision and three data-backed reasons.
    memo = f"""# Zippto Night Owl project report

## CFO memo

**Decision:** Do not scale free delivery across night orders yet. Keep the offer in a controlled test while the night unit economics are improved.

**Evidence:**

- Night delivery accounts for {percent(answers['night_share'])} of launch-period orders, but its contribution margin is {money(answers['night_margin'])} per order after store-night costs. Day margin is {money(answers['day_margin'])}.
- Free delivery has {experiment['lift']:.2f}% higher night-order frequency per assigned user. The frequency-difference 95% interval is {experiment['frequency_diff'][1]:.4f} to {experiment['frequency_diff'][2]:.4f} orders per assigned user ({p_statement(experiment['frequency_diff'][3])}).
- The estimated free-delivery margin is {money(experiment['margin']['free_delivery'])} per night order, versus {money(experiment['margin']['control'])} for control. The difference interval is {money(experiment['margin_diff'][1])} to {money(experiment['margin_diff'][2])} ({p_statement(experiment['margin_diff'][3])}).

**Risks:** Store-night costs are shared fixed costs allocated across orders. Assignment balance checks can only test observed customer city and pre-launch night activity. Weekly lift also changes over time, so the overall experiment average may not describe a mature offer.

## Data quality

The cleaning script removes duplicate IDs and test rows, standardizes city spelling, and converts UTC timestamps to IST. It keeps refund and cancelled rows in the cleaned file; delivered-order answers filter those statuses as needed.

| Issue | Rows affected before → after | Total rows before → after | Fix |
|---|---:|---:|---|
| Duplicate order IDs | {quality['duplicate_rows']:,} → 0 | {quality['raw_rows']:,} → {quality['after_dedup_rows']:,} | Keep the first row for each order ID. |
| Test orders | {quality['raw_test_rows']:,} raw rows; {quality['unique_test_rows']:,} unique rows removed | {quality['after_dedup_rows']:,} → {quality['clean_rows']:,} | Remove test orders after deduplication. |
| City spelling variants | {quality['raw_city_rows_changed']:,} → {quality['clean_city_variants']:,} | {quality['raw_rows']:,} → {quality['clean_rows']:,} | Map known spellings to the four city names. |
| UTC timestamps | {quality['raw_utc_rows']:,} → {quality['clean_utc_rows']:,} | {quality['raw_rows']:,} → {quality['clean_rows']:,} | Convert timestamps ending in Z to IST. |
| Non-delivered rows | {quality['non_delivered_rows']:,} retained in clean data | {quality['clean_rows']:,} → {quality['delivered_rows']:,} used for delivered-order answers | Filter to delivered status for order measures. Refund rows retained: {quality['refund_rows']:,}; unlinked refunds: {quality['unlinked_refunds']:,}. |

## Contribution margin by hour band and city

Margin per order uses goods margin after discount, plus delivery fee, less rider and packaging costs. The 00-04 band also subtracts each enabled store's night cost for every launch-period night, including nights with no orders.

| Hour band | City | Orders | GMV | Margin per order |
|---|---|---:|---:|---:|
"""
    for _, row in margin_table.iterrows():
        margin_text = "n/a" if row["orders"] == 0 else money(row["margin_per_order"])
        memo += f"| {row['hour_band']} | {row['city']} | {int(row['orders']):,} | {money(row['gmv'])} | {margin_text} |\n"

    # Attach each answer to the calculation used to produce it.
    query_texts = [
        "delivered = clean_orders.loc[clean_orders['status'].eq('DELIVERED')]\nanswer = delivered['order_id'].nunique()",
        "city_net_gmv = delivered_since_launch.groupby('city')['gmv'].sum().add(\n    linked_refunds.groupby('original_city')['gmv'].sum(), fill_value=0\n).sort_values(ascending=False)",
        "answer = night_orders['order_id'].nunique() / delivered_since_launch['order_id'].nunique()",
        "night_aov = night_orders['gmv'].mean()\nday_aov = day_orders['gmv'].mean()",
        "night_on_time = night_orders['delivered_minutes'].le(night_orders['promised_minutes']).mean()\nday_on_time = day_orders['delivered_minutes'].le(day_orders['promised_minutes']).mean()",
        "night_margin = (night_orders['margin'].sum() - all_store_night_cost) / len(night_orders)\nday_margin = day_orders['margin'].mean()",
        "city_margin = (night_margin_by_city - enabled_store_cost_by_city) / night_order_count_by_city\nanswer = city_margin.idxmin()",
        "orders_per_customer = night_orders.groupby('customer_id')['order_id'].count()\nanswer = orders_per_customer.ge(2).mean()",
        "night_refund_rate = abs(night_refunds['gmv'].sum()) / night_orders['gmv'].sum()\nday_refund_rate = abs(day_refunds['gmv'].sum()) / day_orders['gmv'].sum()",
        "answer = raw_orders['order_id'].duplicated().sum()",
        "answer = raw_orders['created_at'].astype(str).str.endswith('Z').sum()",
        "free_rate = free_group_night_orders / free_group_assigned_users\ncontrol_rate = control_group_night_orders / control_group_assigned_users\nlift = (free_rate / control_rate - 1) * 100",
    ]
    answer_values = [
        f"{answers['delivered_count']:,} delivered orders",
        "Ranked net GMV: " + "; ".join(
            f"{city} {money(value)}" for city, value in answers["net_gmv_by_city"].items()
        ),
        percent(answers["night_share"]),
        f"night {money(answers['night_aov'])}; day {money(answers['day_aov'])}",
        f"night {percent(answers['night_on_time'])}; day {percent(answers['day_on_time'])}",
        f"night {money(answers['night_margin'])}; day {money(answers['day_margin'])}",
        f"{answers['lowest_city']} at {money(answers['lowest_city_margin'])} per night order",
        percent(answers["night_repeat_rate"]),
        f"night {percent(answers['night_refund_rate'])}; day {percent(answers['day_refund_rate'])}",
        f"{answers['duplicate_rows']:,} rows",
        f"{answers['utc_rows']:,} rows",
        f"free delivery {experiment['frequency']['free_delivery']:.4f}; control {experiment['frequency']['control']:.4f}; lift {experiment['lift']:.2f}%",
    ]
    questions = [
        "How many delivered orders are there after cleaning?",
        "What is net GMV by city since launch, ranked?",
        "What share of orders since launch are night orders?",
        "What is average GMV for night and day orders since launch?",
        "What is on-time percentage for night and day orders since launch?",
        "What is contribution margin per night and day order since launch?",
        "Which city has the most negative night margin per order?",
        "What is the night repeat rate?",
        "What is the refund rate for night and day orders?",
        "How many duplicate order rows were removed?",
        "How many raw timestamp rows were stamped in UTC?",
        "What are night orders per assigned user and lift by experiment group?",
    ]
    memo += "\n## The 12 business answers\n\n"
    for number, (question, value, query) in enumerate(zip(questions, answer_values, query_texts), start=1):
        memo += f"### {number}. {question}\n\n**Answer:** {value}.\n\n**Query:**\n\n{query_block(query)}\n\n"

    # Report randomization checks, outcomes, uncertainty, and weekly novelty.
    conversion_diff = experiment["conversion_diff"]
    frequency_diff = experiment["frequency_diff"]
    aov_diff = experiment["aov_diff"]
    margin_diff = experiment["margin_diff"]
    memo += f"""## Experiment analysis

### Randomization check

| Check | Result |
|---|---:|
| Assigned users | Free delivery {int(groups['free_delivery']):,}; control {int(groups['control']):,} |
| Group-size test against 50/50 | p={p_value(randomization['size_p'])} |
| Customer-city balance chi-square test | p={p_value(randomization['city_p'])} |
| Pre-launch delivered orders per user, free delivery | {randomization['baseline_mean']['free_delivery']:.4f} |
| Pre-launch delivered orders per user, control | {randomization['baseline_mean']['control']:.4f} |
| Pre-launch delivered-order Welch test | p={p_value(randomization['baseline_p'])} |

### Outcomes

| Outcome | Free delivery | Control | Free minus control (95% CI) | p-value |
|---|---:|---:|---:|---:|
| Converted users | {percent(experiment['conversion']['free_delivery'])} | {percent(experiment['conversion']['control'])} | {conversion_diff[0] * 100:.2f} pp ({conversion_diff[1] * 100:.2f} to {conversion_diff[2] * 100:.2f}) | {p_value(conversion_diff[3])} |
| Night orders per assigned user | {experiment['frequency']['free_delivery']:.4f} | {experiment['frequency']['control']:.4f} | {frequency_diff[0]:.4f} ({frequency_diff[1]:.4f} to {frequency_diff[2]:.4f}) | {p_value(frequency_diff[3])} |
| Night-order AOV | {money(experiment['aov']['free_delivery'])} | {money(experiment['aov']['control'])} | {money(aov_diff[0])} ({money(aov_diff[1])} to {money(aov_diff[2])}) | {p_value(aov_diff[3])} |
| Night margin per order | {money(experiment['margin']['free_delivery'])} | {money(experiment['margin']['control'])} | {money(margin_diff[0])} ({money(margin_diff[1])} to {money(margin_diff[2])}) | {p_value(margin_diff[3])} |

Relative order-frequency lift is **{experiment['lift']:.2f}%** (95% CI {experiment['lift_ci'][0]:.2f}% to {experiment['lift_ci'][1]:.2f}%). AOV and margin intervals use customer-level clustered ratio estimates. Both arms receive the same average store-night cost per night order, calculated across all night orders. Conversion uses a two-proportion normal interval. Frequency uses a Welch interval on assigned-user order counts. P-values are two-sided.

### Weekly novelty check

| Week | Control orders per assigned user | Free-delivery orders per assigned user | Lift |
|---|---:|---:|---:|
"""
    for _, row in experiment["weekly"].iterrows():
        memo += f"| {row['week']} | {row['control']:.4f} | {row['free_delivery']:.4f} | {row['lift_percent']:.2f}% |\n"
    memo += f"\nLift was {experiment['first_week_lift']:.2f}% in the first week and averaged {experiment['last_three_week_lift']:.2f}% over the last three observed weeks. This pattern is consistent with novelty fading, but weekly estimates are noisy.\n\n"

    # State the AI role and leave the requested student sections untouched.
    memo += """## AI judgment

AI built the analysis code and this report. The numerical results are calculated by the project code from the supplied files.

### How I checked it

TO BE WRITTEN BY ME

### Where AI was wrong

TO BE WRITTEN BY ME
"""
    return memo


def main():
    # Replace README.md with the current calculated project report.
    report_path = BASE_DIR / "README.md"
    report_path.write_text(build_report(), encoding="utf-8")
    print(f"Wrote calculated project report to {report_path.name}.")


if __name__ == "__main__":
    main()
