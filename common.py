"""Shared settings and data helpers for Zippto Night Owl."""

from pathlib import Path
import json
import pandas as pd

# Project files and analysis settings live here.
BASE_DIR = Path(__file__).resolve().parent
ORDERS_FILE = BASE_DIR / "orders.csv"
CLEAN_FILE = BASE_DIR / "clean_orders.csv.gz"
CUSTOMERS_FILE = BASE_DIR / "customers.csv"
STORES_FILE = BASE_DIR / "stores.csv"
ASSIGNMENT_FILE = BASE_DIR / "experiment_assignment.csv"
COST_FILE = BASE_DIR / "cost_sheet.json"
RIDER_COST_FILE = BASE_DIR / "cost_rider_by_hour.csv"
LAUNCH_DATE = pd.Timestamp("2026-09-28", tz="Asia/Kolkata")
NIGHT_START_HOUR = 0
NIGHT_END_HOUR = 4
INDIGO = "#4F46E5"
ORANGE = "#F97316"
GREEN = "#16A34A"
RED = "#DC2626"
HOUR_BANDS = [("00-04", 0, 4), ("04-10", 4, 10), ("10-16", 10, 16), ("16-22", 16, 22), ("22-24", 22, 24)]
NIGHT_BAND = HOUR_BANDS[0][0]
CITY_NAMES = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def load_orders():
    # Load the cleaned order table used by answers and the dashboard.
    return pd.read_csv(CLEAN_FILE, compression="gzip", parse_dates=["created_at"])


def load_costs():
    # Read the project's business costs from the supplied files.
    with COST_FILE.open(encoding="utf-8") as cost_file:
        cost_sheet = json.load(cost_file)
    rider_costs = pd.read_csv(RIDER_COST_FILE)
    return cost_sheet, rider_costs


def add_analysis_columns(orders):
    # Add the date, week, and night labels used by charts and summaries.
    result = orders.copy()
    result["created_at"] = pd.to_datetime(result["created_at"], utc=True).dt.tz_convert("Asia/Kolkata")
    result["date"] = result["created_at"].dt.date
    local_dates = result["created_at"].dt.tz_localize(None)
    result["week"] = local_dates.dt.to_period("W-SUN").astype(str)
    hours = result["created_at"].dt.hour
    result["is_night"] = hours.ge(NIGHT_START_HOUR) & hours.lt(NIGHT_END_HOUR)
    band_edges = [band[1] for band in HOUR_BANDS] + [24]
    band_labels = [band[0] for band in HOUR_BANDS]
    result["hour_band"] = pd.cut(
        hours, bins=band_edges, labels=band_labels, right=False, include_lowest=True
    ).astype(str)
    result["since_launch"] = result["created_at"] >= LAUNCH_DATE
    return result


def add_margin(orders):
    # Calculate each order's contribution after revenue and listed costs.
    cost_sheet, rider_costs = load_costs()
    result = orders.copy()
    rider_cost_map = rider_costs.set_index("hour")["rider_cost_per_order"]
    hours = result["created_at"].dt.hour
    result["rider_cost"] = hours.map(rider_cost_map)
    net_revenue = (result["gmv"] - result["discount"]) * cost_sheet["gross_margin_on_goods"]
    net_revenue = net_revenue + result["delivery_fee"]
    result["margin"] = net_revenue - result["rider_cost"] - cost_sheet["packaging_cost_per_order"]
    return result
