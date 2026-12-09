# Sales Knowledge Graph — Schema

The schema as built by `graph/seed.py` from `data/processed/cleaned_sales.csv`. It was verified
against the running Neo4j database on 2026-12-09: 35 nodes and 245 relationships.

## Nodes

| Label | Key property | Count | Source |
|---|---|---:|---|
| `Store` | `store_id` (unique constraint `store_id_unique`) | 5 | `store_id` |
| `Product` | `product_id` (unique constraint `product_id_unique`) | 20 | `product_id` |
| `Category` | `name` | 5 | `category` |
| `Region` | `name` | 4 | `region` |
| `Promotion` | `name` = "Holiday Promotion" | 1 | rows with `holiday_promotion = 1` |

## Relationships

| Pattern | Count | Properties | Meaning |
|---|---:|---|---|
| `(:Store)-[:SELLS]->(:Product)` | 100 | `sales_count`, `total_units_sold` | Daily records and total units of the product at the store |
| `(:Store)-[:SOLD_IN]->(:Region)` | 20 | `sales_count` | Records of the store labelled with that region |
| `(:Product)-[:SOLD_AS]->(:Category)` | 100 | `sales_count` | Records of the product labelled with that category |
| `(:Store)-[:RUNS_PROMOTION]->(:Promotion)` | 5 | `sales_count` | Store records with a holiday promotion |
| `(:Promotion)-[:APPLIES_TO]->(:Product)` | 20 | `sales_count` | Product records with a holiday promotion |

In the source data, region and category change from row to row, so every store has `SOLD_IN` links to
all 4 regions and every product has `SOLD_AS` links to all 5 categories (see `data/data_dictionary.md`).

## Read queries exposed to the agent (`graph/query.py`)

`query_business_graph(product_id=None, query_type="stores_for_product", store_id=None)` runs
fixed, parameterized Cypher in a READ session.

| `query_type` | Needs | Uses | Result |
|---|---|---|---|
| `stores_for_product` (default) | `product_id` | `SELLS` | `{product_id, stores: [{store_id, sales_count, total_units_sold}]}` |
| `products_for_store` | `store_id` | `SELLS` | `{query_type, store_id, rows: [{product_id, sales_count, total_units_sold}]}` |
| `store_regions` | `store_id` | `SOLD_IN` | `{query_type, store_id, rows: [{region, sales_count}]}` |
| `product_categories` | `product_id` | `SOLD_AS` | `{query_type, product_id, rows: [{category, sales_count}]}` |
| `promotion_stores` | — | `RUNS_PROMOTION` | `{query_type, rows: [{store_id, promotion, sales_count}]}` |
| `product_promotions` | `product_id` | `APPLIES_TO` | `{query_type, product_id, rows: [{promotion, sales_count}]}` |

Errors: `INVALID_INPUT`, `UNKNOWN_PRODUCT`, `UNKNOWN_STORE`, `CONFIGURATION_ERROR`, `DATABASE_ERROR`.

## Differences from the team guide (M4)

| Guide | Implementation | Reason |
|---|---|---|
| `Supplier` node, `SUPPLIES` relationship | Not present | The dataset has no supplier column; suppliers are not invented |
| `BELONGS_TO` (product → category) | Named `SOLD_AS`, with a `sales_count` | Category varies per row in the source data, so it is a counted relationship |
| `graph/schema.cypher`, `graph/seed_data.cypher` | `graph/schema.cypher` (constraints); seeding is `python -m graph.seed` | The seed is generated from the CSV in `graph/seed.py` |
| — | Extra `Region` node with `SOLD_IN` | Region is available in the dataset |

## Rebuild

```powershell
python -m graph.seed
```

The seed **deletes all nodes in the configured database** (`MATCH (n) DETACH DELETE n`) and rebuilds
it inside one transaction. Point `NEO4J_DATABASE` at a dedicated database.
