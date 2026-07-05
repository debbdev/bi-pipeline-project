from pathlib import Path
import sqlite3
from typing import Dict
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
DB_PATH = PROCESSED_DIR / "olist_pipeline.db"
SCHEMA_PATH = ROOT / "sql" / "01_schema.sql"


def load_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(RAW_DIR / name)


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.unlink(missing_ok=True)

    conn = sqlite3.connect(DB_PATH)
    with open(SCHEMA_PATH, "r", encoding="utf-8") as fh:
        conn.executescript(fh.read())

    tables: Dict[str, str] = {
        "customers": "olist_customers_dataset.csv",
        "sellers": "olist_sellers_dataset.csv",
        "orders": "olist_orders_dataset.csv",
        "order_items": "olist_order_items_dataset.csv",
        "payments": "olist_order_payments_dataset.csv",
        "reviews": "olist_order_reviews_dataset.csv",
    }

    for table_name, filename in tables.items():
        df = load_csv(filename)
        if table_name == "reviews":
            duplicate_review_ids = df["review_id"].duplicated().sum()
            df = df.drop_duplicates(subset=["review_id"])
            print(f"Dropped {duplicate_review_ids} duplicate review IDs before loading")
        df.to_sql(table_name, conn, if_exists="append", index=False)
        print(f"Loaded {table_name}: {len(df)} rows")

    conn.commit()
    conn.close()
    print(f"SQLite database written to {DB_PATH}")


if __name__ == "__main__":
    main()
