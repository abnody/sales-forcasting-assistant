# Neo4j changes since the original script

This comparison uses `salesforcasting.py` from the original `ds-neo4j.zip` as its baseline. The integrated version keeps its CSV parsing, sales aggregation, Cypher seed statements, and console summaries. The changes support explicit database configuration, an atomic refresh, and a read function the LLM can call.

## 1. Connection settings moved to `.env`

The original script stored its URI, username and password in the Python file. It opened a session without naming the database. The integrated graph reads `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, and `NEO4J_DATABASE` from the main project's `.env`. Shell environment variables take precedence. Password characters are read literally, including text that looks like a variable reference.

Both seeding and querying use the same explicitly named database. Missing settings produce an error before attempting a connection, and the `system` database is rejected. This keeps credentials out of the Python code and makes the target explicit before the seed resets its contents.

- `.env` contains the local settings and is ignored by Git.
- `.env.example` lists the required settings with blank password and database fields.
- `requirements.txt` includes the graph's `pandas`, `neo4j`, and `python-dotenv` dependencies alongside the ML dependencies.

## 2. The seed runs only when called

The original script read the CSV and wrote to Neo4j at the module's top level. The integrated package puts that work in `seed_sales_graph()` and exposes it through `python -m graph.seed`. Importing the graph query for an LLM tool therefore leaves the CSV and database alone.

The original script read `./cleaned_sales.csv` from the working directory. The integrated seed reads the main project's `data/processed/cleaned_sales.csv` with `pd.read_csv(CSV_FILE)`. Export Excel updates to that shared file. The original grouping logic, relationship properties, and node and relationship count output are retained.

## 3. Store and product IDs have uniqueness constraints

The original script used `MERGE` when creating nodes. The current version also creates `store_id_unique` on `Store.store_id` and `product_id_unique` on `Product.product_id`. Neo4j enforces these constraints across all writes, so the IDs shared by the CSV, graph and LLM tool identify a single node each. `IF NOT EXISTS` allows the seed to be run again with the constraints already installed.

The initial query uses `(Store)-[:SELLS]->(Product)`. The existing `SOLD_IN`, `SOLD_AS`, `RUNS_PROMOTION`, and `APPLIES_TO` relationships still come from the same CSV aggregations.

## 4. The reset and replacement commit together

The original script issued the reset and load as separate session queries. The current seed creates the schema constraints first, then runs the original reset and seed statements in one data transaction. It commits after the final count queries. If a data write fails before commit, Neo4j rolls back the reset and the incomplete replacement together.

The full refresh is intentional. Excel remains the source of truth, and the dedicated Neo4j database reflects its latest CSV export. A relationship that disappears from the CSV also disappears from the graph after a successful refresh.

## 5. Added a read tool for the LLM

`query_business_graph(product_id: str) -> dict` answers which stores sold a product. It uses a fixed, parameterized Cypher query in a read session. The product ID is passed as a parameter, and stores are returned in ID order with their sales-record count and total units sold.

The response has `status`, `result`, and `error` fields. An existing product with no stores returns an empty store list. An unknown ID returns `UNKNOWN_PRODUCT`. Invalid input, missing configuration, and database failures also return structured errors the caller can handle.

```python
from graph import query_business_graph

result = query_business_graph(product_id="P0001")
```

Register this callable in the LLM tool layer with one required string argument, `product_id`. The example command and Python 3.12 setup are documented in [README.md](README.md).

## Verification

- Compared the current seed's Cypher with the archived original and confirmed the same statements apart from indentation.
- Ran `python -m graph.seed` from the project root on an isolated Neo4j instance. The shared CSV produced 35 nodes and 245 relationships.
- Rebuilt from a copy with one row increased by five units. The query for `P0001` gave `S001` a total of 100,376 units, up from 100,371.
- Queried `P9999` and got `UNKNOWN_PRODUCT`. Verified both uniqueness constraints on the isolated database.
