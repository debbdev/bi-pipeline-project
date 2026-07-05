from pathlib import Path
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "processed" / "olist_pipeline.db"


def main() -> None:
    conn = sqlite3.connect(DB_PATH)

    orders = pd.read_sql_query("SELECT * FROM clean_orders", conn)
    customers = pd.read_sql_query("SELECT * FROM clean_customers", conn)
    sellers = pd.read_sql_query("SELECT * FROM clean_sellers", conn)
    order_items = pd.read_sql_query("SELECT * FROM clean_order_items", conn)
    payments = pd.read_sql_query("SELECT * FROM clean_payments", conn)
    reviews = pd.read_sql_query("SELECT * FROM clean_reviews", conn)

    # One row per order, with order-level revenue and a simple customer segmentation rule.
    item_totals = order_items.groupby("order_id", as_index=False).agg(order_value=("item_total", "sum"), item_count=("order_id", "count"))
    payments = payments.sort_values(["order_id", "payment_sequential"])
    payment_summary = payments.groupby("order_id", as_index=False).first()[["order_id", "payment_type", "payment_value"]]

    review_summary = reviews.sort_values(["order_id", "review_creation_date"]).groupby("order_id", as_index=False).last()[["order_id", "review_score", "review_comment_present"]]

    # Customer lifetime value and segments are useful for segmentation in the dashboard.
    customer_spend = orders.merge(item_totals, on="order_id", how="left").groupby("customer_id", as_index=False).agg(customer_lifetime_value=("order_value", "sum"))
    customer_spend["customer_segment"] = pd.cut(
        customer_spend["customer_lifetime_value"],
        bins=[-1, 500, 2000, float("inf")],
        labels=["low", "medium", "high"],
        right=True,
    )

    orders_enriched = orders.merge(item_totals, on="order_id", how="left")
    orders_enriched = orders_enriched.merge(payment_summary, on="order_id", how="left")
    orders_enriched = orders_enriched.merge(review_summary, on="order_id", how="left")
    orders_enriched = orders_enriched.merge(customer_spend[["customer_id", "customer_segment", "customer_lifetime_value"]], on="customer_id", how="left")

    # Attach seller and customer location fields for geographic analysis.
    seller_lookup = sellers[["seller_id", "seller_city", "seller_state"]].copy()
    customer_lookup = customers[["customer_id", "customer_city", "customer_state"]].copy()

    # There can be multiple items (and sellers) per order; keep the fact table one-row-per-order by
    # taking the seller of the lowest order_item_id instead of dropping duplicate (order_id, seller_id) pairs.
    order_seller = (
        order_items.sort_values(["order_id", "order_item_id"])
        .groupby("order_id", as_index=False)
        .first()[["order_id", "seller_id"]]
        .rename(columns={"seller_id": "seller_id_primary"})
    )
    orders_enriched = orders_enriched.merge(order_seller, on="order_id", how="left")
    orders_enriched = orders_enriched.merge(seller_lookup.rename(columns={"seller_id": "seller_id_primary", "seller_city": "seller_city", "seller_state": "seller_state"}), on="seller_id_primary", how="left")
    orders_enriched = orders_enriched.merge(customer_lookup, on="customer_id", how="left")

    # Make the fact table model-ready for BI tools.
    fact_orders = orders_enriched[[
        "order_id",
        "customer_id",
        "seller_id_primary",
        "order_status",
        "order_purchase_timestamp",
        "order_purchase_month",
        "delivery_days",
        "delivery_status",
        "order_value",
        "item_count",
        "payment_type",
        "payment_value",
        "review_score",
        "review_comment_present",
        "customer_segment",
        "customer_lifetime_value",
        "customer_city",
        "customer_state",
        "seller_city",
        "seller_state",
    ]].rename(columns={"seller_id_primary": "seller_id"})

    # Build dimension tables that are easy to connect in Power BI or Tableau.
    customers_dim = customer_spend.merge(customers, on="customer_id", how="left")[[
        "customer_id",
        "customer_unique_id",
        "customer_city",
        "customer_state",
        "customer_segment",
        "customer_lifetime_value",
    ]]
    sellers_dim = order_items[["seller_id"]].drop_duplicates().merge(sellers, on="seller_id", how="left")[[
        "seller_id",
        "seller_city",
        "seller_state",
    ]]

    # Add a few seller-level metrics to make the BI experience richer.
    seller_metrics = order_items.groupby("seller_id", as_index=False).agg(
        seller_order_count=("order_id", "nunique"),
        seller_revenue=("item_total", "sum"),
    )
    sellers_dim = sellers_dim.merge(seller_metrics, on="seller_id", how="left")

    fact_orders.to_sql("fact_orders", conn, if_exists="replace", index=False)
    customers_dim.to_sql("customers_dim", conn, if_exists="replace", index=False)
    sellers_dim.to_sql("sellers_dim", conn, if_exists="replace", index=False)

    conn.commit()
    conn.close()
    print("Feature tables created")


if __name__ == "__main__":
    main()
