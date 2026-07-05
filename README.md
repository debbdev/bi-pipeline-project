# End-to-End BI Pipeline: Olist E-Commerce Data

This repository is a teaching-style analytics pipeline that moves from raw e-commerce files to a dashboard-ready data model. The question it answers is deliberately practical: why do some orders arrive late, and which customer or seller segments experience the most friction?

## Why this dataset

I chose the Olist Brazilian e-commerce dataset because it looks like the kind of data a real analyst would inherit. It has multiple linked tables, missing delivery dates, mixed data types, duplicated review identifiers, and a few values that are obviously unrealistic. That makes it a better example than a cleaned toy dataset because the pipeline has to make judgment calls instead of simply pushing a perfect CSV through a notebook.

## Architecture

Raw files -> SQLite database -> pandas cleaning -> feature tables -> Power BI / Tableau dashboard

- SQL stores the raw structure and exposes data quality issues.
- Python makes the cleaning and transformation decisions.
- The BI layer uses the cleaned tables to tell a business story.

## Repo structure

- [sql/01_schema.sql](sql/01_schema.sql) defines the raw-table mirror in SQLite.
- [sql/03_exploratory.sql](sql/03_exploratory.sql) contains the initial checks.
- [notebooks_or_scripts/01_extract.py](notebooks_or_scripts/01_extract.py) loads the CSVs into SQLite.
- [notebooks_or_scripts/02_clean.py](notebooks_or_scripts/02_clean.py) handles missing values, types, duplicates, and outliers.
- [notebooks_or_scripts/03_feature_engineering.py](notebooks_or_scripts/03_feature_engineering.py) creates the fact and dimension tables.
- [notebooks_or_scripts/04_export.py](notebooks_or_scripts/04_export.py) writes CSVs and creates dashboard screenshots.

## SQL exploration

The SQL layer is intentionally simple. Its job is not to solve the data issues; it is to surface them so the Python stage can justify its decisions.

### What I found in the raw data

The initial exploration showed that the source tables were not ready for analysis:

- 99,441 orders were present in the raw orders table.
- 2,965 orders had a missing customer delivery date.
- The review file contained 814 duplicate review IDs, which is a sign that the source data is not perfectly de-duplicated.
- The order-items table contained 4 values that were unrealistic for this business context (price and freight combinations that were far beyond the rest of the distribution).

### Example SQL checks

```sql
SELECT COUNT(*) AS row_count FROM orders;
SELECT COUNT(*) AS missing_delivery_date FROM orders WHERE order_delivered_customer_date IS NULL;
SELECT MAX(price) AS max_price, MAX(freight_value) AS max_freight FROM order_items;
```

## Python cleaning walkthrough

The cleaning scripts are the core of this project. I did not use blanket `dropna()` or guesswork. Each decision was made because it affected a specific metric in the dashboard.

### 1. Missing delivery dates

The raw orders table had 2,965 missing delivery dates. Dropping those rows would have made late-delivery analysis look cleaner while quietly biasing the result, so I kept the rows and created a delivery_status field with three states: late, on_time, and unknown. That preserves the information while preventing the late-rate metric from being misread.

### 2. Duplicate review IDs

The review file contained 814 duplicate review IDs. That is not the same as saying the business has duplicate reviews, but it does mean the raw file is not reliable as a strict primary-key source. I removed the duplicate review IDs during extraction so the downstream model would not inherit a broken identifier.

### 3. Date and type normalization

The raw timestamps arrived as strings, and some numeric-looking fields were stored as text. I converted them to actual datetime and numeric types so aggregations and date arithmetic would work properly. This matters because a dashboard that mixes strings and numbers will produce misleading charts or fail to calculate correctly.

### 4. Outlier handling

The price and freight values were skewed, and a standard IQR rule would have removed far too many rows. I chose a domain-based rule instead: values with an impossible price or freight combination were removed, but the rest were kept because they could still be valid high-end orders. That is a better fit for a business dataset than deleting every extreme value by default.

### 5. Feature engineering

The cleaned tables were turned into a model-ready structure with derived fields that matter for decision-making:

- delivery_days: purchase-to-delivery gap in days.
- delivery_status: late, on_time, or unknown.
- order_purchase_month: month used for trend analysis.
- customer_segment: low, medium, or high based on lifetime value.
- customer_lifetime_value: the amount each customer has spent across orders.

## Dashboard walkthrough

The dashboard story is centered around delivery performance and customer behavior. The exported screenshots in [dashboard/screenshots](dashboard/screenshots) show the structure of the report pages.

- Overview KPIs: order volume, late-delivery count, and average delivery days.
- Trend over time: monthly late-delivery rate over time.
- Segment breakdown: average delivery time by customer segment.
- Geography: late-delivery rate by customer state.

The cleaned outputs are available in [data/processed](data/processed) as CSV files that can be imported into Power BI or Tableau.

## Key findings

The cleaned pipeline surfaced a few business-relevant insights:

- The dataset contains 99,441 orders after loading the raw files.
- The cleaned logic classified 7,827 orders as late.
- The average delivery gap across non-missing deliveries is about 12.1 days.
- Low-value customers dominate the order count, while high-value customers are a smaller but more strategic segment.
- Some states show notably higher late-delivery rates, which makes a geography page worthwhile.

## Reproduction

1. Create a virtual environment and install dependencies with `pip install -r requirements.txt`.
2. Run the pipeline:
   - `python notebooks_or_scripts/01_extract.py`
   - `python notebooks_or_scripts/02_clean.py`
   - `python notebooks_or_scripts/03_feature_engineering.py`
   - `python notebooks_or_scripts/04_export.py`
3. Open [dashboard/README.md](dashboard/README.md) for Power BI / Tableau import instructions.

## What I would do with more time

I would add automated data-quality checks, scheduled refreshes, and a more formal star schema for production reporting. I would also add a lightweight orchestration layer so the pipeline could run on a schedule instead of manually.
