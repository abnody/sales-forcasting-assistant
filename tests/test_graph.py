"""Knowledge-graph tool tests: graph.query.query_business_graph.

Unit tests replace the Neo4j driver with a mock, so no database is needed.
Real Neo4j integration tests are in tests/test_graph_neo4j.py.
"""

import json
import os
from unittest.mock import patch

import pytest
from neo4j.exceptions import AuthError, CypherSyntaxError, ServiceUnavailable

from agent import tools
from agent.tools import run_tool
from conftest import FAKE_NEO4J_SETTINGS, fake_neo4j_driver
from graph import config as graph_config
from graph import query as graph_query
from graph.query import PRODUCT_STORES, query_business_graph

P0001 = {"product_id": "P0001", "stores": [
    {"store_id": "S001", "sales_count": 731, "total_units_sold": 100371},
    {"store_id": "S002", "sales_count": 731, "total_units_sold": 99012},
]}


def run_with_driver(product_id, factory, settings=FAKE_NEO4J_SETTINGS):
    with patch.object(graph_query, "connection_settings", return_value=settings), \
         patch.object(graph_query.GraphDatabase, "driver", factory):
        return query_business_graph(product_id)


def test_valid_product_query(record_property):
    """GRAPH-01 | Valid product query (P0001) against a mocked Neo4j driver | status=success with product_id and per-store sales totals"""
    factory = fake_neo4j_driver(P0001)
    response = run_with_driver("P0001", factory)
    assert response == {"status": "success", "result": P0001, "error": None}
    record_property("actual", f"success, {len(response['result']['stores'])} stores")


def test_query_is_parameterized_and_read_only(record_property):
    """GRAPH-02 | How the Cypher query is sent | Fixed Cypher with product_id as a bound parameter, READ session on the configured database, input whitespace stripped"""
    factory = fake_neo4j_driver(P0001)
    run_with_driver("  P0001 ", factory)
    uri, auth, database = FAKE_NEO4J_SETTINGS
    factory.assert_called_once_with(uri, auth=auth, connection_timeout=5)
    factory.return_value.session.assert_called_once_with(database=database, default_access_mode="READ")
    factory.session.run.assert_called_once_with(PRODUCT_STORES, product_id="P0001")
    record_property("actual", "parameterized query in READ mode")


def test_output_structure_is_json_serializable(record_property):
    """GRAPH-03 | Output structure | Keys status/result/error; each store has store_id, sales_count, total_units_sold; JSON-serializable"""
    response = run_with_driver("P0001", fake_neo4j_driver(P0001))
    assert set(response) == {"status", "result", "error"}
    for store in response["result"]["stores"]:
        assert set(store) == {"store_id", "sales_count", "total_units_sold"}
    json.dumps(response, allow_nan=False)
    record_property("actual", "contract keys present; JSON OK")


@pytest.mark.parametrize("product_id", ["", "   ", None, 1])
def test_missing_or_invalid_input(record_property, product_id):
    """GRAPH-04 | Missing, blank or non-string product_id | INVALID_INPUT error; no database connection attempted"""
    factory = fake_neo4j_driver(P0001)
    response = run_with_driver(product_id, factory)
    factory.assert_not_called()
    assert response["status"] == "error"
    assert response["error"]["code"] == "INVALID_INPUT"
    record_property("actual", f"{product_id!r} -> INVALID_INPUT")


def test_unknown_product(record_property):
    """GRAPH-05 | Product that does not exist in the graph (P9999) | UNKNOWN_PRODUCT error"""
    response = run_with_driver("P9999", fake_neo4j_driver(missing=True))
    assert response["status"] == "error"
    assert response["error"] == {"code": "UNKNOWN_PRODUCT", "message": "No product found for ID P9999."}
    record_property("actual", response["error"]["message"])


def test_product_without_stores(record_property):
    """GRAPH-06 | Known product that no store sold | status=success with an empty store list"""
    response = run_with_driver("P0020", fake_neo4j_driver({"product_id": "P0020", "stores": []}))
    assert response["status"] == "success"
    assert response["result"]["stores"] == []
    record_property("actual", "success, stores=[]")


@pytest.mark.parametrize(
    "error",
    [ServiceUnavailable("Couldn't connect to neo4j.invalid:7687"), AuthError("bad credentials"),
     CypherSyntaxError("Invalid input 'MATC'")],
    ids=["connection_refused", "authentication", "invalid_query"],
)
def test_database_failures(record_property, error):
    """GRAPH-07 | Neo4j connection failure, authentication failure or invalid Cypher | DATABASE_ERROR with a generic message (no host or driver details leaked)"""
    if isinstance(error, ServiceUnavailable):
        factory = fake_neo4j_driver(P0001)
        factory.side_effect = error
    else:
        factory = fake_neo4j_driver(P0001, error=error)
    response = run_with_driver("P0001", factory)
    assert response == {"status": "error", "result": None, "error": {
        "code": "DATABASE_ERROR", "message": "Unable to query the configured sales database."}}
    assert "neo4j.invalid" not in json.dumps(response)
    record_property("actual", f"{type(error).__name__} -> DATABASE_ERROR")


