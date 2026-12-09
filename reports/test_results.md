# Test Results — Sales Forecasting Assistant

Generated automatically from an actual pytest run on 2026-12-09T23:34:33 (Python 3.14.6, live LLM tests enabled, pytest exit status 0).
The raw console output of the same run is in [`logs/pytest.log`](../logs/pytest.log).

## Summary

| Total | Passed | Failed | Skipped (not executed) | Blocked |
|---:|---:|---:|---:|---:|
| 168 | 168 | 0 | 0 | 0 |

Each pytest parametrized case counts as one test. **BLOCKED** means the test was written but could not run because an external service (Neo4j) is unavailable; it is *not* counted as passed.

### By component

| Component | Total | Passed | Failed | Skipped | Blocked |
|---|---:|---:|---:|---:|---:|
| ML | 25 | 25 | 0 | 0 | 0 |
| RAG | 24 | 24 | 0 | 0 | 0 |
| Graph (mocked unit) | 34 | 34 | 0 | 0 | 0 |
| Graph (live Neo4j) | 14 | 14 | 0 | 0 | 0 |
| Agent | 40 | 40 | 0 | 0 | 0 |
| Streamlit UI | 17 | 17 | 0 | 0 | 0 |
| Streamlit UI (existing team test) | 2 | 2 | 0 | 0 | 0 |
| LLM (existing M5 test) | 6 | 6 | 0 | 0 | 0 |
| LangGraph (existing M6 test) | 6 | 6 | 0 | 0 | 0 |

## Detailed results

