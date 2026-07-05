from pathlib import Path
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "processed" / "olist_pipeline.db"


def parse_datetime(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce")


def main() -> None:
    conn = sqlite3.connect(DB_PATH)

    orders = pd.read_sql_query("SELECT * FROM orders", conn)
    customers = pd.read_sql_query("SELECT * FROM customers", conn)
    sellers = pd.read_sql_query("SELECT * FROM sellers", conn)
    order_items = pd.read_sql_query("SELECT * FROM order_items", conn)
    payments = pd.read_sql_query("SELECT * FROM payments", conn)
    reviews = pd.read_sql_query("SELECT * FROM reviews", conn)

    # Orders: convert timestamps to proper datetimes and preserve missing values rather than dropping them.
    for col in ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date"]:
        orders[col] = parse_datetime(orders[col])

    # Delivery performance is a core KPI, so a missing delivery date should not silently disappear.
    orders["delivery_days"] = (orders["order_delivered_customer_date"] - orders["order_purchase_timestamp"]).dt.days
    orders["delivery_status"] = "unknown"
    late_mask = orders["order_delivered_customer_date"].notna() & (orders["order_delivered_customer_date"] > orders["order_estimated_delivery_date"])
    on_time_mask = orders["order_delivered_customer_date"].notna() & ~late_mask
    orders.loc[late_mask, "delivery_status"] = "late"
    orders.loc[on_time_mask, "delivery_status"] = "on_time"

    # Keep the date as a month label for time-based trend charts.
    orders["order_purchase_month"] = orders["order_purchase_timestamp"].dt.to_period("M").astype(str)

    orders.to_sql("clean_orders", conn, if_exists="replace", index=False)

    # Customers: normalize state labels and preserve rows with valid identifiers.
    customers["customer_city"] = customers["customer_city"].astype(str).str.strip().str.title()
    customers["customer_state"] = customers["customer_state"].astype(str).str.upper()
    customers.to_sql("clean_customers", conn, if_exists="replace", index=False)

    # Sellers: normalize location values the same way so joins stay consistent.
    sellers["seller_city"] = sellers["seller_city"].astype(str).str.strip().str.title()
    sellers["seller_state"] = sellers["seller_state"].astype(str).str.upper()
    sellers.to_sql("clean_sellers", conn, if_exists="replace", index=False)

    # Order items: convert numbers to numeric types and remove impossible values with a domain-based rule.
    order_items["price"] = pd.to_numeric(order_items["price"], errors="coerce")
    order_items["freight_value"] = pd.to_numeric(order_items["freight_value"], errors="coerce")
    order_items["shipping_limit_date"] = parse_datetime(order_items["shipping_limit_date"])
    bounds_mask = (order_items["price"].between(0.5, 5000)) & (order_items["freight_value"].between(0, 400))
    removed_rows = len(order_items) - bounds_mask.sum()
    order_items = order_items.loc[bounds_mask].copy()
    order_items["item_total"] = order_items["price"] + order_items["freight_value"]
    order_items.to_sql("clean_order_items", conn, if_exists="replace", index=False)
    print(f"Removed {removed_rows} suspicious item rows with unrealistic price/freight values")

    # Payments: keep numeric values and preserve order sequence for first-payment analysis.
    payments["payment_value"] = pd.to_numeric(payments["payment_value"], errors="coerce")
    payments.to_sql("clean_payments", conn, if_exists="replace", index=False)

    # Reviews: parse dates and treat exact duplicated rows as a quality issue; the dataset had none.
    reviews["review_creation_date"] = parse_datetime(reviews["review_creation_date"])
    reviews["review_answer_timestamp"] = parse_datetime(reviews["review_answer_timestamp"])
    reviews["review_score"] = pd.to_numeric(reviews["review_score"], errors="coerce").astype("Int64")
    reviews["review_comment_present"] = reviews["review_comment_message"].fillna("").str.strip() != ""
    reviews = reviews.drop_duplicates()
    reviews.to_sql("clean_reviews", conn, if_exists="replace", index=False)
    print(f"Kept {len(reviews)} review rows after removing exact duplicates")

    conn.commit()
    conn.close()
    print("Cleaning completed")


if __name__ == "__main__":
    main()
