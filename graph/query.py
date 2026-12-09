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

# Additional fixed, read-only queries. Every one binds its ID as a parameter.
# Each returns one record (or none when the anchor node does not exist) whose "rows"
# list may be empty. sales_count is the number of CSV records behind a relationship.
STORE_PRODUCTS = """
MATCH (store:Store {store_id: $store_id})
OPTIONAL MATCH (store)-[sales:SELLS]->(product:Product)
WITH store, product, sales ORDER BY product.product_id
WITH store, collect(CASE WHEN product IS NULL THEN NULL ELSE {
    product_id: product.product_id,
    sales_count: sales.sales_count,
    total_units_sold: sales.total_units_sold
} END) AS rows
RETURN store.store_id AS store_id, rows
"""

STORE_REGIONS = """
MATCH (store:Store {store_id: $store_id})
OPTIONAL MATCH (store)-[link:SOLD_IN]->(region:Region)
WITH store, region, link ORDER BY link.sales_count DESC, region.name
WITH store, collect(CASE WHEN region IS NULL THEN NULL ELSE {
    region: region.name, sales_count: link.sales_count
} END) AS rows
RETURN store.store_id AS store_id, rows
"""

PRODUCT_CATEGORIES = """
MATCH (product:Product {product_id: $product_id})
OPTIONAL MATCH (product)-[link:SOLD_AS]->(category:Category)
WITH product, category, link ORDER BY link.sales_count DESC, category.name
WITH product, collect(CASE WHEN category IS NULL THEN NULL ELSE {
    category: category.name, sales_count: link.sales_count
} END) AS rows
RETURN product.product_id AS product_id, rows
"""

PROMOTION_STORES = """
OPTIONAL MATCH (store:Store)-[link:RUNS_PROMOTION]->(promotion:Promotion)
WITH store, link, promotion ORDER BY store.store_id
RETURN collect(CASE WHEN store IS NULL THEN NULL ELSE {
    store_id: store.store_id, promotion: promotion.name, sales_count: link.sales_count
} END) AS rows
"""

PRODUCT_PROMOTIONS = """
MATCH (product:Product {product_id: $product_id})
OPTIONAL MATCH (promotion:Promotion)-[link:APPLIES_TO]->(product)
WITH product, promotion, link ORDER BY promotion.name
WITH product, collect(CASE WHEN promotion IS NULL THEN NULL ELSE {
    promotion: promotion.name, sales_count: link.sales_count
} END) AS rows
RETURN product.product_id AS product_id, rows
"""

# query_type -> (Cypher, required ID parameter or None)
QUERIES = {
    "stores_for_product": (PRODUCT_STORES, "product_id"),
    "products_for_store": (STORE_PRODUCTS, "store_id"),
    "store_regions": (STORE_REGIONS, "store_id"),
    "product_categories": (PRODUCT_CATEGORIES, "product_id"),
    "promotion_stores": (PROMOTION_STORES, None),
    "product_promotions": (PRODUCT_PROMOTIONS, "product_id"),
}
QUERY_TYPES = tuple(QUERIES)


def graph_error(code, message):
    return {"status": "error", "result": None, "error": {"code": code, "message": message}}


def query_business_graph(
    product_id: str | None = None,
    query_type: str = "stores_for_product",
    store_id: str | None = None,
) -> dict:
    """Query store, product, region, category and promotion relationships.

    The default query_type, "stores_for_product", looks up the stores that sold a product,
    for example P0001, and keeps its original result shape {product_id, stores}.
    Other query types return {query_type, <id>, rows}.
    """
    if query_type not in QUERIES:
        return graph_error("INVALID_INPUT", f"query_type must be one of: {', '.join(QUERY_TYPES)}.")
    cypher, id_name = QUERIES[query_type]
    parameters = {}
    if id_name is not None:
        value = product_id if id_name == "product_id" else store_id
        if not isinstance(value, str) or not value.strip():
            return graph_error("INVALID_INPUT", f"{id_name} must be a non-empty string.")
        parameters[id_name] = value.strip()

    try:
        uri, auth, database = connection_settings()
        with GraphDatabase.driver(uri, auth=auth, connection_timeout=5) as driver:
            # Bind the ID as a value and run the fixed Cypher in a read session.
            with driver.session(database=database, default_access_mode="READ") as session:
                record = session.run(cypher, **parameters).single()
    except ValueError as exc:
        return graph_error("CONFIGURATION_ERROR", str(exc))
    except (DriverError, Neo4jError):
        return graph_error("DATABASE_ERROR", "Unable to query the configured sales database.")

    if record is None:
        if id_name == "store_id":
            return graph_error("UNKNOWN_STORE", f"No store found for ID {parameters['store_id']}.")
        return graph_error("UNKNOWN_PRODUCT", f"No product found for ID {parameters['product_id']}.")

    if query_type == "stores_for_product":
        return {"status": "success", "result": record.data(), "error": None}
    return {"status": "success", "result": {"query_type": query_type, **record.data()}, "error": None}
