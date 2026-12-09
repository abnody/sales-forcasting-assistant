// Schema constraints of the sales knowledge graph.
// These are the same statements graph/seed.py runs before loading data (see graph/graph_schema.md).
CREATE CONSTRAINT store_id_unique IF NOT EXISTS
FOR (store:Store) REQUIRE store.store_id IS UNIQUE;

CREATE CONSTRAINT product_id_unique IF NOT EXISTS
FOR (product:Product) REQUIRE product.product_id IS UNIQUE;
