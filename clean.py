"""Clean the raw Zippto order file and save one reusable table."""

import pandas as pd
from common import CITY_NAMES, ORDERS_FILE, CLEAN_FILE


def convert_to_ist(orders):
    # Legacy timestamps have Z and are UTC; app timestamps are already IST.
    utc_rows = orders["created_at"].astype(str).str.endswith("Z")
    converted = pd.Series(index=orders.index, dtype="object")
    utc_times = pd.to_datetime(orders.loc[utc_rows, "created_at"], utc=True)
    converted.loc[utc_rows] = utc_times.dt.tz_convert("Asia/Kolkata")
    local_times = pd.to_datetime(orders.loc[~utc_rows, "created_at"], format="mixed")
    converted.loc[~utc_rows] = local_times.dt.tz_localize("Asia/Kolkata")
    orders["created_at"] = converted
    return int(utc_rows.sum())


def main():
    # Read, standardize, and deduplicate the supplied order rows.
    orders = pd.read_csv(ORDERS_FILE)
    utc_rows = convert_to_ist(orders)
    duplicate_count = int(orders["order_id"].duplicated().sum())
    orders = orders.drop_duplicates("order_id", keep="first").copy()
    orders = orders.loc[~orders["is_test"]].copy()
    city_text = orders["city"].str.strip()
    city_names = city_text.str.lower().map(CITY_NAMES)
    orders["city"] = city_names.fillna(city_text)
    orders["created_at"] = orders["created_at"].map(lambda value: value.isoformat())
    orders.to_csv(CLEAN_FILE, index=False, compression="gzip")
    print(f"Saved {len(orders):,} cleaned rows to {CLEAN_FILE.name}.")
    print(f"Duplicate rows removed: {duplicate_count:,}")
    print(f"Rows originally stamped in UTC: {utc_rows:,}")
    print(f"Delivered orders after cleaning: {(orders['status'] == 'DELIVERED').sum():,}")


if __name__ == "__main__":
    main()
