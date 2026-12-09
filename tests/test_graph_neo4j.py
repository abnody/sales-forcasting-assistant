"""Real Neo4j integration tests for graph/query.py (marker ``neo4j``).

They run against the database configured in .env (NEO4J_*). Expected values are computed from
data/processed/cleaned_sales.csv, the same file graph/seed.py loads, so each test checks that the
live graph and the query tool agree with the source data. These tests only read; they never seed.
When Neo4j is not configured or not reachable, every test is reported as BLOCKED.
"""

import os
from unittest.mock import patch

import pandas as pd
import pytest
from neo4j import GraphDatabase

from conftest import ROOT, neo4j_blocker
from graph.config import connection_settings
from graph.query import query_business_graph

pytestmark = pytest.mark.neo4j


@pytest.fixture(scope="module", autouse=True)
def require_neo4j():
    reason = neo4j_blocker()
    if reason:
        pytest.skip(reason)


@pytest.fixture(scope="module")
def sales():
    return pd.read_csv(ROOT / "data" / "processed" / "cleaned_sales.csv")


def read(cypher, **parameters):
    uri, auth, database = connection_settings()
    with GraphDatabase.driver(uri, auth=auth) as driver:
        with driver.session(database=database, default_access_mode="READ") as session:
            return [record.data() for record in session.run(cypher, **parameters)]


def ok(response):
    assert response["status"] == "success", response
    assert response["error"] is None
    return response["result"]


def test_graph_matches_source_data(sales, record_property):
    """NEO4J-01 | Live database: node and relationship counts vs the cleaned CSV | 5 Store, 20 Product, 5 Category, 4 Region, 1 Promotion; SELLS/SOLD_IN/SOLD_AS/RUNS_PROMOTION/APPLIES_TO counts equal the CSV groupings"""
    nodes = {row["label"]: row["n"] for row in read("MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n")}
    rels = {row["t"]: row["n"] for row in read("MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS n")}
    promo = sales[sales["holiday_promotion"] == 1]
    assert nodes == {"Store": sales["store_id"].nunique(), "Product": sales["product_id"].nunique(),
                     "Category": sales["category"].nunique(), "Region": sales["region"].nunique(), "Promotion": 1}
    assert rels == {
        "SELLS": len(sales.groupby(["store_id", "product_id"])),
        "SOLD_IN": len(sales.groupby(["store_id", "region"])),
        "SOLD_AS": len(sales.groupby(["product_id", "category"])),
        "RUNS_PROMOTION": promo["store_id"].nunique(),
        "APPLIES_TO": promo["product_id"].nunique(),
    }
    record_property("actual", f"nodes={nodes}; rels={rels}")


def test_constraints_exist(record_property):
    """NEO4J-02 | Live database: uniqueness constraints from graph/schema.cypher | store_id_unique and product_id_unique present"""
    names = {row["name"] for row in read("SHOW CONSTRAINTS YIELD name RETURN name")}
    assert {"store_id_unique", "product_id_unique"} <= names
    record_property("actual", f"constraints={sorted(names)}")


def test_stores_for_product(sales, record_property):
    """NEO4J-03 | "Which stores sold product P0001?" (default query) | S001–S005 with sales_count and total_units_sold equal to the CSV sums"""
    result = ok(query_business_graph(product_id="P0001"))
    expected = (sales[sales["product_id"] == "P0001"].groupby("store_id")["units_sold"]
                .agg(["size", "sum"]).reset_index())
    assert result["product_id"] == "P0001"
    assert result["stores"] == [
        {"store_id": row.store_id, "sales_count": int(row.size), "total_units_sold": int(row.sum)}
        for row in expected.itertuples()]
    record_property("actual", ", ".join(f"{s['store_id']}={s['total_units_sold']}" for s in result["stores"]))


def test_products_for_store(sales, record_property):
    """NEO4J-04 | "Which products are sold by store S001?" (products_for_store) | 20 products with totals equal to the CSV sums"""
    result = ok(query_business_graph(query_type="products_for_store", store_id="S001"))
    expected = sales[sales["store_id"] == "S001"].groupby("product_id")["units_sold"].sum()
    assert [row["product_id"] for row in result["rows"]] == list(expected.index)
    assert {row["product_id"]: row["total_units_sold"] for row in result["rows"]} == expected.astype(int).to_dict()
    record_property("actual", f"{len(result['rows'])} products, first={result['rows'][0]}")


