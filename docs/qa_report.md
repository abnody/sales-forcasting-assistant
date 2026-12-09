# QA Report — Final Project Audit (M1–M7)

Project 07 · Sales Forecasting Assistant · audit of 2026-12-09 on Windows 11, Python 3.14.6, with Neo4j
running and seeded, and Ollama `qwen3:4b-instruct`. The team guide (`Sales_Forecasting_Team_Guide.pdf`)
was used as the reference.

All results below come from actual executions. The per-test table is in
[`reports/test_results.md`](../reports/test_results.md), and the raw console output is in
[`logs/pytest.log`](../logs/pytest.log).

## 1. Review by member

| Member | Component | Requirements met | Issues found | Changes made | Final status |
|---|---|---|---|---|---|
| M1 | Dataset & preprocessing (`notebooks/01`, `data/`) | Cleaned CSV and 100-row sample; no nulls or duplicates; correct date features; 731 rows per store–product pair | No data dictionary. The cleaned file is named `cleaned_sales.csv` instead of the guide's `sales_cleaned.csv`. In the source data region, category and seasonality vary per row (a property of the dataset, not a cleaning bug) | Added `data/data_dictionary.md`, measured from the actual file. The file name is kept, because ML, graph and tests use it | **FIXED** (doc) / naming **PARTIAL** |
| M2 | ML model (`ml/train.py`, `notebooks/02`, `artifacts/simple`) | Chronological 70/15/15 split; Dummy/LR/RF compared on validation; best model retrained; test metrics MAE 68.76, RMSE 87.80, R² 0.34 reproduced exactly from the saved model; `demand_forecast` excluded (0.997 correlation with the target, so a leakage risk) | `ml/Readme.md` pointed to `artifacts/v3` and a missing `docs/ML_DOCUMENTATION.md` | Fixed the paths in `ml/Readme.md` | **PASS** (doc fix) |
| M3 | RAG (`rag/`, ChromaDB) | Ingest, chunking, persistent ChromaDB, retrieval with source and page; errors handled | One synthetic document with no promotion policy; no relevance threshold; `rag/generate_answer.py` only runs as a script | None (authoring policy content or changing retrieval behaviour is outside a bug fix) | **PARTIAL** |
| M4 | Knowledge graph (`graph/`) | Neo4j seed from the cleaned CSV; constraints; parameterized read-only query; graph verified against the CSV (35 nodes, 245 relationships) | Only one query existed, so promotion, region and category relationships could not be queried (the guide asks for a `query_type`). No Supplier data exists. The guide's `BELONGS_TO` is named `SOLD_AS`. `schema.cypher` and the schema doc were missing | Added 5 fixed, parameterized `query_type`s to `graph/query.py` (default unchanged); added `graph/schema.cypher` and `graph/graph_schema.md`; documented the schema differences. The seeded data was **not** changed or reseeded | **FIXED** / Supplier **PARTIAL** (no data) |
| M5 | LLM & tool integration (`agent/llm.py`, `schemas.py`, `tools.py`, `prompts.py`) | Three tools with strict schemas; common `{status, result, error}` format; Ollama and OpenAI providers | `seasonality` used `Field(choices=…)`, which Pydantic ignores, so the LLM proposed "Holiday". The graph tool schema had no `query_type` | `Literal` seasons (QA-01); `query_type`/`store_id` in the graph schema, tool description and prompt. Two existing M5 assertions were updated to the new call arguments | **FIXED** |
| M6 | LangGraph workflow (`agent/workflow.py`, `nodes.py`) | `decide → tools → decide/limit`; cap of 5 decisions; error handling; JSONL log with redaction | The partial answer (after an LLM failure or the iteration limit) had no branch for graph `rows`. The model sometimes requests two tools in one decision; the guide says one action per iteration | Added the `rows` branch to `partial_answer`. Parallel tool calls are documented as a deviation and not changed: the cap still holds and results are correct | **PASS** (minor fix) |
| M7 | Streamlit app, tests, docs | Chat UI, evidence cards, New chat, starter questions; tests; README, architecture, demos, screenshots | The app could not show results of the new graph query types. The previous report had live Neo4j tests BLOCKED | Added the rows table to `app.py`; 168 tests including live Neo4j, live LLM and app + real-agent integration; real screenshots of successful graph queries; documentation updated | **FIXED** / **PASS** |

## 2. Testing strategy

