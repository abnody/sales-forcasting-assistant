from neo4j import GraphDatabase
from neo4j.exceptions import DriverError, Neo4jError

from .config import connection_settings


# OPTIONAL MATCH distinguishes an existing product with no stores from an unknown product.
PRODUCT_STORES = """
MATCH (product:Product {product_id: $product_id})
OPTIONAL MATCH (store:Store)-[sales:SELLS]->(product)
WITH product, store, sales ORDER BY store.store_id
RETURN product.product_id AS product_id, collect(store {
    .store_id,
    sales_count: sales.sales_count,
    total_units_sold: sales.total_units_sold
}) AS stores
"""


def graph_error(code, message):
    return {"status": "error", "result": None, "error": {"code": code, "message": message}}


def query_business_graph(product_id: str) -> dict:
    """Look up stores that sold a product by its ID, for example P0001."""
    if not isinstance(product_id, str) or not product_id.strip():
        return graph_error("INVALID_INPUT", "product_id must be a non-empty string.")
    product_id = product_id.strip()

    try:
        uri, auth, database = connection_settings()
        with GraphDatabase.driver(uri, auth=auth, connection_timeout=5) as driver:
            # Bind the ID as a value and run the fixed Cypher in a read session.
            with driver.session(database=database, default_access_mode="READ") as session:
                record = session.run(PRODUCT_STORES, product_id=product_id).single()
    except ValueError as exc:
        return graph_error("CONFIGURATION_ERROR", str(exc))
    except (DriverError, Neo4jError):
        return graph_error("DATABASE_ERROR", "Unable to query the configured sales database.")

    if record is None:
        return graph_error("UNKNOWN_PRODUCT", f"No product found for ID {product_id}.")

    return {"status": "success", "result": record.data(), "error": None}