| Test ID | Component | Test Scenario | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| ML-01 | ML | Valid prediction for S001 / P0001 on 2024-02-01 with all business inputs | status=success and a finite, non-negative predicted_units_sold | success, predicted_units_sold=149.09 | **PASSED** |
| ML-02 | ML | Output structure of a successful prediction | All contract keys present, identifiers echoed, JSON-serializable | keys=['date', 'forecast_type', 'model', 'model_version', 'note', 'predicted_units_sold', 'product_id', 'status', 'store_id', 'test_mae', 'tool'] | **PASSED** |
| ML-03 | ML | Reloaded model reproduces a notebook test-set prediction (artifacts/simple/test_predictions.csv) | Same value within 0.01 units | tool=120.48, notebook=120.48 | **PASSED** |
| ML-04 [product_id-P9999-Unknown product ID] | ML | Invalid product, store, season, date or numeric input passed straight to predict_sales | status=error with a message; no exception raised | product_id='P9999' -> error: Unknown product ID | **PASSED** |
| ML-04 [store_id-S999-Unknown store ID] | ML | Invalid product, store, season, date or numeric input passed straight to predict_sales | status=error with a message; no exception raised | store_id='S999' -> error: Unknown store ID | **PASSED** |
| ML-04 [seasonality-Monsoon-Invalid seasonality] | ML | Invalid product, store, season, date or numeric input passed straight to predict_sales | status=error with a message; no exception raised | seasonality='Monsoon' -> error: Invalid seasonality | **PASSED** |
| ML-04 [date-2024-13-45-None] | ML | Invalid product, store, season, date or numeric input passed straight to predict_sales | status=error with a message; no exception raised | date='2024-13-45' -> error: month must be in 1..12, not 13: 2024-13-45 | **PASSED** |
| ML-04 [date-not-a-date-None] | ML | Invalid product, store, season, date or numeric input passed straight to predict_sales | status=error with a message; no exception raised | date='not-a-date' -> error: Unknown datetime string format, unable to parse: not-a-date | **PASSED** |
| ML-04 [inventory_level--5-Negative values are not allowed] | ML | Invalid product, store, season, date or numeric input passed straight to predict_sales | status=error with a message; no exception raised | inventory_level=-5 -> error: Negative values are not allowed | **PASSED** |
| ML-04 [discount-150-Discount must be between 0 and 100] | ML | Invalid product, store, season, date or numeric input passed straight to predict_sales | status=error with a message; no exception raised | discount=150 -> error: Discount must be between 0 and 100 | **PASSED** |
| ML-04 [holiday_promotion-5-Promotion must be 0 or 1] | ML | Invalid product, store, season, date or numeric input passed straight to predict_sales | status=error with a message; no exception raised | holiday_promotion=5 -> error: Promotion must be 0 or 1 | **PASSED** |
| ML-04 [price-nan-Inputs must be finite numbers] | ML | Invalid product, store, season, date or numeric input passed straight to predict_sales | status=error with a message; no exception raised | price=nan -> error: Inputs must be finite numbers | **PASSED** |
| ML-05 | ML | Required input (product_id) missing when calling predict_sales directly | TypeError: Python refuses the call (no silent default) | TypeError raised for missing product_id | **PASSED** |
| ML-06 | ML | Saved model cannot be loaded (artifact missing) | status=error with a message instead of a crash | error: sales_model.joblib | **PASSED** |
| ML-07 | ML | Model returns a non-finite prediction (NaN) | status=error 'Invalid model prediction' | error: Invalid model prediction | **PASSED** |
| ML-08 | ML | Model returns a negative number of units | Prediction clamped to 0 | predicted_units_sold=0 | **PASSED** |
| ML-09 | ML | predict_sales called through the agent tool layer with valid arguments | {status: success, result: {...}, error: null} | success, 149.09 units | **PASSED** |
| ML-10 [change0-product_id] | ML | Missing or malformed arguments from the LLM (missing product, bad format, impossible date) | INVALID_INPUT error naming the field; model never called | {'product_id': None} -> INVALID_INPUT: product_id (Field required) | **PASSED** |
| ML-10 [change1-product_id] | ML | Missing or malformed arguments from the LLM (missing product, bad format, impossible date) | INVALID_INPUT error naming the field; model never called | {'product_id': 'Widget'} -> INVALID_INPUT: product_id (String should match pattern '^P\d{4}$') | **PASSED** |
| ML-10 [change2-date] | ML | Missing or malformed arguments from the LLM (missing product, bad format, impossible date) | INVALID_INPUT error naming the field; model never called | {'date': '2024-02-30'} -> INVALID_INPUT: date (Value error, day 30 must be in range 1..29 for month 2 in year 2024) | **PASSED** |
| ML-10 [change3-date] | ML | Missing or malformed arguments from the LLM (missing product, bad format, impossible date) | INVALID_INPUT error naming the field; model never called | {'date': '01/02/2024'} -> INVALID_INPUT: date (String should match pattern '^[0-9]{4}-[0-9]{2}-[0-9]{2}$') | **PASSED** |
| ML-10 [change4-discount] | ML | Missing or malformed arguments from the LLM (missing product, bad format, impossible date) | INVALID_INPUT error naming the field; model never called | {'discount': 101} -> INVALID_INPUT: discount (Input should be less than or equal to 100) | **PASSED** |
| ML-10 [change5-holiday_promotion] | ML | Missing or malformed arguments from the LLM (missing product, bad format, impossible date) | INVALID_INPUT error naming the field; model never called | {'holiday_promotion': 'yes'} -> INVALID_INPUT: holiday_promotion (Input should be a valid integer) | **PASSED** |
| ML-12 | ML | Regression for bug QA-01: seasonality allowed values in the LLM tool schema | Schema exposes enum [Spring, Summer, Autumn, Winter]; 'Holiday' rejected as INVALID_INPUT before the model runs | enum=['Spring', 'Summer', 'Autumn', 'Winter']; 'Holiday' -> INVALID_INPUT | **PASSED** |
| ML-11 | ML | Well-formed but unknown product (P0999) through the tool layer | Error code UNKNOWN_PRODUCT | UNKNOWN_PRODUCT: Unknown product ID | **PASSED** |
| RAG-01 | RAG | Real search: "What should a monthly sales report include?" | status=success; top passage from sales_policy.txt mentions actual sales, forecasted sales and performance differences | sales_policy.txt p.1, distance=0.528 | **PASSED** |
| RAG-02 | RAG | Structure of a real search result | Every passage has content, source, page and numeric distance; JSON-serializable; at most top_k passages | 1 passage(s), keys=['content', 'distance', 'page', 'source'] | **PASSED** |
| RAG-03 | RAG | Retrieved policy keeps its "synthetic data" label | Passage text contains 'SYNTHETIC DATA - FOR TESTING ONLY' | label present in retrieved passage | **PASSED** |
| RAG-04 | RAG | Real search with an unrelated question ("weather forecast for Paris") | Still returns a well-formed result, but with a larger distance than the relevant question (no relevance threshold exists) | unrelated distance=0.807 > relevant distance=0.528 | **PASSED** |
| RAG-05 | RAG | Empty, blank or non-string query | status=error 'Query must be a non-empty string.'; ChromaDB not opened | query='' -> error | **PASSED** |
| RAG-05 [   ] | RAG | Empty, blank or non-string query | status=error 'Query must be a non-empty string.'; ChromaDB not opened | query='   ' -> error | **PASSED** |
| RAG-05 [None] | RAG | Empty, blank or non-string query | status=error 'Query must be a non-empty string.'; ChromaDB not opened | query=None -> error | **PASSED** |
| RAG-05 [42] | RAG | Empty, blank or non-string query | status=error 'Query must be a non-empty string.'; ChromaDB not opened | query=42 -> error | **PASSED** |
| RAG-06 [0] | RAG | top_k that is not a positive integer | status=error 'top_k must be a positive integer.' | top_k=0 -> error | **PASSED** |
| RAG-06 [-1] | RAG | top_k that is not a positive integer | status=error 'top_k must be a positive integer.' | top_k=-1 -> error | **PASSED** |
| RAG-06 [True] | RAG | top_k that is not a positive integer | status=error 'top_k must be a positive integer.' | top_k=True -> error | **PASSED** |
| RAG-06 [3] | RAG | top_k that is not a positive integer | status=error 'top_k must be a positive integer.' | top_k='3' -> error | **PASSED** |
| RAG-06 [2.5] | RAG | top_k that is not a positive integer | status=error 'top_k must be a positive integer.' | top_k=2.5 -> error | **PASSED** |
| RAG-07 | RAG | Vector collection exists but holds no documents | status=no_results, empty result; agent layer maps it to success with [] | no_results -> agent sees success with [] | **PASSED** |
| RAG-08 | RAG | ChromaDB query returns no documents | status=no_results | no_results; n_results capped to collection size 3 | **PASSED** |
| RAG-09 | RAG | Stored chunk without source/page metadata | Passage returned with source='Unknown' and page='Unknown' | source/page = Unknown | **PASSED** |
| RAG-10 [client] | RAG | Vector database unavailable (client, collection or query fails) | status=error with result=[]; agent layer returns TOOL_ERROR without internal details | PersistentClient failure -> error; agent sees TOOL_ERROR | **PASSED** |
| RAG-10 [collection] | RAG | Vector database unavailable (client, collection or query fails) | status=error with result=[]; agent layer returns TOOL_ERROR without internal details | get_collection failure -> error; agent sees TOOL_ERROR | **PASSED** |
| RAG-10 [query] | RAG | Vector database unavailable (client, collection or query fails) | status=error with result=[]; agent layer returns TOOL_ERROR without internal details | query failure -> error; agent sees TOOL_ERROR | **PASSED** |
| RAG-11 | RAG | Real search through the agent tool layer | {status: success, result: [passages with source/page], error: null} | 1 passage(s) from sales_policy.txt | **PASSED** |
| RAG-12 [arguments0] | RAG | Invalid search arguments from the LLM (missing/empty query, top_k=0, unknown field) | INVALID_INPUT error | {} -> INVALID_INPUT | **PASSED** |
| RAG-12 [arguments1] | RAG | Invalid search arguments from the LLM (missing/empty query, top_k=0, unknown field) | INVALID_INPUT error | {'query': ''} -> INVALID_INPUT | **PASSED** |
| RAG-12 [arguments2] | RAG | Invalid search arguments from the LLM (missing/empty query, top_k=0, unknown field) | INVALID_INPUT error | {'query': 'ok', 'top_k': 0} -> INVALID_INPUT | **PASSED** |
| RAG-12 [arguments3] | RAG | Invalid search arguments from the LLM (missing/empty query, top_k=0, unknown field) | INVALID_INPUT error | {'query': 'ok', 'extra': 1} -> INVALID_INPUT | **PASSED** |
| GRAPH-01 | Graph (mocked unit) | Valid product query (P0001) against a mocked Neo4j driver | status=success with product_id and per-store sales totals | success, 2 stores | **PASSED** |
| GRAPH-02 | Graph (mocked unit) | How the Cypher query is sent | Fixed Cypher with product_id as a bound parameter, READ session on the configured database, input whitespace stripped | parameterized query in READ mode | **PASSED** |
| GRAPH-03 | Graph (mocked unit) | Output structure | Keys status/result/error; each store has store_id, sales_count, total_units_sold; JSON-serializable | contract keys present; JSON OK | **PASSED** |
| GRAPH-04 | Graph (mocked unit) | Missing, blank or non-string product_id | INVALID_INPUT error; no database connection attempted | '' -> INVALID_INPUT | **PASSED** |
| GRAPH-04 [   ] | Graph (mocked unit) | Missing, blank or non-string product_id | INVALID_INPUT error; no database connection attempted | '   ' -> INVALID_INPUT | **PASSED** |
| GRAPH-04 [None] | Graph (mocked unit) | Missing, blank or non-string product_id | INVALID_INPUT error; no database connection attempted | None -> INVALID_INPUT | **PASSED** |
| GRAPH-04 [1] | Graph (mocked unit) | Missing, blank or non-string product_id | INVALID_INPUT error; no database connection attempted | 1 -> INVALID_INPUT | **PASSED** |
| GRAPH-05 | Graph (mocked unit) | Product that does not exist in the graph (P9999) | UNKNOWN_PRODUCT error | No product found for ID P9999. | **PASSED** |
| GRAPH-06 | Graph (mocked unit) | Known product that no store sold | status=success with an empty store list | success, stores=[] | **PASSED** |
| GRAPH-07 [connection_refused] | Graph (mocked unit) | Neo4j connection failure, authentication failure or invalid Cypher | DATABASE_ERROR with a generic message (no host or driver details leaked) | ServiceUnavailable -> DATABASE_ERROR | **PASSED** |
| GRAPH-07 [authentication] | Graph (mocked unit) | Neo4j connection failure, authentication failure or invalid Cypher | DATABASE_ERROR with a generic message (no host or driver details leaked) | AuthError -> DATABASE_ERROR | **PASSED** |
| GRAPH-07 [invalid_query] | Graph (mocked unit) | Neo4j connection failure, authentication failure or invalid Cypher | DATABASE_ERROR with a generic message (no host or driver details leaked) | CypherSyntaxError -> DATABASE_ERROR | **PASSED** |
| GRAPH-08 | Graph (mocked unit) | NEO4J_* settings missing from both .env and the environment | CONFIGURATION_ERROR listing the missing names; no connection attempted | Set these values in .env or in the environment: NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD, NEO4J_DATABASE | **PASSED** |
| GRAPH-09 | Graph (mocked unit) | NEO4J_DATABASE set to 'system' | CONFIGURATION_ERROR (the seed would otherwise target the wrong database) | NEO4J_DATABASE must name the sales database. | **PASSED** |
| GRAPH-10 | Graph (mocked unit) | Same setting in .env and in the shell environment | Shell environment value wins | database=sales (environment) over file-db (.env) | **PASSED** |
| GRAPH-11 [P1] | Graph (mocked unit) | Malformed product ID from the LLM, including a Cypher-injection attempt | INVALID_INPUT from the tool schema; database not contacted | 'P1' -> INVALID_INPUT | **PASSED** |
| GRAPH-11 [p0001] | Graph (mocked unit) | Malformed product ID from the LLM, including a Cypher-injection attempt | INVALID_INPUT from the tool schema; database not contacted | 'p0001' -> INVALID_INPUT | **PASSED** |
| GRAPH-11 [P0001; MATCH (n) DETACH DELETE n] | Graph (mocked unit) | Malformed product ID from the LLM, including a Cypher-injection attempt | INVALID_INPUT from the tool schema; database not contacted | 'P0001; MATCH (n) DETACH DELETE n' -> INVALID_INPUT | **PASSED** |
| GRAPH-12 | Graph (mocked unit) | Database down while the agent calls the tool | Agent sees {status: error, error.code: DATABASE_ERROR} | DATABASE_ERROR passed through | **PASSED** |
| GRAPH-13 [products_for_store] | Graph (mocked unit) | Each additional query_type with a mocked driver | Its own fixed Cypher with only the needed ID bound; result = {query_type, <id>, rows} | products_for_store -> 1 row(s) | **PASSED** |
| GRAPH-13 [store_regions] | Graph (mocked unit) | Each additional query_type with a mocked driver | Its own fixed Cypher with only the needed ID bound; result = {query_type, <id>, rows} | store_regions -> 1 row(s) | **PASSED** |
| GRAPH-13 [product_categories] | Graph (mocked unit) | Each additional query_type with a mocked driver | Its own fixed Cypher with only the needed ID bound; result = {query_type, <id>, rows} | product_categories -> 1 row(s) | **PASSED** |
| GRAPH-13 [promotion_stores] | Graph (mocked unit) | Each additional query_type with a mocked driver | Its own fixed Cypher with only the needed ID bound; result = {query_type, <id>, rows} | promotion_stores -> 1 row(s) | **PASSED** |
| GRAPH-13 [product_promotions] | Graph (mocked unit) | Each additional query_type with a mocked driver | Its own fixed Cypher with only the needed ID bound; result = {query_type, <id>, rows} | product_promotions -> 1 row(s) | **PASSED** |
| GRAPH-14 [arguments0] | Graph (mocked unit) | query_type without the ID it needs, or an unsupported query_type (e.g. suppliers) | INVALID_INPUT; no database connection | {'query_type': 'products_for_store'} -> store_id must be a non-empty string. | **PASSED** |
| GRAPH-14 [arguments1] | Graph (mocked unit) | query_type without the ID it needs, or an unsupported query_type (e.g. suppliers) | INVALID_INPUT; no database connection | {'query_type': 'store_regions', 'store_id': ' '} -> store_id must be a non-empty string. | **PASSED** |
| GRAPH-14 [arguments2] | Graph (mocked unit) | query_type without the ID it needs, or an unsupported query_type (e.g. suppliers) | INVALID_INPUT; no database connection | {'query_type': 'product_categories'} -> product_id must be a non-empty string. | **PASSED** |
| GRAPH-14 [arguments3] | Graph (mocked unit) | query_type without the ID it needs, or an unsupported query_type (e.g. suppliers) | INVALID_INPUT; no database connection | {'query_type': 'product_promotions', 'store_id': 'S001'} -> product_id must be a non-empty string. | **PASSED** |
| GRAPH-14 [arguments4] | Graph (mocked unit) | query_type without the ID it needs, or an unsupported query_type (e.g. suppliers) | INVALID_INPUT; no database connection | {'query_type': 'suppliers', 'product_id': 'P0001'} -> query_type must be one of: stores_for_product, products_for_store, store_regions, product_categories, promotion_stores, product_promotions. | **PASSED** |
| GRAPH-15 | Graph (mocked unit) | Store-based query for a store that does not exist | UNKNOWN_STORE error | No store found for ID S999. | **PASSED** |
| GRAPH-16 [arguments0] | Graph (mocked unit) | Malformed store ID or unknown query_type from the LLM | INVALID_INPUT from the tool schema; database not contacted | {'query_type': 'store_regions', 'store_id': 'S1'} -> INVALID_INPUT | **PASSED** |
| GRAPH-16 [arguments1] | Graph (mocked unit) | Malformed store ID or unknown query_type from the LLM | INVALID_INPUT from the tool schema; database not contacted | {'query_type': 'store_regions', 'store_id': 'S001; MATCH (n) DELETE n'} -> INVALID_INPUT | **PASSED** |
| GRAPH-16 [arguments2] | Graph (mocked unit) | Malformed store ID or unknown query_type from the LLM | INVALID_INPUT from the tool schema; database not contacted | {'query_type': 'all_nodes'} -> INVALID_INPUT | **PASSED** |
| GRAPH-17 | Graph (mocked unit) | query_business_graph schema shown to the LLM | query_type enum with all 6 types, default stores_for_product | enum=['stores_for_product', 'products_for_store', 'store_regions', 'product_categories', 'promotion_stores', 'product_promotions'] | **PASSED** |
| NEO4J-01 | Graph (live Neo4j) | Live database: node and relationship counts vs the cleaned CSV | 5 Store, 20 Product, 5 Category, 4 Region, 1 Promotion; SELLS/SOLD_IN/SOLD_AS/RUNS_PROMOTION/APPLIES_TO counts equal the CSV groupings | nodes={'Store': 5, 'Product': 20, 'Category': 5, 'Region': 4, 'Promotion': 1}; rels={'SELLS': 100, 'SOLD_IN': 20, 'RUNS_PROMOTION': 5, 'SOLD_AS': 100, 'APPLIES_TO': 20} | **PASSED** |
| NEO4J-02 | Graph (live Neo4j) | Live database: uniqueness constraints from graph/schema.cypher | store_id_unique and product_id_unique present | constraints=['product_id_unique', 'store_id_unique'] | **PASSED** |
| NEO4J-03 | Graph (live Neo4j) | "Which stores sold product P0001?" (default query) | S001–S005 with sales_count and total_units_sold equal to the CSV sums | S001=100371, S002=105999, S003=94620, S004=101270, S005=95801 | **PASSED** |
| NEO4J-04 | Graph (live Neo4j) | "Which products are sold by store S001?" (products_for_store) | 20 products with totals equal to the CSV sums | 20 products, first={'product_id': 'P0001', 'sales_count': 731, 'total_units_sold': 100371} | **PASSED** |
| NEO4J-05 | Graph (live Neo4j) | "Which region does store S001 operate in?" (store_regions) | The regions recorded for S001 with record counts equal to the CSV (the source data lists 4 regions per store) | East=3675, South=3663, West=3645, North=3637 | **PASSED** |
| NEO4J-06 | Graph (live Neo4j) | "Which category does product P0001 belong to?" (product_categories) | Categories recorded for P0001 with counts equal to the CSV (the source data lists 5 per product) | Groceries=763, Clothing=744, Toys=728, Furniture=720, Electronics=700 | **PASSED** |
| NEO4J-07 | Graph (live Neo4j) | "Which stores participated in holiday promotions?" (promotion_stores) | Every store with holiday-promotion records, counts equal to the CSV | S001=7232, S002=7313, S003=7246, S004=7266, S005=7296 | **PASSED** |
| NEO4J-08 | Graph (live Neo4j) | Promotions for product P0001 (product_promotions) | "Holiday Promotion" with the CSV count of promoted P0001 records | [{'sales_count': 1788, 'promotion': 'Holiday Promotion'}] | **PASSED** |
| NEO4J-09 [arguments0-UNKNOWN_PRODUCT] | Graph (live Neo4j) | Live query for an ID that does not exist (incl. S0001, which is not a valid store ID) | UNKNOWN_PRODUCT / UNKNOWN_STORE error | No product found for ID P9999. | **PASSED** |
| NEO4J-09 [arguments1-UNKNOWN_PRODUCT] | Graph (live Neo4j) | Live query for an ID that does not exist (incl. S0001, which is not a valid store ID) | UNKNOWN_PRODUCT / UNKNOWN_STORE error | No product found for ID P9999. | **PASSED** |
| NEO4J-09 [arguments2-UNKNOWN_STORE] | Graph (live Neo4j) | Live query for an ID that does not exist (incl. S0001, which is not a valid store ID) | UNKNOWN_PRODUCT / UNKNOWN_STORE error | No store found for ID S999. | **PASSED** |
| NEO4J-09 [arguments3-UNKNOWN_STORE] | Graph (live Neo4j) | Live query for an ID that does not exist (incl. S0001, which is not a valid store ID) | UNKNOWN_PRODUCT / UNKNOWN_STORE error | No store found for ID S0001. | **PASSED** |
| NEO4J-10 | Graph (live Neo4j) | Real server, wrong password (one attempt) | DATABASE_ERROR with a generic message; no credential echoed | DATABASE_ERROR | **PASSED** |
| NEO4J-11 | Graph (live Neo4j) | Real driver pointed at a closed port (bolt://127.0.0.1:7699) | DATABASE_ERROR within the 5 s connection timeout | DATABASE_ERROR | **PASSED** |
| AGENT-01 | Agent | Tools bound to the LLM | Exactly predict_sales, search_sales_documents, query_business_graph with argument schemas | Matched the expected result | **PASSED** |
| AGENT-02 | Agent | Forecast question; model selects predict_sales (real ML tool) then answers | One predict_sales call with a real estimate; status=completed after 2 decisions | predict_sales -> 149.09 units; completed | **PASSED** |
| AGENT-03 | Agent | Policy question; model selects search_sales_documents (real ChromaDB) then answers with a citation | Real passage from sales_policy.txt passed back to the model; status=completed | 1 passage(s) from sales_policy.txt; completed | **PASSED** |
| AGENT-04 | Agent | "Which stores sold P0001?"; model selects query_business_graph (Neo4j driver mocked) | Store totals passed back to the model; status=completed | query_business_graph -> S001; completed | **PASSED** |
| AGENT-05 | Agent | Combined request needing ML, RAG and Graph | Three tools run in sequence, one per decision; 4 decisions; trace call_tools x3 then respond | 3 successful tool calls, 4 decisions, completed | **PASSED** |
| AGENT-06 | Agent | "Forecast my sales." without store/product/date; model asks a question | No tool executed; the clarifying question is returned after 1 decision | answer: Which store, product and date should I forecast? | **PASSED** |
| AGENT-07 | Agent | Model sends an invalid product ID ("Widget") to predict_sales | INVALID_INPUT returned to the model as an error ToolMessage; agent recovers and answers | INVALID_INPUT -> Please give the product ID in the form P0001. | **PASSED** |
| AGENT-08 | Agent | Empty, blank or missing user question | ValueError before any model call | Matched the expected result | **PASSED** |
| AGENT-08 [   ] | Agent | Empty, blank or missing user question | ValueError before any model call | Matched the expected result | **PASSED** |
| AGENT-08 [None] | Agent | Empty, blank or missing user question | ValueError before any model call | Matched the expected result | **PASSED** |
| AGENT-09 | Agent | Neo4j unavailable while the agent calls query_business_graph | DATABASE_ERROR recorded in errors and sent to the model; agent still completes | DATABASE_ERROR captured; completed with explanation | **PASSED** |
| AGENT-10 | Agent | A tool raises an unexpected exception | TOOL_ERROR returned without exception details; workflow does not crash | TOOL_ERROR, details hidden | **PASSED** |
| AGENT-11 | Agent | Model asks for a tool that is not registered | UNKNOWN_TOOL error returned to the model | UNKNOWN_TOOL | **PASSED** |
| AGENT-12 | Agent | LLM/API call fails (connection error) on the first decision | status=model_error; user-facing notice; no exception details exposed | model_error: ConnectionError | **PASSED** |
| AGENT-13 | Agent | LLM fails after a successful forecast | status=model_error and the partial answer still contains the verified forecast | partial answer kept the forecast | **PASSED** |
| AGENT-14 [unreadable_tool_call] | Agent | LLM returns an unreadable tool call or an empty reply | status=model_error with a specific error code | INVALID_TOOL_CALL | **PASSED** |
| AGENT-14 [empty_reply] | Agent | LLM returns an unreadable tool call or an empty reply | status=model_error with a specific error code | EMPTY_MODEL_RESPONSE | **PASSED** |
| AGENT-15 | Agent | Model keeps requesting tools and never answers | Exactly 5 model decisions; status=iteration_limit; summary of findings returned | 5 decisions, status=iteration_limit | **PASSED** |
| AGENT-16 | Agent | Final response after tool execution | The model's final text is returned unchanged and the trace ends with 'respond' | answer='Expected units: 149 (estimate).' | **PASSED** |
| AGENT-17 | Agent | Iteration log (JSONL) for a run that used a credential-like value | One row per decision with iteration, action, tool input/output; secrets redacted | 2 rows; secret redacted | **PASSED** |
| AGENT-19 [stores_for_product] | Agent | Agent workflow + real Neo4j (scripted LLM picks the graph query) | Live graph result reaches the model as a success ToolMessage; status=completed | 5 live rows; first={'sales_count': 731, 'store_id': 'S001', 'total_units_sold': 100371} | **PASSED** |
| AGENT-19 [products_for_store] | Agent | Agent workflow + real Neo4j (scripted LLM picks the graph query) | Live graph result reaches the model as a success ToolMessage; status=completed | 20 live rows; first={'product_id': 'P0001', 'sales_count': 731, 'total_units_sold': 100371} | **PASSED** |
| AGENT-19 [store_regions] | Agent | Agent workflow + real Neo4j (scripted LLM picks the graph query) | Live graph result reaches the model as a success ToolMessage; status=completed | 4 live rows; first={'sales_count': 3675, 'region': 'East'} | **PASSED** |
| AGENT-19 [product_categories] | Agent | Agent workflow + real Neo4j (scripted LLM picks the graph query) | Live graph result reaches the model as a success ToolMessage; status=completed | 5 live rows; first={'sales_count': 763, 'category': 'Groceries'} | **PASSED** |
| AGENT-19 [promotion_stores] | Agent | Agent workflow + real Neo4j (scripted LLM picks the graph query) | Live graph result reaches the model as a success ToolMessage; status=completed | 5 live rows; first={'store_id': 'S001', 'sales_count': 7232, 'promotion': 'Holiday Promotion'} | **PASSED** |
| AGENT-20 | Agent | LLM fails after a graph query that returned rows (new query types) | model_error partial answer lists the graph rows instead of crashing | partial answer lists region=East, sales_count=3675 | **PASSED** |
| AGENT-18 | Agent | LLM provider selection from environment variables | ollama -> ChatOllama; openai with key -> ChatOpenAI; openai without key or unknown provider -> ValueError | ollama/openai selected correctly; invalid configs raise ValueError | **PASSED** |
| AGENT-LIVE-01 | Agent | Real Ollama model, complete forecast request | Model selects predict_sales and the run completes with a successful forecast | tools=['predict_sales'], iterations=2, status=completed | **PASSED** |
| AGENT-LIVE-02 | Agent | Real Ollama model: "What should a monthly sales report include?" | Model selects search_sales_documents and the answer is based on sales_policy.txt | tools=['search_sales_documents'], iterations=2 | **PASSED** |
| AGENT-LIVE-03 | Agent | Real Ollama model: "Forecast sales for next week." (no store/product/inputs) | No successful forecast is invented; the model asks for the missing inputs | no forecast invented; answer starts: 'To forecast sales for next week, I need specific details such as:\n\n- The date (e.g., YYYY-' | **PASSED** |
| AGENT-LIVE-04 | Agent | Real Ollama model: forecast + reporting-policy question in one message | Both predict_sales and search_sales_documents are used within 5 decisions | tools=['predict_sales', 'search_sales_documents'], iterations=2, status=completed | **PASSED** |
| AGENT-LIVE-05 [stores_for_product] | Agent | Real Ollama model + real Neo4j: graph questions (stores for P0001, products of S001, regions of S001, categories of P0001, holiday-promotion stores) | Model calls query_business_graph with the matching query_type and gets a successful live result | query_type=['stores_for_product'], iterations=2, status=completed | **PASSED** |
| AGENT-LIVE-05 [products_for_store] | Agent | Real Ollama model + real Neo4j: graph questions (stores for P0001, products of S001, regions of S001, categories of P0001, holiday-promotion stores) | Model calls query_business_graph with the matching query_type and gets a successful live result | query_type=['products_for_store'], iterations=2, status=completed | **PASSED** |
| AGENT-LIVE-05 [store_regions] | Agent | Real Ollama model + real Neo4j: graph questions (stores for P0001, products of S001, regions of S001, categories of P0001, holiday-promotion stores) | Model calls query_business_graph with the matching query_type and gets a successful live result | query_type=['store_regions'], iterations=2, status=completed | **PASSED** |
| AGENT-LIVE-05 [product_categories] | Agent | Real Ollama model + real Neo4j: graph questions (stores for P0001, products of S001, regions of S001, categories of P0001, holiday-promotion stores) | Model calls query_business_graph with the matching query_type and gets a successful live result | query_type=['product_categories'], iterations=2, status=completed | **PASSED** |
| AGENT-LIVE-05 [promotion_stores] | Agent | Real Ollama model + real Neo4j: graph questions (stores for P0001, products of S001, regions of S001, categories of P0001, holiday-promotion stores) | Model calls query_business_graph with the matching query_type and gets a successful live result | query_type=['promotion_stores'], iterations=2, status=completed | **PASSED** |
| LLM-LIVE-01 [predict_sales] | Agent | Real Ollama model, tools bound, one decision only (no workflow) | First response is a well-formed tool call to the expected tool with schema-valid arguments | predict_sales({'date': '2024-03-10', 'store_id': 'S003', 'product_id': 'P0002', 'seasonality': 'Spring', 'inventory_level': 250, 'price': 40, 'discount': 5, 'competitor_pricing': 42, 'holiday_promotion': 0}) | **PASSED** |
| LLM-LIVE-01 [search_sales_documents] | Agent | Real Ollama model, tools bound, one decision only (no workflow) | First response is a well-formed tool call to the expected tool with schema-valid arguments | search_sales_documents({'query': 'What does the sales policy say about inventory management?', 'top_k': 3}) | **PASSED** |
| LLM-LIVE-01 [query_business_graph] | Agent | Real Ollama model, tools bound, one decision only (no workflow) | First response is a well-formed tool call to the expected tool with schema-valid arguments | query_business_graph({'query_type': 'stores_for_product', 'product_id': 'P0005'}) | **PASSED** |
| LLM-LIVE-02 | Agent | agent.llm.ask_sales_assistant (M5 one-round helper) with real Ollama and real RAG | Non-empty answer grounded in the policy (mentions actual/forecasted sales) | A monthly sales report should include the following elements, based on the sales policy document:  1. **Actual Sales**:  | **PASSED** |
| UI-01 | Streamlit UI | Open the app | No exception; title, intro caption, chat input, New chat and 3 starter buttons shown | 4 buttons, chat input present, no exception | **PASSED** |
| UI-02 | Streamlit UI | Type a question in the chat input | Agent called with the question; user and assistant messages displayed | user + assistant messages rendered | **PASSED** |
| UI-03 | Streamlit UI | Display of a predict_sales result | Metric 'Estimated units sold' = 149.09 with store/product/date caption | metric=149.09 | **PASSED** |
| UI-04 | Streamlit UI | Display of a search_sales_documents result | Expander labelled with source and page, containing the passage | sales_policy.txt · Page 1 | **PASSED** |
| UI-05 | Streamlit UI | Display of a query_business_graph result | Dataframe of stores with units sold | dataframe with S001 / 100371 | **PASSED** |
| UI-06 | Streamlit UI | A tool returns an error | Error message shown as a warning; app does not crash | warning: Unable to query the configured sales database. | **PASSED** |
| UI-07 | Streamlit UI | Search with no passages and graph with no stores | Captions 'No supporting passages found.' and 'No stores found for this product.' | both empty-state captions shown | **PASSED** |
| UI-08 | Streamlit UI | Two questions in a row | Both turns stay visible (4 messages) and the second call receives the first turn as history | 4 messages; history=2 messages | **PASSED** |
| UI-09 | Streamlit UI | Click New chat after a conversation | Messages cleared; starter buttons shown again | 0 messages, starters back | **PASSED** |
| UI-10 | Streamlit UI | Click the 'Forecast sales' starter button | Starter prompt sent to the agent | Forecast daily sales for product P0001 at store S001. | **PASSED** |
| UI-11 | Streamlit UI | Agent returns status=model_error | Warning "The model couldn't finish this request." shown; failed turn excluded from the next history | warning shown; history=[] on retry | **PASSED** |
| UI-12 | Streamlit UI | Agent returns status=iteration_limit | Info box "The agent reached its decision limit." shown | The agent reached its decision limit. | **PASSED** |
| UI-13 | Streamlit UI | Agent raises ValueError (e.g. missing OPENAI_API_KEY) | Error text shown as the assistant reply; no crash | ValueError text displayed with warning | **PASSED** |
| UI-14 | Streamlit UI | Submit a whitespace-only message | Agent not called; no messages added | agent not called | **PASSED** |
| UI-15 | Streamlit UI | Display of a new graph query type (store_regions rows) and of an empty rows result | Captioned dataframe of rows; 'No matching graph records found.' when rows is empty | rows table + empty-state caption shown | **PASSED** |
| UI-LIVE-01 | Streamlit UI | Streamlit app with the real agent, real Ollama and real model (nothing mocked) | Assistant reply plus the 'Estimated units sold' card from the real predict_sales result | metric=149.09 | **PASSED** |
| UI-LIVE-02 | Streamlit UI | Streamlit app with the real agent, real Ollama and real Neo4j: "Which stores sold product P0001?" | Store table with the live totals (S001 = 100371 units) | 5 stores; S001=100371 | **PASSED** |
| EX-UI-01 | Streamlit UI (existing team test) | shows citations and retains history | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-UI-02 | Streamlit UI (existing team test) | starter submits a policy question | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-LLM-01 | LLM (existing M5 test) | clarification uses no tool | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-LLM-02 | LLM (existing M5 test) | document search preserves citation | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-LLM-03 | LLM (existing M5 test) | forecast returns saved model estimate | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-LLM-04 | LLM (existing M5 test) | graph query preserves selling stores | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-LLM-05 | LLM (existing M5 test) | invalid arguments are returned without dispatching backend | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-LLM-06 | LLM (existing M5 test) | tool failure returns controlled error | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-WF-01 | LangGraph (existing M6 test) | clarification stops early without using a tool | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-WF-02 | LangGraph (existing M6 test) | fifth decision keeps findings and logs unresolved work | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-WF-03 | LangGraph (existing M6 test) | invalid tool arguments return an error to the model | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-WF-04 | LangGraph (existing M6 test) | model failure keeps prior evidence and hides exception details | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-WF-05 | LangGraph (existing M6 test) | trace redacts configured credentials | Assertions in the test pass | Matched the expected result | **PASSED** |
| EX-WF-06 | LangGraph (existing M6 test) | uses multiple tools and stops when model answers | Assertions in the test pass | Matched the expected result | **PASSED** |

## Pytest node IDs

<details><summary>Show all node IDs with durations</summary>

| Node ID | Status | Duration (s) |
|---|---|---:|
| `tests/test_agent.py::test_tool_registry` | PASSED | 0.0 |
| `tests/test_agent.py::test_ml_question_routes_to_predict_sales` | PASSED | 1.2 |
| `tests/test_agent.py::test_rag_question_routes_to_document_search` | PASSED | 21.94 |
| `tests/test_agent.py::test_graph_question_routes_to_business_graph` | PASSED | 0.01 |
| `tests/test_agent.py::test_multi_tool_request` | PASSED | 0.05 |
| `tests/test_agent.py::test_missing_inputs_lead_to_clarification` | PASSED | 0.01 |
| `tests/test_agent.py::test_invalid_tool_arguments_are_returned_to_model` | PASSED | 0.01 |
| `tests/test_agent.py::test_empty_question_is_rejected[]` | PASSED | 0.0 |
| `tests/test_agent.py::test_empty_question_is_rejected[   ]` | PASSED | 0.0 |
| `tests/test_agent.py::test_empty_question_is_rejected[None]` | PASSED | 0.0 |
| `tests/test_agent.py::test_tool_database_failure_is_reported` | PASSED | 0.01 |
| `tests/test_agent.py::test_unexpected_tool_exception` | PASSED | 0.01 |
| `tests/test_agent.py::test_unknown_tool_name` | PASSED | 0.01 |
| `tests/test_agent.py::test_llm_api_failure` | PASSED | 0.01 |
| `tests/test_agent.py::test_llm_failure_after_tool_keeps_findings` | PASSED | 0.01 |
| `tests/test_agent.py::test_malformed_llm_output[unreadable_tool_call]` | PASSED | 0.0 |
| `tests/test_agent.py::test_malformed_llm_output[empty_reply]` | PASSED | 0.01 |
| `tests/test_agent.py::test_iteration_limit_is_five` | PASSED | 0.03 |
| `tests/test_agent.py::test_final_answer_after_tools` | PASSED | 0.01 |
| `tests/test_agent.py::test_execution_log_written_and_redacted` | PASSED | 0.01 |
| `tests/test_agent.py::test_agent_with_real_neo4j[stores_for_product]` | PASSED | 0.04 |
| `tests/test_agent.py::test_agent_with_real_neo4j[products_for_store]` | PASSED | 0.08 |
| `tests/test_agent.py::test_agent_with_real_neo4j[store_regions]` | PASSED | 0.05 |
| `tests/test_agent.py::test_agent_with_real_neo4j[product_categories]` | PASSED | 0.07 |
| `tests/test_agent.py::test_agent_with_real_neo4j[promotion_stores]` | PASSED | 0.06 |
| `tests/test_agent.py::test_partial_answer_includes_graph_rows` | PASSED | 0.01 |
| `tests/test_agent.py::test_llm_provider_configuration` | PASSED | 0.15 |
| `tests/test_agent.py::test_live_llm_selects_ml_tool` | PASSED | 12.1 |
| `tests/test_agent.py::test_live_llm_selects_rag_tool` | PASSED | 7.29 |
| `tests/test_agent.py::test_live_llm_asks_for_missing_inputs` | PASSED | 6.41 |
| `tests/test_agent.py::test_live_llm_multi_tool` | PASSED | 18.44 |
| `tests/test_agent.py::test_live_llm_graph_tool[stores_for_product]` | PASSED | 10.12 |
| `tests/test_agent.py::test_live_llm_graph_tool[products_for_store]` | PASSED | 12.22 |
| `tests/test_agent.py::test_live_llm_graph_tool[store_regions]` | PASSED | 5.4 |
| `tests/test_agent.py::test_live_llm_graph_tool[product_categories]` | PASSED | 7.35 |
| `tests/test_agent.py::test_live_llm_graph_tool[promotion_stores]` | PASSED | 9.96 |
| `tests/test_agent.py::test_live_llm_first_decision_selects_tool[predict_sales]` | PASSED | 4.14 |
| `tests/test_agent.py::test_live_llm_first_decision_selects_tool[search_sales_documents]` | PASSED | 1.59 |
| `tests/test_agent.py::test_live_llm_first_decision_selects_tool[query_business_graph]` | PASSED | 1.59 |
| `tests/test_agent.py::test_live_llm_single_round_helper` | PASSED | 6.5 |
| `tests/test_app.py::test_app_starts` | PASSED | 0.38 |
| `tests/test_app.py::test_user_message_and_assistant_reply` | PASSED | 0.02 |
| `tests/test_app.py::test_forecast_result_card` | PASSED | 0.02 |
| `tests/test_app.py::test_document_sources` | PASSED | 0.02 |
| `tests/test_app.py::test_graph_table` | PASSED | 0.03 |
| `tests/test_app.py::test_tool_error_is_shown` | PASSED | 0.02 |
| `tests/test_app.py::test_empty_results_are_explained` | PASSED | 0.02 |
| `tests/test_app.py::test_chat_history` | PASSED | 0.03 |
| `tests/test_app.py::test_new_chat_clears_history` | PASSED | 0.03 |
| `tests/test_app.py::test_starter_button` | PASSED | 0.02 |
| `tests/test_app.py::test_model_error_turn` | PASSED | 0.06 |
| `tests/test_app.py::test_iteration_limit_turn` | PASSED | 0.02 |
| `tests/test_app.py::test_configuration_error_is_displayed` | PASSED | 0.02 |
| `tests/test_app.py::test_blank_input_is_ignored` | PASSED | 0.02 |
| `tests/test_app.py::test_graph_rows_table` | PASSED | 0.02 |
| `tests/test_app.py::test_real_agent_forecast_in_ui` | PASSED | 12.57 |
| `tests/test_app.py::test_real_agent_graph_in_ui` | PASSED | 10.22 |
| `tests/test_graph.py::test_valid_product_query` | PASSED | 0.0 |
| `tests/test_graph.py::test_query_is_parameterized_and_read_only` | PASSED | 0.0 |
| `tests/test_graph.py::test_output_structure_is_json_serializable` | PASSED | 0.0 |
| `tests/test_graph.py::test_missing_or_invalid_input[]` | PASSED | 0.0 |
| `tests/test_graph.py::test_missing_or_invalid_input[   ]` | PASSED | 0.0 |
| `tests/test_graph.py::test_missing_or_invalid_input[None]` | PASSED | 0.0 |
| `tests/test_graph.py::test_missing_or_invalid_input[1]` | PASSED | 0.0 |
| `tests/test_graph.py::test_unknown_product` | PASSED | 0.0 |
| `tests/test_graph.py::test_product_without_stores` | PASSED | 0.0 |
| `tests/test_graph.py::test_database_failures[connection_refused]` | PASSED | 0.0 |
| `tests/test_graph.py::test_database_failures[authentication]` | PASSED | 0.0 |
| `tests/test_graph.py::test_database_failures[invalid_query]` | PASSED | 0.0 |
| `tests/test_graph.py::test_missing_configuration` | PASSED | 0.0 |
| `tests/test_graph.py::test_system_database_rejected` | PASSED | 0.0 |
| `tests/test_graph.py::test_environment_overrides_env_file` | PASSED | 0.0 |
| `tests/test_graph.py::test_tool_layer_rejects_malformed_product_ids[P1]` | PASSED | 0.0 |
| `tests/test_graph.py::test_tool_layer_rejects_malformed_product_ids[p0001]` | PASSED | 0.0 |
| `tests/test_graph.py::test_tool_layer_rejects_malformed_product_ids[P0001; MATCH (n) DETACH DELETE n]` | PASSED | 0.0 |
| `tests/test_graph.py::test_tool_layer_passes_database_error_code` | PASSED | 0.0 |
| `tests/test_graph.py::test_query_types[products_for_store]` | PASSED | 0.0 |
| `tests/test_graph.py::test_query_types[store_regions]` | PASSED | 0.0 |
| `tests/test_graph.py::test_query_types[product_categories]` | PASSED | 0.0 |
| `tests/test_graph.py::test_query_types[promotion_stores]` | PASSED | 0.0 |
| `tests/test_graph.py::test_query_types[product_promotions]` | PASSED | 0.0 |
| `tests/test_graph.py::test_query_type_missing_or_invalid[arguments0]` | PASSED | 0.0 |
| `tests/test_graph.py::test_query_type_missing_or_invalid[arguments1]` | PASSED | 0.0 |
| `tests/test_graph.py::test_query_type_missing_or_invalid[arguments2]` | PASSED | 0.0 |
| `tests/test_graph.py::test_query_type_missing_or_invalid[arguments3]` | PASSED | 0.0 |
| `tests/test_graph.py::test_query_type_missing_or_invalid[arguments4]` | PASSED | 0.0 |
| `tests/test_graph.py::test_unknown_store` | PASSED | 0.0 |
| `tests/test_graph.py::test_tool_layer_validates_query_type_arguments[arguments0]` | PASSED | 0.0 |
| `tests/test_graph.py::test_tool_layer_validates_query_type_arguments[arguments1]` | PASSED | 0.0 |
| `tests/test_graph.py::test_tool_layer_validates_query_type_arguments[arguments2]` | PASSED | 0.0 |
| `tests/test_graph.py::test_tool_schema_lists_query_types` | PASSED | 0.0 |
| `tests/test_graph_neo4j.py::test_graph_matches_source_data` | PASSED | 0.11 |
| `tests/test_graph_neo4j.py::test_constraints_exist` | PASSED | 0.02 |
| `tests/test_graph_neo4j.py::test_stores_for_product` | PASSED | 0.03 |
| `tests/test_graph_neo4j.py::test_products_for_store` | PASSED | 0.03 |
| `tests/test_graph_neo4j.py::test_store_regions` | PASSED | 0.03 |
| `tests/test_graph_neo4j.py::test_product_categories` | PASSED | 0.03 |
| `tests/test_graph_neo4j.py::test_promotion_stores` | PASSED | 0.03 |
| `tests/test_graph_neo4j.py::test_product_promotions` | PASSED | 0.03 |
| `tests/test_graph_neo4j.py::test_unknown_ids[arguments0-UNKNOWN_PRODUCT]` | PASSED | 0.03 |
| `tests/test_graph_neo4j.py::test_unknown_ids[arguments1-UNKNOWN_PRODUCT]` | PASSED | 0.03 |
| `tests/test_graph_neo4j.py::test_unknown_ids[arguments2-UNKNOWN_STORE]` | PASSED | 0.03 |
| `tests/test_graph_neo4j.py::test_unknown_ids[arguments3-UNKNOWN_STORE]` | PASSED | 0.05 |
| `tests/test_graph_neo4j.py::test_wrong_password_against_real_server` | PASSED | 0.01 |
| `tests/test_graph_neo4j.py::test_unreachable_server` | PASSED | 2.05 |
| `tests/test_ml.py::test_valid_prediction` | PASSED | 0.01 |
| `tests/test_ml.py::test_output_structure` | PASSED | 0.0 |
| `tests/test_ml.py::test_prediction_matches_saved_notebook_predictions` | PASSED | 0.11 |
| `tests/test_ml.py::test_invalid_inputs_return_structured_error[product_id-P9999-Unknown product ID]` | PASSED | 0.0 |
| `tests/test_ml.py::test_invalid_inputs_return_structured_error[store_id-S999-Unknown store ID]` | PASSED | 0.0 |
| `tests/test_ml.py::test_invalid_inputs_return_structured_error[seasonality-Monsoon-Invalid seasonality]` | PASSED | 0.0 |
| `tests/test_ml.py::test_invalid_inputs_return_structured_error[date-2024-13-45-None]` | PASSED | 0.0 |
| `tests/test_ml.py::test_invalid_inputs_return_structured_error[date-not-a-date-None]` | PASSED | 0.0 |
| `tests/test_ml.py::test_invalid_inputs_return_structured_error[inventory_level--5-Negative values are not allowed]` | PASSED | 0.0 |
| `tests/test_ml.py::test_invalid_inputs_return_structured_error[discount-150-Discount must be between 0 and 100]` | PASSED | 0.0 |
| `tests/test_ml.py::test_invalid_inputs_return_structured_error[holiday_promotion-5-Promotion must be 0 or 1]` | PASSED | 0.0 |
| `tests/test_ml.py::test_invalid_inputs_return_structured_error[price-nan-Inputs must be finite numbers]` | PASSED | 0.0 |
| `tests/test_ml.py::test_missing_input_is_rejected` | PASSED | 0.0 |
| `tests/test_ml.py::test_model_artifact_failure` | PASSED | 0.0 |
| `tests/test_ml.py::test_non_finite_model_output` | PASSED | 0.0 |
| `tests/test_ml.py::test_negative_model_output_is_clamped` | PASSED | 0.0 |
| `tests/test_ml.py::test_tool_layer_success` | PASSED | 0.0 |
| `tests/test_ml.py::test_tool_layer_rejects_invalid_arguments[change0-product_id]` | PASSED | 0.0 |
| `tests/test_ml.py::test_tool_layer_rejects_invalid_arguments[change1-product_id]` | PASSED | 0.0 |
| `tests/test_ml.py::test_tool_layer_rejects_invalid_arguments[change2-date]` | PASSED | 0.0 |
| `tests/test_ml.py::test_tool_layer_rejects_invalid_arguments[change3-date]` | PASSED | 0.0 |
| `tests/test_ml.py::test_tool_layer_rejects_invalid_arguments[change4-discount]` | PASSED | 0.0 |
| `tests/test_ml.py::test_tool_layer_rejects_invalid_arguments[change5-holiday_promotion]` | PASSED | 0.0 |
| `tests/test_ml.py::test_tool_schema_publishes_valid_seasons` | PASSED | 0.0 |
| `tests/test_ml.py::test_tool_layer_unknown_product_code` | PASSED | 0.0 |
| `tests/test_rag.py::test_relevant_document_is_found` | PASSED | 0.0 |
| `tests/test_rag.py::test_result_structure_and_source_metadata` | PASSED | 0.0 |
| `tests/test_rag.py::test_synthetic_label_is_retrievable` | PASSED | 0.0 |
| `tests/test_rag.py::test_unrelated_query_scores_lower` | PASSED | 0.02 |
| `tests/test_rag.py::test_empty_or_invalid_query[]` | PASSED | 0.0 |
| `tests/test_rag.py::test_empty_or_invalid_query[   ]` | PASSED | 0.0 |
| `tests/test_rag.py::test_empty_or_invalid_query[None]` | PASSED | 0.0 |
| `tests/test_rag.py::test_empty_or_invalid_query[42]` | PASSED | 0.0 |
| `tests/test_rag.py::test_invalid_top_k[0]` | PASSED | 0.0 |
| `tests/test_rag.py::test_invalid_top_k[-1]` | PASSED | 0.0 |
| `tests/test_rag.py::test_invalid_top_k[True]` | PASSED | 0.0 |
| `tests/test_rag.py::test_invalid_top_k[3]` | PASSED | 0.0 |
| `tests/test_rag.py::test_invalid_top_k[2.5]` | PASSED | 0.0 |
| `tests/test_rag.py::test_empty_collection_returns_no_results` | PASSED | 0.0 |
| `tests/test_rag.py::test_query_without_matches_returns_no_results` | PASSED | 0.0 |
| `tests/test_rag.py::test_missing_metadata_defaults_to_unknown` | PASSED | 0.0 |
| `tests/test_rag.py::test_vector_database_unavailable[client]` | PASSED | 0.0 |
| `tests/test_rag.py::test_vector_database_unavailable[collection]` | PASSED | 0.0 |
| `tests/test_rag.py::test_vector_database_unavailable[query]` | PASSED | 0.0 |
| `tests/test_rag.py::test_tool_layer_success` | PASSED | 0.02 |
| `tests/test_rag.py::test_tool_layer_rejects_invalid_arguments[arguments0]` | PASSED | 0.0 |
| `tests/test_rag.py::test_tool_layer_rejects_invalid_arguments[arguments1]` | PASSED | 0.0 |
| `tests/test_rag.py::test_tool_layer_rejects_invalid_arguments[arguments2]` | PASSED | 0.0 |
| `tests/test_rag.py::test_tool_layer_rejects_invalid_arguments[arguments3]` | PASSED | 0.0 |
| `agent/test_app.py::ChatAppTests::test_shows_citations_and_retains_history` | PASSED | 0.05 |
| `agent/test_app.py::ChatAppTests::test_starter_submits_a_policy_question` | PASSED | 0.02 |
| `agent/test_llm.py::SalesAssistantTests::test_clarification_uses_no_tool` | PASSED | 0.48 |
| `agent/test_llm.py::SalesAssistantTests::test_document_search_preserves_citation` | PASSED | 0.01 |
| `agent/test_llm.py::SalesAssistantTests::test_forecast_returns_saved_model_estimate` | PASSED | 0.01 |
| `agent/test_llm.py::SalesAssistantTests::test_graph_query_preserves_selling_stores` | PASSED | 0.01 |
| `agent/test_llm.py::SalesAssistantTests::test_invalid_arguments_are_returned_without_dispatching_backend` | PASSED | 0.01 |
| `agent/test_llm.py::SalesAssistantTests::test_tool_failure_returns_controlled_error` | PASSED | 0.01 |
| `agent/test_workflow.py::SalesWorkflowTests::test_clarification_stops_early_without_using_a_tool` | PASSED | 0.0 |
| `agent/test_workflow.py::SalesWorkflowTests::test_fifth_decision_keeps_findings_and_logs_unresolved_work` | PASSED | 0.02 |
| `agent/test_workflow.py::SalesWorkflowTests::test_invalid_tool_arguments_return_an_error_to_the_model` | PASSED | 0.01 |
| `agent/test_workflow.py::SalesWorkflowTests::test_model_failure_keeps_prior_evidence_and_hides_exception_details` | PASSED | 0.0 |
| `agent/test_workflow.py::SalesWorkflowTests::test_trace_redacts_configured_credentials` | PASSED | 0.02 |
| `agent/test_workflow.py::SalesWorkflowTests::test_uses_multiple_tools_and_stops_when_model_answers` | PASSED | 0.01 |

</details>