def test_missing_configuration(record_property):
    """GRAPH-08 | NEO4J_* settings missing from both .env and the environment | CONFIGURATION_ERROR listing the missing names; no connection attempted"""
    blank = {name: "" for name in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE")}
    factory = fake_neo4j_driver(P0001)
    with patch.object(graph_config, "dotenv_values", return_value={}), \
         patch.dict(os.environ, blank), \
         patch.object(graph_query.GraphDatabase, "driver", factory):
        response = query_business_graph("P0001")
    factory.assert_not_called()
    assert response["error"]["code"] == "CONFIGURATION_ERROR"
    assert "NEO4J_PASSWORD" in response["error"]["message"]
    record_property("actual", response["error"]["message"])


def test_system_database_rejected(record_property):
    """GRAPH-09 | NEO4J_DATABASE set to 'system' | CONFIGURATION_ERROR (the seed would otherwise target the wrong database)"""
    settings = {"NEO4J_URI": "bolt://x:7687", "NEO4J_USERNAME": "neo4j",
                "NEO4J_PASSWORD": "pw", "NEO4J_DATABASE": "system"}
    with patch.object(graph_config, "dotenv_values", return_value={}), patch.dict(os.environ, settings):
        response = query_business_graph("P0001")
    assert response["error"] == {"code": "CONFIGURATION_ERROR", "message": "NEO4J_DATABASE must name the sales database."}
    record_property("actual", response["error"]["message"])


def test_environment_overrides_env_file(record_property):
    """GRAPH-10 | Same setting in .env and in the shell environment | Shell environment value wins"""
    file_values = {"NEO4J_URI": "bolt://from-file:7687", "NEO4J_USERNAME": "file",
                   "NEO4J_PASSWORD": "file-pw", "NEO4J_DATABASE": "file-db"}
    with patch.object(graph_config, "dotenv_values", return_value=file_values), \
         patch.dict(os.environ, {"NEO4J_DATABASE": "sales"}):
        uri, _, database = graph_config.connection_settings()
    assert (uri, database) == ("bolt://from-file:7687", "sales")
    record_property("actual", "database=sales (environment) over file-db (.env)")


@pytest.mark.parametrize("product_id", ["P1", "p0001", "P0001; MATCH (n) DETACH DELETE n"])
def test_tool_layer_rejects_malformed_product_ids(record_property, product_id):
    """GRAPH-11 | Malformed product ID from the LLM, including a Cypher-injection attempt | INVALID_INPUT from the tool schema; database not contacted"""
    factory = fake_neo4j_driver(P0001)
    with patch.object(graph_query, "connection_settings", return_value=FAKE_NEO4J_SETTINGS), \
         patch.object(graph_query.GraphDatabase, "driver", factory):
        output = run_tool("query_business_graph", {"product_id": product_id})
    factory.assert_not_called()
    assert output["error"]["code"] == "INVALID_INPUT"
    record_property("actual", f"{product_id!r} -> INVALID_INPUT")


def test_tool_layer_passes_database_error_code(record_property):
    """GRAPH-12 | Database down while the agent calls the tool | Agent sees {status: error, error.code: DATABASE_ERROR}"""
    factory = fake_neo4j_driver(P0001)
    factory.side_effect = ServiceUnavailable("down")
    with patch.object(graph_query, "connection_settings", return_value=FAKE_NEO4J_SETTINGS), \
         patch.object(graph_query.GraphDatabase, "driver", factory):
        output = run_tool("query_business_graph", {"product_id": "P0001"})
    assert output == {"status": "error", "result": None, "error": {
        "code": "DATABASE_ERROR", "message": "Unable to query the configured sales database."}}
    record_property("actual", "DATABASE_ERROR passed through")


# ------------------------------------------------------ additional query types

@pytest.mark.parametrize(
    ("arguments", "cypher", "parameters", "data"),
    [
        ({"query_type": "products_for_store", "store_id": "S001"}, graph_query.STORE_PRODUCTS, {"store_id": "S001"},
         {"store_id": "S001", "rows": [{"product_id": "P0001", "sales_count": 731, "total_units_sold": 100371}]}),
        ({"query_type": "store_regions", "store_id": "S001"}, graph_query.STORE_REGIONS, {"store_id": "S001"},
         {"store_id": "S001", "rows": [{"region": "East", "sales_count": 3675}]}),
        ({"query_type": "product_categories", "product_id": "P0001"}, graph_query.PRODUCT_CATEGORIES,
         {"product_id": "P0001"}, {"product_id": "P0001", "rows": [{"category": "Groceries", "sales_count": 763}]}),
        ({"query_type": "promotion_stores"}, graph_query.PROMOTION_STORES, {},
         {"rows": [{"store_id": "S001", "promotion": "Holiday Promotion", "sales_count": 7232}]}),
        ({"query_type": "product_promotions", "product_id": "P0001"}, graph_query.PRODUCT_PROMOTIONS,
         {"product_id": "P0001"}, {"product_id": "P0001", "rows": [{"promotion": "Holiday Promotion", "sales_count": 1788}]}),
    ],
    ids=["products_for_store", "store_regions", "product_categories", "promotion_stores", "product_promotions"],
)
def test_query_types(record_property, arguments, cypher, parameters, data):
    """GRAPH-13 | Each additional query_type with a mocked driver | Its own fixed Cypher with only the needed ID bound; result = {query_type, <id>, rows}"""
    factory = fake_neo4j_driver(data)
    with patch.object(graph_query, "connection_settings", return_value=FAKE_NEO4J_SETTINGS),          patch.object(graph_query.GraphDatabase, "driver", factory):
        response = query_business_graph(**arguments)
    factory.session.run.assert_called_once_with(cypher, **parameters)
    assert response == {"status": "success", "result": {"query_type": arguments["query_type"], **data}, "error": None}
    json.dumps(response, allow_nan=False)
    record_property("actual", f"{arguments['query_type']} -> {len(data['rows'])} row(s)")


@pytest.mark.parametrize(
    "arguments",
    [{"query_type": "products_for_store"}, {"query_type": "store_regions", "store_id": " "},
     {"query_type": "product_categories"}, {"query_type": "product_promotions", "store_id": "S001"},
     {"query_type": "suppliers", "product_id": "P0001"}],
)
def test_query_type_missing_or_invalid(record_property, arguments):
    """GRAPH-14 | query_type without the ID it needs, or an unsupported query_type (e.g. suppliers) | INVALID_INPUT; no database connection"""
    factory = fake_neo4j_driver({})
    with patch.object(graph_query, "connection_settings", return_value=FAKE_NEO4J_SETTINGS),          patch.object(graph_query.GraphDatabase, "driver", factory):
        response = query_business_graph(**arguments)
    factory.assert_not_called()
    assert response["error"]["code"] == "INVALID_INPUT"
    record_property("actual", f"{arguments} -> {response['error']['message']}")


def test_unknown_store(record_property):
    """GRAPH-15 | Store-based query for a store that does not exist | UNKNOWN_STORE error"""
    factory = fake_neo4j_driver(missing=True)
    with patch.object(graph_query, "connection_settings", return_value=FAKE_NEO4J_SETTINGS),          patch.object(graph_query.GraphDatabase, "driver", factory):
        response = query_business_graph(query_type="store_regions", store_id="S999")
    assert response["error"] == {"code": "UNKNOWN_STORE", "message": "No store found for ID S999."}
    record_property("actual", response["error"]["message"])


@pytest.mark.parametrize(
    "arguments",
    [{"query_type": "store_regions", "store_id": "S1"}, {"query_type": "store_regions", "store_id": "S001; MATCH (n) DELETE n"},
     {"query_type": "all_nodes"}],
)
def test_tool_layer_validates_query_type_arguments(record_property, arguments):
    """GRAPH-16 | Malformed store ID or unknown query_type from the LLM | INVALID_INPUT from the tool schema; database not contacted"""
    factory = fake_neo4j_driver({})
    with patch.object(graph_query, "connection_settings", return_value=FAKE_NEO4J_SETTINGS),          patch.object(graph_query.GraphDatabase, "driver", factory):
        output = run_tool("query_business_graph", arguments)
    factory.assert_not_called()
    assert output["error"]["code"] == "INVALID_INPUT"
    record_property("actual", f"{arguments} -> INVALID_INPUT")


def test_tool_schema_lists_query_types(record_property):
    """GRAPH-17 | query_business_graph schema shown to the LLM | query_type enum with all 6 types, default stores_for_product"""
    schema = tools._TOOLS_BY_NAME["query_business_graph"].tool_call_schema.model_json_schema()
    prop = schema["properties"]["query_type"]
    assert prop["enum"] == list(graph_query.QUERY_TYPES)
    assert prop["default"] == "stores_for_product"
    record_property("actual", f"enum={prop['enum']}")