| Level | How | External services |
|---|---|---|
| Tool unit tests | Call each tool directly with valid, invalid and edge inputs; inject failures with `unittest.mock` | Real saved model and real ChromaDB; Neo4j driver **mocked** (`tests/test_graph.py`) |
| Live graph integration | `tests/test_graph_neo4j.py`, marker `neo4j`: read-only queries against the configured database. Expected values are computed from `cleaned_sales.csv`, not hard-coded | **Real Neo4j** (BLOCKED if unreachable) |
| Tool-layer tests | `agent.tools.run_tool`, as the agent calls it: Pydantic validation and the common output format | As above |
| Workflow tests | Real LangGraph with a **scripted LLM**; five tests (AGENT-19) run the graph tool against the **real Neo4j** | Real ML/RAG; Neo4j mocked or real |
| Live LLM tests | Real Ollama model; assert the tool and `query_type` chosen, not exact wording (opt-in `RUN_LIVE_LLM=1`) | Ollama, Neo4j, ChromaDB |
| UI tests | `streamlit.testing.v1.AppTest`; agent mocked, except UI-LIVE-01/02, which run the real agent | none, or Ollama + Neo4j |
| End-to-end | Real `streamlit run` driven in Microsoft Edge by Playwright (`tests/capture_screenshots.py`) | Ollama, ChromaDB, Neo4j |

Mocked tests never stand in for an integration result: every claim about the live graph comes from
the `neo4j`-marked tests or the real app. Skips whose reason starts with `BLOCKED` are reported as
**BLOCKED** and never counted as passed.

## 3. Actual results

Final run: `$env:RUN_LIVE_LLM = "1"; python -m pytest -v` — **168 tests: 168 passed, 0 failed, 0 skipped,
0 blocked, 0 not executed**, 159.5 s, 2 warnings (third-party: anyio plugin and ChromaDB telemetry).

| Component | Total | Passed | Failed | Skipped / Blocked |
|---|---:|---:|---:|---:|
| ML | 25 | 25 | 0 | 0 |
| RAG | 24 | 24 | 0 | 0 |
| Graph — mocked unit | 34 | 34 | 0 | 0 |
| Graph — live Neo4j | 14 | 14 | 0 | 0 |
| Agent / LangGraph / LLM (13 live LLM, 5 on real Neo4j) | 40 | 40 | 0 | 0 |
| Streamlit UI (2 with the real agent) | 17 | 17 | 0 | 0 |
| Existing team tests (`agent/`) | 14 | 14 | 0 | 0 |
| **Total** | **168** | **168** | **0** | **0** |

Without `RUN_LIVE_LLM=1`, the 15 live-LLM tests are reported as NOT EXECUTED. If Neo4j is down, the
`neo4j` tests are reported as BLOCKED.

**Real Neo4j queries required by the audit** (from NEO4J-03..08, checked against the CSV):

| Question | `query_type` | Live result |
|---|---|---|
| Which stores sold P0001? | `stores_for_product` | S001–S005, 731 records each; units 100,371 / 105,999 / 94,620 / 101,270 / 95,801 |
| Products sold by store S001 (the requested ID `S0001` is not a valid store ID; it returns `UNKNOWN_STORE`) | `products_for_store` | 20 products (P0001–P0020) |
| Region of S001 | `store_regions` | East 3,675 · South 3,663 · West 3,645 · North 3,637 (region varies per row in the source data) |
| Category of P0001 | `product_categories` | Groceries 763 · Clothing 744 · Toys 728 · Furniture 720 · Electronics 700 |
| Stores in holiday promotions | `promotion_stores` | All 5: S001 7,232 · S002 7,313 · S003 7,246 · S004 7,266 · S005 7,296 |

**LLM checks** (live): the correct tool was selected on the first decision for ML, RAG and graph
(LLM-LIVE-01); the correct `query_type` was chosen for all 5 graph questions (AGENT-LIVE-05).
Clarification, multi-tool and the M5 one-round helper were also checked. Offline coverage: invalid
response (AGENT-14), API failure (AGENT-12/13), missing configuration (AGENT-18).

**End-to-end runs in the real app** (Edge; screenshots in `docs/screenshots/`):

| Scenario | Tools used | Result | Time |
|---|---|---|---:|
| Forecast P0001 / S001 / 2024-02-01 | `predict_sales` | 149.09 units in the answer and the metric card | 19.6 s |
| Monthly report question | `search_sales_documents` | Correct items, cites `sales_policy.txt` p. 1 | 10.8 s |
| Which stores sold P0001? | `query_business_graph` | Live store table, values as above | 15.5 s |
| Which region does S001 operate in? | `query_business_graph` (`store_regions`) | Four regions with counts | 11.4 s |
| Which stores participated in holiday promotions? | `query_business_graph` (`promotion_stores`) | Five stores with counts | 15.0 s |
| Forecast + report question | `predict_sales`, `search_sales_documents` | Both parts answered | 24.2 s |
| "Forecast sales for next week." | none | Asked for the missing inputs | 8.3 s |
| Unknown product P0999 | `predict_sales` | `UNKNOWN_PRODUCT` explained | 9.3 s |
| Follow-up question | `search_sales_documents` | Used the previous turn | 18.9 s |
| Graph DB unreachable (second instance, `NEO4J_URI` → closed port 7699) | `query_business_graph` | `DATABASE_ERROR` explained, warning shown | 13.1 s |