def test_store_regions(sales, record_property):
    """NEO4J-05 | "Which region does store S001 operate in?" (store_regions) | The regions recorded for S001 with record counts equal to the CSV (the source data lists 4 regions per store)"""
    result = ok(query_business_graph(query_type="store_regions", store_id="S001"))
    expected = sales[sales["store_id"] == "S001"]["region"].value_counts().to_dict()
    assert {row["region"]: row["sales_count"] for row in result["rows"]} == expected
    counts = [row["sales_count"] for row in result["rows"]]
    assert counts == sorted(counts, reverse=True)
    record_property("actual", ", ".join(f"{r['region']}={r['sales_count']}" for r in result["rows"]))


def test_product_categories(sales, record_property):
    """NEO4J-06 | "Which category does product P0001 belong to?" (product_categories) | Categories recorded for P0001 with counts equal to the CSV (the source data lists 5 per product)"""
    result = ok(query_business_graph(query_type="product_categories", product_id="P0001"))
    expected = sales[sales["product_id"] == "P0001"]["category"].value_counts().to_dict()
    assert {row["category"]: row["sales_count"] for row in result["rows"]} == expected
    record_property("actual", ", ".join(f"{r['category']}={r['sales_count']}" for r in result["rows"]))


def test_promotion_stores(sales, record_property):
    """NEO4J-07 | "Which stores participated in holiday promotions?" (promotion_stores) | Every store with holiday-promotion records, counts equal to the CSV"""
    result = ok(query_business_graph(query_type="promotion_stores"))
    expected = sales[sales["holiday_promotion"] == 1].groupby("store_id").size().to_dict()
    assert {row["store_id"]: row["sales_count"] for row in result["rows"]} == expected
    assert {row["promotion"] for row in result["rows"]} == {"Holiday Promotion"}
    record_property("actual", ", ".join(f"{r['store_id']}={r['sales_count']}" for r in result["rows"]))


def test_product_promotions(sales, record_property):
    """NEO4J-08 | Promotions for product P0001 (product_promotions) | "Holiday Promotion" with the CSV count of promoted P0001 records"""
    result = ok(query_business_graph(query_type="product_promotions", product_id="P0001"))
    expected = int(((sales["product_id"] == "P0001") & (sales["holiday_promotion"] == 1)).sum())
    assert result["rows"] == [{"promotion": "Holiday Promotion", "sales_count": expected}]
    record_property("actual", str(result["rows"]))


@pytest.mark.parametrize(
    ("arguments", "code"),
    [
        ({"product_id": "P9999"}, "UNKNOWN_PRODUCT"),
        ({"query_type": "product_categories", "product_id": "P9999"}, "UNKNOWN_PRODUCT"),
        ({"query_type": "products_for_store", "store_id": "S999"}, "UNKNOWN_STORE"),
        ({"query_type": "store_regions", "store_id": "S0001"}, "UNKNOWN_STORE"),
    ],
)
def test_unknown_ids(record_property, arguments, code):
    """NEO4J-09 | Live query for an ID that does not exist (incl. S0001, which is not a valid store ID) | UNKNOWN_PRODUCT / UNKNOWN_STORE error"""
    response = query_business_graph(**arguments)
    assert response["status"] == "error"
    assert response["error"]["code"] == code
    record_property("actual", response["error"]["message"])


def test_wrong_password_against_real_server(record_property):
    """NEO4J-10 | Real server, wrong password (one attempt) | DATABASE_ERROR with a generic message; no credential echoed"""
    with patch.dict(os.environ, {"NEO4J_PASSWORD": "definitely-wrong-password"}):
        response = query_business_graph(product_id="P0001")
    assert response["error"] == {"code": "DATABASE_ERROR", "message": "Unable to query the configured sales database."}
    assert "definitely-wrong-password" not in str(response)
    record_property("actual", response["error"]["code"])


def test_unreachable_server(record_property):
    """NEO4J-11 | Real driver pointed at a closed port (bolt://127.0.0.1:7699) | DATABASE_ERROR within the 5 s connection timeout"""
    with patch.dict(os.environ, {"NEO4J_URI": "bolt://127.0.0.1:7699"}):
        response = query_business_graph(product_id="P0001")
    assert response["error"]["code"] == "DATABASE_ERROR"
    record_property("actual", response["error"]["code"])
