# Data Dictionary — `data/processed/cleaned_sales.csv`

Produced by `notebooks/01_data_preparation.ipynb` from `data/raw/retail_store_inventory.csv`.
All values below were measured from the actual file (73,100 rows × 20 columns). `data/sample_sales.csv`
is a 100-row random sample (`random_state=42`) with the same columns.

**Grain:** one row per `date` × `store_id` × `product_id`. 5 stores × 20 products × 731 days
(2022-01-01 to 2024-01-01). There are no missing values, duplicate rows or duplicate daily keys.

| Column | Type | Distinct | Range / values | Meaning | Used by |
|---|---|---:|---|---|---|
| `date` | date (YYYY-MM-DD) | 731 | 2022-01-01 – 2024-01-01 | Sales day | ML (date features, chronological split) |
| `store_id` | string | 5 | S001 – S005 | Store identifier | ML, Graph (`Store`) |
| `product_id` | string | 20 | P0001 – P0020 | Product identifier | ML, Graph (`Product`) |
| `category` | string | 5 | Clothing, Electronics, Furniture, Groceries, Toys | Product category on that row | Graph (`Category`, `SOLD_AS`) |
| `region` | string | 4 | East, North, South, West | Store region on that row | Graph (`Region`, `SOLD_IN`) |
| `inventory_level` | int | 451 | 50 – 500 | Units in stock | ML feature |
| `units_sold` | int | 498 | 0 – 499 | Units sold that day | **ML target**; Graph `total_units_sold` |
| `units_ordered` | int | 181 | 20 – 200 | Units ordered | not used (outcome-side column) |
| `demand_forecast` | float | 31,608 | −9.99 – 518.55 | Forecast supplied with the source data | **not used**: correlation 0.997 with `units_sold` (leakage); contains negative values |
| `price` | float | 8,999 | 10.00 – 100.00 | Unit price | ML feature |
| `discount` | int | 5 | 0 – 20 (%) | Discount percentage | ML feature |
| `weather_condition` | string | 4 | Cloudy, Rainy, Snowy, Sunny | Weather | not used |
| `holiday_promotion` | int | 2 | 0, 1 | Holiday/promotion flag | ML feature; Graph (`Promotion`) |
| `competitor_pricing` | float | 9,751 | 5.03 – 104.94 | Competitor unit price | ML feature |
| `seasonality` | string | 4 | Autumn, Spring, Summer, Winter | Season label | ML feature |
| `year` | int | 3 | 2022 – 2024 | Derived from `date` | ML feature |
| `month` | int | 12 | 1 – 12 | Derived from `date` | ML feature |
| `day_of_week` | int | 7 | 0 (Mon) – 6 (Sun) | Derived from `date` | ML feature |
| `day_of_month` | int | 31 | 1 – 31 | Derived from `date` | ML feature |
| `is_weekend` | int | 2 | 0, 1 | `day_of_week >= 5` | ML feature |

Raw-to-clean changes: column names standardized to snake_case (`Holiday/Promotion` →
`holiday_promotion`), date parsed, rows sorted by date/store/product, and date features added.
Lag features (`lag_1`, `lag_7`) were defined but deliberately not added, because the model predicts
from business inputs only.

## Known properties of the source data

These come from the raw Kaggle-style synthetic dataset, not from cleaning (verified on the raw CSV):

- **`region` and `category` are not fixed per entity.** Every store appears in all 4 regions and every
  product in all 5 categories, varying from row to row. The knowledge graph therefore links each store
  to several regions and each product to several categories, each with a `sales_count`.
- **`seasonality` is not tied to the month.** Every season label occurs in every month. The ML tool
  therefore asks the user for the season instead of deriving it from the date.
- There is **no supplier information**, so the Supplier nodes proposed in the team guide cannot be
  built from this dataset.
