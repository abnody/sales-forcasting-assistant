import pandas as pd
from neo4j import GraphDatabase

from .config import PROJECT_ROOT, connection_settings


CSV_FILE = PROJECT_ROOT / "data" / "processed" / "cleaned_sales.csv"

CONSTRAINTS = (
    "CREATE CONSTRAINT store_id_unique IF NOT EXISTS "
    "FOR (store:Store) REQUIRE store.store_id IS UNIQUE",
    "CREATE CONSTRAINT product_id_unique IF NOT EXISTS "
    "FOR (product:Product) REQUIRE product.product_id IS UNIQUE",
)

def to_rows(table):

    return table.astype(object).to_dict("records")


def seed_sales_graph():
    """Rebuild the dedicated sales database from the local CSV."""
    uri, auth, database = connection_settings()
    df = pd.read_csv(CSV_FILE)

    stores     = to_rows(df[["store_id"]].drop_duplicates())
    products   = to_rows(df[["product_id"]].drop_duplicates())
    categories = to_rows(df[["category"]].drop_duplicates())
    regions    = to_rows(df[["region"]].drop_duplicates())

    # Store -> Product :
    sells = to_rows(
        df.groupby(["store_id", "product_id"])
          .agg(sales_count=("units_sold", "size"), total_units_sold=("units_sold", "sum"))
          .reset_index())

    # Store -> Region :
    sold_in = to_rows(
        df.groupby(["store_id", "region"]).size()
          .reset_index(name="sales_count"))

    # Product -> Category :
    sold_as = to_rows(
        df.groupby(["product_id", "category"]).size()
          .reset_index(name="sales_count"))

    # holiday_promotion
    promo_df = df[df["holiday_promotion"] == 1]
    promo_stores = to_rows(
        promo_df.groupby("store_id").size().reset_index(name="sales_count"))
    promo_products = to_rows(
        promo_df.groupby("product_id").size().reset_index(name="sales_count"))

    # Apply schema changes separately, then commit the reset and load together.
    with GraphDatabase.driver(uri, auth=auth) as driver:
        with driver.session(database=database) as session:
            for statement in CONSTRAINTS:
                session.run(statement).consume()

            with session.begin_transaction() as tx:
                tx.run("MATCH (n) DETACH DELETE n")


                # run th nodes
                tx.run("UNWIND $rows AS row MERGE (:Store    {store_id:   row.store_id})",   rows=stores)
                tx.run("UNWIND $rows AS row MERGE (:Product  {product_id: row.product_id})", rows=products)
                tx.run("UNWIND $rows AS row MERGE (:Category {name: row.category})",         rows=categories)
                tx.run("UNWIND $rows AS row MERGE (:Region   {name: row.region})",           rows=regions)
                tx.run('MERGE (:Promotion {name: "Holiday Promotion"})')
                print(" Nodes: Store / Product / Category / Region / Promotion")

                # Run the relationships.
                tx.run("""
                    UNWIND $rows AS row
                    MATCH (s:Store   {store_id:   row.store_id})
                    MATCH (p:Product {product_id: row.product_id})
                    MERGE (s)-[r:SELLS]->(p)
                    SET r.sales_count = row.sales_count, r.total_units_sold = row.total_units_sold
                """, rows=sells)

                tx.run("""
                    UNWIND $rows AS row
                    MATCH (s:Store  {store_id: row.store_id})
                    MATCH (r:Region {name:     row.region})
                    MERGE (s)-[x:SOLD_IN]->(r)
                    SET x.sales_count = row.sales_count
                """, rows=sold_in)

                tx.run("""
                    UNWIND $rows AS row
                    MATCH (p:Product  {product_id: row.product_id})
                    MATCH (c:Category {name:       row.category})
                    MERGE (p)-[x:SOLD_AS]->(c)
                    SET x.sales_count = row.sales_count
                """, rows=sold_as)

                tx.run("""
                    UNWIND $rows AS row
                    MATCH (s:Store {store_id: row.store_id})
                    MATCH (m:Promotion {name: "Holiday Promotion"})
                    MERGE (s)-[x:RUNS_PROMOTION]->(m)
                    SET x.sales_count = row.sales_count
                """, rows=promo_stores)

                tx.run("""
                    UNWIND $rows AS row
                    MATCH (m:Promotion {name: "Holiday Promotion"})
                    MATCH (p:Product   {product_id: row.product_id})
                    MERGE (m)-[x:APPLIES_TO]->(p)
                    SET x.sales_count = row.sales_count
                """, rows=promo_products)
                print(" Relationships: SELLS / SOLD_IN / SOLD_AS / RUNS_PROMOTION / APPLIES_TO")

                # Print the resulting counts.

                for label in ["Store", "Product", "Category", "Region", "Promotion"]:
                    n = tx.run(f"MATCH (x:{label}) RETURN count(x) AS c").single()["c"]
                    print(f"   {label:<10} {n}")
                for row in tx.run("MATCH ()-[r]->() RETURN type(r) AS t, count(r) AS c ORDER BY t"):
                    print(f"   [{row['t']}]  {row['c']}")
                tx.commit()


if __name__ == "__main__":
    seed_sales_graph()
