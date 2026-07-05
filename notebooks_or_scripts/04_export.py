from pathlib import Path
import sqlite3
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "processed" / "olist_pipeline.db"
OUT_DIR = ROOT / "data" / "processed"
SCREEN_DIR = ROOT / "dashboard" / "screenshots"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SCREEN_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    fact_orders = pd.read_sql_query("SELECT * FROM fact_orders", conn)
    customers_dim = pd.read_sql_query("SELECT * FROM customers_dim", conn)
    sellers_dim = pd.read_sql_query("SELECT * FROM sellers_dim", conn)
    conn.close()

    fact_orders.to_csv(OUT_DIR / "fact_orders.csv", index=False)
    customers_dim.to_csv(OUT_DIR / "customers_dim.csv", index=False)
    sellers_dim.to_csv(OUT_DIR / "sellers_dim.csv", index=False)

    # Create monthly trend data for the dashboard story.
    monthly = fact_orders.groupby("order_purchase_month", as_index=False).agg(
        order_count=("order_id", "nunique"),
        avg_delivery_days=("delivery_days", "mean"),
        late_rate=("delivery_status", lambda s: (s == "late").mean()),
    )
    monthly["order_purchase_month"] = pd.to_datetime(monthly["order_purchase_month"])
    monthly = monthly.sort_values("order_purchase_month")

    # Screenshot 1: KPI summary.
    plt.figure(figsize=(8, 4))
    stats = [
        ("Orders", len(fact_orders)),
        ("Late deliveries", int((fact_orders["delivery_status"] == "late").sum())),
        ("Avg delivery days", round(fact_orders["delivery_days"].mean(), 1)),
    ]
    labels = [x[0] for x in stats]
    values = [x[1] for x in stats]
    plt.bar(labels, values, color=["#4C78A8", "#F58518", "#54A24B"])
    plt.title("Core KPI snapshot")
    plt.tight_layout()
    plt.savefig(SCREEN_DIR / "overview_kpis.png", dpi=180)
    plt.close()

    # Screenshot 2: Trend over time.
    plt.figure(figsize=(8, 4))
    plt.plot(monthly["order_purchase_month"], monthly["late_rate"], marker="o", color="#4C78A8")
    plt.title("Late delivery rate over time")
    plt.ylabel("Late rate")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig(SCREEN_DIR / "trend_over_time.png", dpi=180)
    plt.close()

    # Screenshot 3: Segment comparison.
    segment_summary = fact_orders.groupby("customer_segment", as_index=False).agg(
        avg_delivery_days=("delivery_days", "mean"),
        order_count=("order_id", "nunique"),
    )
    plt.figure(figsize=(8, 4))
    sns.barplot(data=segment_summary, x="customer_segment", y="avg_delivery_days", palette="viridis", legend=False)
    plt.title("Average delivery days by customer segment")
    plt.tight_layout()
    plt.savefig(SCREEN_DIR / "segment_breakdown.png", dpi=180)
    plt.close()

    # Screenshot 4: Geographic view.
    state_summary = fact_orders.groupby("customer_state", as_index=False).agg(
        late_rate=("delivery_status", lambda s: (s == "late").mean()),
        order_count=("order_id", "nunique"),
    ).sort_values("late_rate", ascending=False).head(10)
    plt.figure(figsize=(8, 4))
    sns.barplot(data=state_summary, x="customer_state", y="late_rate", palette="rocket", legend=False)
    plt.title("Late delivery rate by customer state")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig(SCREEN_DIR / "geography_view.png", dpi=180)
    plt.close()

    print("Processed CSVs and dashboard screenshots exported")


if __name__ == "__main__":
    main()
