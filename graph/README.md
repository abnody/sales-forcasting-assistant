# Neo4j sales graph

Run these commands from the main sales forecasting project root. The project has also been verified on Python 3.14.6 with `python -m pip install -r requirements.txt`; the Python 3.12 environment below is optional.

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv-312
.\.venv-312\Scripts\python.exe -m pip install -r requirements.txt
```

The graph uses the project-root `.env` for `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, and `NEO4J_DATABASE`. If `.env` is missing, copy `.env.example` and fill in the connection details. Shell variables override the file. Set the database to the exact name of the dedicated sales database.

Export Excel updates to `data/processed/cleaned_sales.csv`. With the configured Neo4j instance running, rebuild the sales graph using:

```powershell
.\.venv-312\Scripts\python.exe -m graph.seed
```

The seed creates uniqueness constraints for store and product IDs and rebuilds the selected database in one data transaction. Its input is the same cleaned CSV the ML component uses.

## Read tool for the LLM

```python
from graph import query_business_graph

result = query_business_graph(product_id="P0001")
```

Register `query_business_graph` with a required `product_id` string. It returns the stores for that product through the `SELLS` relationship, together with each store's total units sold and the number of source records. An unknown product returns `UNKNOWN_PRODUCT`. The result is JSON-serializable. Importing or calling the tool performs no seed writes.

For an agent process that only queries the graph, provide database credentials restricted to reading the sales database.

Other relationships can be queried with `query_type` (`products_for_store`, `store_regions`, `product_categories`, `promotion_stores`, `product_promotions`). The default call above is unchanged. See [graph_schema.md](graph_schema.md) for the schema and query types.

See [CHANGES.md](CHANGES.md) for the differences from the original standalone seed.
