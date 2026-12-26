"""Print experiment balance, outcomes, confidence intervals, and weekly lift."""

import sys
from analysis import get_experiment_analysis


def show_result(label, result, unit, percent=False):
    # Print a group difference, confidence interval, and p-value.
    difference, low, high, p_value = result
    if percent:
        difference *= 100
        low *= 100
        high *= 100
    if p_value < 1e-300:
        p_text = "p < 1e-300"
    else:
        p_text = f"p = {p_value:.4g}"
    print(f"{label} difference: {difference:.2f}{unit} (95% CI {low:.2f} to {high:.2f}{unit}; {p_text})")


def main():
    # Show the randomization checks and the main assigned-user outcomes.
    sys.stdout.reconfigure(encoding="utf-8")
    result = get_experiment_analysis()
    groups = result["group_sizes"]
    randomization = result["randomization"]
    print("Randomization checks:")
    print(f"Assigned users: free delivery {groups['free_delivery']:,}; control {groups['control']:,}")
    print(f"50/50 group-size check p-value: {randomization['size_p']:.4g}")
    print(f"Customer-city balance p-value: {randomization['city_p']:.4g}")
    print(f"Pre-launch delivered-order balance p-value: {randomization['baseline_p']:.4g}")
    print("\nExperiment outcomes:")
    print(f"Conversion: free delivery {result['conversion']['free_delivery']:.2%}; control {result['conversion']['control']:.2%}")
    show_result("Conversion", result["conversion_diff"], " percentage points", percent=True)
    print(f"Frequency: free delivery {result['frequency']['free_delivery']:.4f}; control {result['frequency']['control']:.4f} orders per assigned user")
    show_result("Frequency", result["frequency_diff"], " orders per assigned user")
    print(f"Relative frequency lift: {result['lift']:.2f}% (95% CI {result['lift_ci'][0]:.2f}% to {result['lift_ci'][1]:.2f}%)")
    print(f"AOV: free delivery ₹{result['aov']['free_delivery']:.2f}; control ₹{result['aov']['control']:.2f}")
    show_result("AOV", result["aov_diff"], " INR")
    print(f"Margin per night order: free delivery ₹{result['margin']['free_delivery']:.2f}; control ₹{result['margin']['control']:.2f}")
    show_result("Margin per order", result["margin_diff"], " INR")
    print("\nWeekly novelty check:")
    print(result["weekly"].round(4).to_string(index=False))
    print(f"First-week lift: {result['first_week_lift']:.2f}%")
    print(f"Average lift in the last three weeks: {result['last_three_week_lift']:.2f}%")


if __name__ == "__main__":
    main()
