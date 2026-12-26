"""Print all 12 business answers using the shared project calculations."""

import sys
from analysis import get_answers


def main():
    # Print the calculated answers in a readable order.
    sys.stdout.reconfigure(encoding="utf-8")
    answers = get_answers()
    experiment = answers["experiment"]
    city_values = answers["net_gmv_by_city"]
    print(f"1. Delivered orders after cleaning: {answers['delivered_count']:,}")
    print("2. Net GMV by city since launch:")
    print(city_values.map(lambda value: f"₹{value:,.2f}").to_string())
    print(f"3. Night share since launch: {answers['night_share']:.2%}")
    print(f"4. Average GMV: night ₹{answers['night_aov']:.2f}; day ₹{answers['day_aov']:.2f}")
    print(f"5. On-time: night {answers['night_on_time']:.2%}; day {answers['day_on_time']:.2%}")
    print(f"6. Margin per order: night ₹{answers['night_margin']:.2f}; day ₹{answers['day_margin']:.2f}")
    print(f"7. Lowest night margin city: {answers['lowest_city']} at ₹{answers['lowest_city_margin']:.2f}")
    print(f"8. Night repeat rate: {answers['night_repeat_rate']:.2%}")
    print(f"9. Refund rate: night {answers['night_refund_rate']:.2%}; day {answers['day_refund_rate']:.2%}")
    print(f"10. Duplicate rows removed: {answers['duplicate_rows']:,}")
    print(f"11. Raw UTC timestamp rows: {answers['utc_rows']:,}")
    print(
        "12. Experiment frequency: "
        f"free delivery {experiment['frequency']['free_delivery']:.4f}; "
        f"control {experiment['frequency']['control']:.4f}; "
        f"lift {experiment['lift']:.2f}%"
    )


if __name__ == "__main__":
    main()