## 4. Findings and fixes

| ID | Severity | Finding | Status |
|---|---|---|---|
| QA-01 | Medium | `seasonality` declared with `Field(choices=…)`, which Pydantic ignores: no validation, and no enum shown to the LLM | **Fixed** — `Literal[...]`; test ML-12 |
| QA-02 | High (setup) | `numpy==2.2.6` / `scipy==1.15.3` have no Python 3.14 wheels; `pytest` was missing | **Fixed** — environment markers; `pytest>=8` |
| QA-03 | Low | `.gitignore` ignored the required log deliverables | **Fixed** |
| QA-04 | Medium | Model pickled with scikit-learn 1.7.2, but 1.8.0 was installed | **Fixed** — pinned 1.7.2 installed with the owner's approval |
| QA-05 | Medium | Graph tool could not query promotions, regions, categories or a store's products; no `query_type` | **Fixed** — 6 query types, mocked tests GRAPH-13..17, live tests NEO4J-03..09, live LLM AGENT-LIVE-05, UI-15 |
| QA-05b | Info | No supplier column exists in the dataset, so there is no `Supplier`/`SUPPLIES`; `SOLD_AS` stands in for the guide's `BELONGS_TO` | **Documented** (`graph/graph_schema.md`). Suppliers were not invented, and the graph was not reseeded or renamed |
| QA-06 | Low | RAG: no relevance threshold; no promotion-policy document | **Open** (M3) |
| QA-07 | Low | The small LLM sometimes adds wording not in the tool output | **Open** — the UI cards always show exact tool values |
| QA-08 | Low | `rag/generate_answer.py` only runs as a script, not with `-m` | **Open** (M3; not used by the agent) |
| QA-09 | Low (docs) | `ml/Readme.md` wrong paths; `graph/README.md` mentioned only Python 3.12 | **Fixed** |
| QA-10 | Info | The first RAG call loads the embedding model (~15–25 s) | Documented |
| QA-11 | Low | `partial_answer` dropped graph `rows` results on `model_error`/`iteration_limit` | **Fixed** — AGENT-20 |
| QA-12 | Info | With Ollama, some decisions request two tools at once (the guide says one action per iteration). The cap of 5 decisions is still enforced | **Documented**, not changed (correct results; changing it would alter M6 behaviour) |
| QA-13 | Low (docs) | Missing `data/data_dictionary.md`, `graph/schema.cypher`, `graph/graph_schema.md` | **Fixed**. `seed_data.cypher` is not produced: the seed is generated by `graph/seed.py` |
| QA-14 | Low (tooling) | `capture_screenshots.py --pytest-log` failed when every test passed (no "short test summary" section) | **Fixed** |

## 5. Blocked and not-executed tests

None in the final run. Live OpenAI was not executed (no API key, and none should be committed). The
OpenAI request path is covered offline by the M5 tests.

## 6. Security checks

- `.env` holds the local Neo4j password. It is git-ignored (`/.env`) and was never printed, logged or
  copied. `.env.example` has empty `NEO4J_PASSWORD` and `OPENAI_API_KEY`.
- Scan of all project files except `.env`: no `sk-…` API keys. The Neo4j password string appears in
  only one place: inside ChromaDB's own migration SQL (`00005-max-seq-id-int.sqlite.sql`, shipped with
  the `chromadb` package), stored in `artifacts/chroma_db/chroma.sqlite3`. That is a coincidental
  substring of library code, not a leak, but it shows the password is weak. Use a longer password.
- Agent logs redact configured credentials (AGENT-17, EX-WF trace test). A wrong-password test against
  the real server returns a generic `DATABASE_ERROR` without echoing the credential (NEO4J-10).
- Cypher is fixed and parameterized; Cypher-injection IDs are rejected by the tool schema (GRAPH-11,
  GRAPH-16).

## 7. Remaining risks and recommendations

1. Keep scikit-learn at the pinned 1.7.2; upgrading it requires retraining.
2. M3: add a promotion-policy document and a distance threshold.
3. Rerun `$env:RUN_LIVE_LLM = "1"; python -m pytest -v` before the demo (LLM output is non-deterministic).
4. `python -m graph.seed` deletes all nodes in the configured database; keep it pointed at the dedicated
   database.
