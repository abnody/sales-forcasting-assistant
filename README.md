# Sales Forecasting Assistant — Project 07

An LLM-powered agent that **forecasts daily sales**, **answers questions from sales policy documents**
and **queries store–product relationships in a knowledge graph**. A LangGraph workflow lets the LLM choose
the right tool for each question, run it, read the structured result and decide what to do next, for at
most five decisions. Users chat with it in a Streamlit web app.

*Introduction to Data Science — Agentic AI project, team of seven.*

![Streamlit main interface](docs/screenshots/streamlit_home.png)

---

## Contents

1. [Objectives](#objectives) · 2. [Features](#main-features) · 3. [Architecture](#system-architecture) ·
4. [Technologies](#technologies-and-libraries) · 5. [Project structure](#project-structure) ·
6. [The three tools](#the-three-tools) · 7. [LangGraph workflow](#langgraph-workflow-and-tool-calling) ·
8. [Installation](#installation) · 9. [Dataset preparation](#dataset-preparation) ·
10. [Neo4j configuration](#neo4j-configuration) · 11. [Environment variables](#environment-variables) ·
12. [Running](#running-the-application) · 13. [Tests](#running-the-tests) · 14. [Test summary](#testing-summary) ·
15. [Screenshots](#screenshots) · 16. [Limitations](#known-limitations-and-external-services) · 17. [Team](#team-members)

## Objectives

- Predict future daily units sold for a store and product from business inputs (price, discount, inventory, …).
- Retrieve and cite relevant passages from sales policy documents (Retrieval-Augmented Generation).
- Query relationships between stores, products, categories, regions and promotions stored in a Neo4j graph.
- Let the LLM select tools dynamically, ask for missing information instead of inventing it, and stop
  after at most **5 iterations**.
- Return structured tool results, handle errors gracefully and log every iteration.

## Main features

- **Chat interface** (Streamlit) with starter questions, chat history and a *New chat* button.
- **Evidence under every answer**: a forecast card, expandable source passages with file and page,
  tables for graph results, and warnings when a tool fails.
- **Three independent tools** behind one strict, validated tool contract.
- **Dynamic multi-tool answers**, for example a forecast plus the reporting policy in one question.
- **Clarifying questions** when forecast inputs are missing; useful errors for unknown IDs or
  unavailable services.
- **Iteration cap of 5** with a summary of verified findings if the cap is reached.
- **JSONL execution log** (`logs/agent_execution.jsonl`) with credentials redacted.
- Works with a **local LLM (Ollama, default)** or **OpenAI**.

## System architecture

```mermaid
flowchart LR
    user([User]) --> ui["Streamlit UI · app.py"]
    ui --> agent["LangGraph agent · agent/workflow.py"]
    agent <--> llm[("LLM · Ollama or OpenAI")]
    agent --> ml["predict_sales · ml/predict.py"]
    agent --> rag["search_sales_documents · rag/retrieve.py"]
    agent --> kg["query_business_graph · graph/query.py"]
    ml --> model[("Saved model · artifacts/simple")]
    rag --> chroma[("ChromaDB · artifacts/chroma_db")]
    kg --> neo4j[("Neo4j")]
    agent --> log[["logs/agent_execution.jsonl"]]
```

The detailed architecture, data flow, state machine and tool contract are in
[docs/architecture.md](docs/architecture.md).

## Technologies and libraries

| Area | Libraries / tools |
|---|---|
| Language | Python 3.14.6 (tested). The original pins for Python < 3.14 are kept in `requirements.txt` |
| Data & ML | pandas, NumPy, scikit-learn (Linear Regression pipeline), joblib, Jupyter |
| RAG | ChromaDB, sentence-transformers (`all-MiniLM-L6-v2`), pypdf |
| Knowledge graph | Neo4j, `neo4j` Python driver |
| LLM & agent | LangGraph, LangChain Core, `langchain-ollama`, `langchain-openai`, Pydantic v2 |
| Interface | Streamlit |
| Configuration | python-dotenv |
| Testing | pytest, `streamlit.testing` AppTest, `unittest.mock`, Playwright (screenshots only) |

## Project structure

```text
sales-forcasting-assistant-main/
├── app.py                     # Streamlit chat application
├── main.py                    # Command-line entry point
├── requirements.txt
├── pytest.ini                 # Test configuration (tests/ + agent/)
├── .env.example               # Safe configuration template
├── agent/                     # LLM, tools and LangGraph workflow
│   ├── llm.py  prompts.py  schemas.py  tools.py
│   ├── state.py  nodes.py  workflow.py  logger.py
│   └── test_app.py  test_llm.py  test_workflow.py   # existing team unit tests
├── ml/                        # Forecasting tool: train.py, predict.py, feature_schema.json
├── rag/                       # Document tool: ingest_documents.py, retrieve.py, documents/
├── graph/                     # Neo4j tool: config.py, query.py, seed.py, schema.cypher, graph_schema.md
├── data/                      # raw/, processed/cleaned_sales.csv, sample_sales.csv, data_dictionary.md
├── notebooks/                 # 01_data_preparation, 02_model_training
├── artifacts/
│   ├── simple/                # sales_model.joblib, model_metrics.json, test predictions
│   └── chroma_db/             # persisted vector store
├── tests/                     # QA test suite
│   ├── conftest.py  qa_report_plugin.py
│   ├── test_ml.py  test_rag.py  test_graph.py (mocked)  test_graph_neo4j.py (live)
│   ├── test_agent.py  test_app.py
│   ├── build_report.py        # builds reports/test_results.md from the real run
│   └── capture_screenshots.py # captures docs/screenshots from the running app
├── reports/test_results.md    # generated test report
├── logs/                      # pytest.log, agent_execution.jsonl
└── docs/                      # architecture.md, demo_scenarios.md, qa_report.md, screenshots/
```

## The three tools

All tools are registered in `agent/tools.py`. Arguments are validated with strict Pydantic schemas
(`agent/schemas.py`) before the tool runs. Every result has the same shape:
`{"status": "success" | "error", "result": ..., "error": null | {"code", "message"}}`.

### 1. ML prediction — `predict_sales`

Estimates **units sold for one product, at one store, on one day** with the saved scikit-learn pipeline
(`artifacts/simple/sales_model.joblib`, Linear Regression, version `simple-1.0`;
test MAE 68.76, RMSE 87.80, R² 0.34).

- **Inputs:** `date` (YYYY-MM-DD), `store_id` (S001–S005), `product_id` (P0001–P0020),
  `seasonality` (Spring/Summer/Autumn/Winter), `inventory_level`, `price`, `discount` (0–100),
  `competitor_pricing`, `holiday_promotion` (0 or 1).
- **Output:** `predicted_units_sold`, the echoed identifiers and date, model name/version and test MAE.
- **Errors:** `INVALID_INPUT`, `UNKNOWN_STORE`, `UNKNOWN_PRODUCT`, `TOOL_ERROR`.

### 2. RAG document search — `search_sales_documents`

Embeds the question with `all-MiniLM-L6-v2` and returns the closest chunks from the ChromaDB collection
`sales_documents`, each with `content`, `source`, `page` and `distance`. Documents in `rag/documents/`
are chunked (800 characters, 120 overlap) by `rag/ingest_documents.py`. The current corpus is the
synthetic `sales_policy.txt`, clearly labelled as test data.

### 3. Knowledge-graph query — `query_business_graph`

Runs one of six fixed, parameterized Cypher queries in a read-only Neo4j session. The LLM picks the
`query_type`; IDs are validated (`P0001`, `S001`) before the database is contacted.

| `query_type` | Example question | Needs |
|---|---|---|
| `stores_for_product` (default) | Which stores sold product P0001? | `product_id` |
| `products_for_store` | Which products are sold by store S001? | `store_id` |
| `store_regions` | Which region does store S001 operate in? | `store_id` |
| `product_categories` | Which category does product P0001 belong to? | `product_id` |
| `promotion_stores` | Which stores participated in holiday promotions? | — |
| `product_promotions` | Which promotions applied to P0001? | `product_id` |

`graph/seed.py` builds the graph (Store, Product, Category, Region and Promotion nodes) from
`data/processed/cleaned_sales.csv`; see [graph/graph_schema.md](graph/graph_schema.md).
In the source data a store's region and a product's category vary from row to row, so the answers
list several regions/categories with record counts.
**Errors:** `INVALID_INPUT`, `UNKNOWN_PRODUCT`, `UNKNOWN_STORE`, `CONFIGURATION_ERROR`, `DATABASE_ERROR`.

## LangGraph workflow and tool calling

```mermaid
flowchart TD
    start([Question + history]) --> decide["decide: LLM chooses a tool or answers"]
    decide -->|tool call| tools["tools: validate + run tool, return JSON result"]
    tools -->|iterations < 5| decide
    tools -->|iterations = 5| limit["limit: summarize verified findings"]
    decide -->|answer or clarifying question| done([END: completed])
    decide -->|LLM error / invalid output| err([END: model_error + partial answer])
    limit --> capped([END: iteration_limit])
```

1. `run_sales_agent()` builds the state: system prompt, previous chat turns and the new question.
2. **decide**: the tool-bound LLM either requests a tool call or writes the answer.
3. **tools**: each requested call goes through `run_tool()`. Invalid arguments return `INVALID_INPUT`
   without running the tool. The JSON result goes back to the LLM as a `ToolMessage`.
4. The loop repeats, so the LLM can pick another tool after reading the previous result, until it
   answers. After the **5th decision** the agent stops and summarizes what was verified and what
   is still open.
5. Each decision is appended to `logs/agent_execution.jsonl` (iteration, action, tool inputs/outputs,
   secrets redacted).

## Installation

Requirements: Windows 10/11 with PowerShell, **Python 3.14** (3.14.6 tested), and
[Ollama](https://ollama.com) for the default local LLM, and Neo4j (Desktop, Community Server or AuraDB)
for the graph tool. Without Neo4j the other tools still work and graph questions return a structured error.

```powershell
# 1. From the project folder: (optional) create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 3. Download the local LLM (about 2.5 GB, once)
ollama pull qwen3:4b-instruct

# 4. Create your local configuration
Copy-Item .env.example .env
```

The first RAG search downloads the `all-MiniLM-L6-v2` embedding model from Hugging Face (internet
needed once). The ChromaDB index and the trained model are already included in `artifacts/`.

Optional rebuild steps:

```powershell
python -m rag.ingest_documents   # re-index rag/documents into ChromaDB
python -m graph.seed             # rebuild the Neo4j graph (Neo4j must be running and configured)
```

## Dataset preparation

The source is `data/raw/retail_store_inventory.csv` (73,100 rows: 5 stores × 20 products × 731 days).
[`notebooks/01_data_preparation.ipynb`](notebooks/01_data_preparation.ipynb) standardizes the column
names, parses dates, adds date features and writes `data/processed/cleaned_sales.csv` and the 100-row
`data/sample_sales.csv`. Every column is described in [data/data_dictionary.md](data/data_dictionary.md).
[`notebooks/02_model_training.ipynb`](notebooks/02_model_training.ipynb) (or `python -m ml.train`) trains
the model into `artifacts/simple/`. The processed data and trained model are already included, so these
steps are only needed to rebuild them.

## Neo4j configuration

1. Install Neo4j and start a database (local default: `bolt://localhost:7687`).
2. In `.env`, set `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD` and `NEO4J_DATABASE`
   (see [`.env.example`](.env.example); never commit `.env`).
3. Load the graph from the cleaned CSV:

   ```powershell
   python -m graph.seed
   ```

   **The seed deletes every node in the configured database** before rebuilding it, so use a dedicated
   database. Expected result: 35 nodes (5 Store, 20 Product, 5 Category, 4 Region, 1 Promotion) and 245
   relationships.
4. Check it: `python -m pytest tests/test_graph_neo4j.py -v` compares the live graph with the CSV.

Schema, relationships and query types: [graph/graph_schema.md](graph/graph_schema.md).

## Environment variables

Configuration is read from `.env` in the project root; shell variables take precedence. Copy
[`.env.example`](.env.example). **Never commit `.env`** (it is git-ignored).

| Variable | Required | Purpose |
|---|---|---|
| `LLM_PROVIDER` | no (default `ollama`) | `ollama` or `openai` |
| `OLLAMA_MODEL` | no (default `qwen3:4b-instruct`) | Local model name; Ollama must listen on `127.0.0.1:11434` |
| `OPENAI_API_KEY` | only for `openai` | OpenAI API key |
| `OPENAI_MODEL` | no (default `gpt-5.4-mini`) | OpenAI model name |
| `NEO4J_URI` | for the graph tool | e.g. `bolt://localhost:7687` |
| `NEO4J_USERNAME` / `NEO4J_PASSWORD` | for the graph tool | Database credentials (read-only user recommended) |
| `NEO4J_DATABASE` | for the graph tool | Name of the dedicated sales database (not `system`) |

## Running the application

```powershell
python -m streamlit run app.py
```

Open <http://localhost:8501>. Try the starter buttons or the questions in
[docs/demo_scenarios.md](docs/demo_scenarios.md).

Command-line alternative:

```powershell
python main.py "What should a monthly sales report include?"
```

## Running the tests

```powershell
# Full suite: tests/ + agent/ (existing team tests). Live LLM tests are skipped unless enabled.
python -m pytest

# Also run the live tests against the local Ollama model (used for the final run)
$env:RUN_LIVE_LLM = "1"; python -m pytest -v; Remove-Item Env:RUN_LIVE_LLM

# One component
python -m pytest tests/test_rag.py -v

# Regenerate the Markdown report from the last run
python tests/build_report.py
```

Tests that need a live Neo4j are marked `neo4j` (`tests/test_graph_neo4j.py` plus agent and UI
integration tests). They read the database only and compute expected values from the cleaned CSV. When
Neo4j is unreachable or not configured, they are reported as **BLOCKED** and never as passed. Mocked
graph unit tests are kept separately in `tests/test_graph.py`.

## Testing summary

Actual results of the final audit run (2026-12-09, Python 3.14.6, Neo4j running and seeded, Ollama
`qwen3:4b-instruct`; command `$env:RUN_LIVE_LLM = "1"; python -m pytest -v`): **168 passed, 0 failed,
0 skipped, 0 blocked** in 159.5 s.

| Component | Tests | Passed | Real services used |
|---|---:|---:|---|
| ML tool | 25 | 25 | saved model |
| RAG tool | 24 | 24 | ChromaDB (failures mocked) |
| Graph tool — mocked unit tests | 34 | 34 | none (driver mocked) |
| Graph tool — live Neo4j integration | 14 | 14 | **Neo4j** |
| Agent / LangGraph / LLM | 40 | 40 | 13 live Ollama tests, 5 agent runs on live Neo4j |
| Streamlit UI | 17 | 17 | 2 tests run the real agent + Ollama (+ Neo4j) |
| Existing team tests (`agent/`) | 14 | 14 | none |
| **Total** | **168** | **168** | |

Details: [reports/test_results.md](reports/test_results.md), [logs/pytest.log](logs/pytest.log) and the
QA report [docs/qa_report.md](docs/qa_report.md).

## Screenshots

All screenshots come from the real application (Streamlit + Ollama `qwen3:4b-instruct`) driven in
Microsoft Edge by [`tests/capture_screenshots.py`](tests/capture_screenshots.py). The test-run image is
a rendering of the actual `logs/pytest.log`.

| | |
|---|---|
| **ML prediction**<br>![ML prediction](docs/screenshots/ml_prediction.png) | **RAG document search**<br>![RAG search](docs/screenshots/rag_search.png) |
| **Graph query (live Neo4j): stores that sold P0001**<br>![Graph stores](docs/screenshots/graph_stores_for_product.png) | **Graph query (live Neo4j): regions of S001**<br>![Graph regions](docs/screenshots/graph_store_regions.png) |
| **Graph query (live Neo4j): holiday-promotion stores**<br>![Graph promotions](docs/screenshots/graph_promotion_stores.png) | **Graph database unreachable → handled error**<br>![Graph error](docs/screenshots/graph_database_unavailable.png) |
| **Multi-tool answer (ML + RAG)**<br>![Multi-tool](docs/screenshots/multi_tool.png) | **Unknown product ID → useful error**<br>![Invalid product](docs/screenshots/invalid_product_error.png) |
| **Missing inputs → clarifying question**<br>![Clarification](docs/screenshots/missing_inputs_clarification.png) | **Chat history (follow-up question)**<br>![Chat history](docs/screenshots/chat_history.png) |
| **After clicking New chat**<br>![New chat](docs/screenshots/new_chat_reset.png) | |

**Pytest run** (summary; the full list is in [pytest_results.png](docs/screenshots/pytest_results.png)):

![Pytest summary](docs/screenshots/pytest_summary.png)

The "database unreachable" image comes from a second app instance started with
`NEO4J_URI=bolt://127.0.0.1:7699` (a closed port); the seeded database was not touched.

## Known limitations and external services

- **Neo4j** must be installed, configured in `.env` and seeded with `python -m graph.seed`. Without it,
  the graph tool returns a structured configuration/database error.
- The dataset has **no supplier data**, so the Supplier node and `SUPPLIES` relationship proposed in the
  team guide do not exist, and the product–category relationship is named `SOLD_AS` instead of
  `BELONGS_TO` (see [graph/graph_schema.md](graph/graph_schema.md)).
- Region and category are not fixed per store/product in the source data; the graph reports them with
  record counts.
- **Ollama** must be running with `qwen3:4b-instruct` (or set `LLM_PROVIDER=openai` with an API key).
  The OpenAI path is covered only by offline tests in this QA run.
- The RAG corpus is a single **synthetic** policy document with no promotion policy, and retrieval has
  no relevance threshold. An unrelated question still returns the closest passage.
- With Ollama, the model sometimes requests two tools in one decision (e.g. ML + RAG). Both run in that
  step; the five-decision limit still applies. The team guide describes one action per iteration.
- The forecast is a one-day, conditional estimate (Linear Regression, MAE ≈ 69 units) that depends on
  the business inputs supplied.
- The model artifact was saved with scikit-learn 1.7.2, which is pinned in `requirements.txt` and was
  used for the final QA run. Other scikit-learn versions load it with an `InconsistentVersionWarning`.
- A small local LLM can paraphrase loosely. The numbers and sources shown in the evidence cards under
  each answer are the exact tool outputs.

See [docs/qa_report.md](docs/qa_report.md) for all findings, fixes and recommendations.

## Team members

| # | Role | Name |
|---|---|---|
| M1 | Data Engineer — dataset and preprocessing | *to be completed* |
| M2 | Machine Learning Engineer — regression and prediction | *to be completed* |
| M3 | Vector Database / RAG Engineer — ChromaDB and documents | *to be completed* |
| M4 | Graph Database Engineer — Neo4j and Cypher | *to be completed* |
| M5 | LLM & Tool Integration Engineer — tool contracts and prompts | *to be completed* |
| M6 | LangGraph Engineer / Team Lead — workflow and integration | *to be completed* |
| M7 | Application & QA Engineer — interface, testing and README | *to be completed* |
