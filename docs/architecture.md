# System Architecture — Sales Forecasting Assistant

This document describes the architecture as it is **actually implemented** in this repository
(not the original plan). File references point to the code that implements each part.

## 1. Overview

The assistant is a LangGraph agent that receives a user question, lets an LLM decide which tool to
call, runs the tool, feeds the structured result back to the LLM and repeats until the LLM answers,
the model fails, or the agent reaches **5 decisions**.

| Layer | Implementation | Files |
|---|---|---|
| User interface | Streamlit chat app; CLI fallback | `app.py`, `main.py` |
| Agent workflow | LangGraph `StateGraph` with `decide`, `tools` and `limit` nodes | `agent/workflow.py`, `agent/nodes.py`, `agent/state.py` |
| LLM | Ollama `qwen3:4b-instruct` (default) or OpenAI (`gpt-5.4-mini`) via LangChain | `agent/llm.py`, `agent/prompts.py` |
| Tool layer | 3 LangChain `StructuredTool`s with strict Pydantic schemas and one common response format | `agent/tools.py`, `agent/schemas.py` |
| ML tool | Saved scikit-learn pipeline (Linear Regression, model `simple-1.0`) | `ml/predict.py`, `artifacts/simple/` |
| RAG tool | ChromaDB persistent collection `sales_documents`, `all-MiniLM-L6-v2` embeddings | `rag/retrieve.py`, `rag/ingest_documents.py`, `artifacts/chroma_db/` |
| Graph tool | Neo4j, fixed parameterized read-only Cypher | `graph/query.py`, `graph/config.py`, `graph/seed.py` |
| Logging | One JSON line per agent decision, credentials redacted | `agent/logger.py` → `logs/agent_execution.jsonl` |

## 2. Architecture diagram

```mermaid
flowchart LR
    user([User]) --> ui["Streamlit UI<br/>app.py"]
    user -.-> cli["CLI<br/>main.py"]
    ui --> agent["run_sales_agent()<br/>agent/workflow.py"]
    cli -.-> agent

    subgraph LG["LangGraph agent (max 5 decisions)"]
        decide["decide node<br/>LLM picks a tool or answers"]
        tools_node["tools node<br/>execute_tools / run_tool"]
        limit["limit node<br/>summary of findings"]
        decide -->|tool calls| tools_node
        tools_node -->|iterations < 5| decide
        tools_node -->|iterations = 5| limit
    end

    agent --> decide
    decide <--> llm[("LLM<br/>Ollama qwen3:4b-instruct<br/>or OpenAI")]
    decide -->|answer / clarification / model error| result["Answer + tool evidence + trace"]
    limit --> result
    result --> ui
    result --> log[["logs/agent_execution.jsonl"]]

    tools_node --> ml["predict_sales<br/>ml/predict.py"]
    tools_node --> rag["search_sales_documents<br/>rag/retrieve.py"]
    tools_node --> kg["query_business_graph<br/>graph/query.py"]

    ml --> model[("sales_model.joblib<br/>artifacts/simple")]
    rag --> chroma[("ChromaDB<br/>artifacts/chroma_db")]
    kg --> neo4j[("Neo4j<br/>sales database")]

    csv[/"data/processed/cleaned_sales.csv"/] -.->|train.py| model
    docs[/"rag/documents/*.txt, *.pdf"/] -.->|ingest_documents.py| chroma
    csv -.->|graph.seed| neo4j
```

### Knowledge-graph schema (as seeded and verified on the live database)

```mermaid
flowchart LR
    S(["Store<br/>5"]) -->|"SELLS<br/>sales_count, total_units_sold"| P(["Product<br/>20"])
    S -->|"SOLD_IN<br/>sales_count"| R(["Region<br/>4"])
    P -->|"SOLD_AS<br/>sales_count"| C(["Category<br/>5"])
    S -->|"RUNS_PROMOTION<br/>sales_count"| PR(["Promotion<br/>1"])
    PR -->|"APPLIES_TO<br/>sales_count"| P
```

`query_type` → relationship used: `stores_for_product` / `products_for_store` → `SELLS`;
`store_regions` → `SOLD_IN`; `product_categories` → `SOLD_AS`; `promotion_stores` → `RUNS_PROMOTION`;
`product_promotions` → `APPLIES_TO`. Details in [graph/graph_schema.md](../graph/graph_schema.md).

Dashed arrows are offline build steps (training, ingestion, seeding); solid arrows run on every question.

## 3. Request lifecycle

```mermaid
sequenceDiagram
    participant U as User (Streamlit)
    participant W as run_sales_agent
    participant D as decide node (LLM)
    participant T as tools node
    participant X as Tool (ML / RAG / Graph)

    U->>W: question + chat history
    W->>D: system prompt + history + question
    loop until answer, model error, or 5 decisions
        D->>D: LLM.invoke(messages)
        alt LLM requests a tool
            D->>T: AIMessage with tool_calls
            T->>X: run_tool(name, args) – Pydantic validation first
            X-->>T: {status, result, error}
            T-->>D: ToolMessage (JSON, status success/error)
        else LLM answers or asks a clarifying question
            D-->>W: status = completed
        end
    end
    W->>W: append_trace() → logs/agent_execution.jsonl
    W-->>U: answer, status, tool_results
```

## 4. Agent state and routing (`agent/state.py`, `agent/workflow.py`)

`SalesAgentState` holds `question`, `messages` (LangChain messages, appended), `tool_results`,
`errors`, `trace` (appended lists), `iterations`, `status` and `answer`.

| Node | What it does | Next |
|---|---|---|
| `decide` | Increments `iterations`, calls the tool-bound LLM. | `tools` if the LLM requested tools; otherwise `END` |
| `tools` | Runs every requested tool through `run_tool`, adds one `ToolMessage` per call. | `limit` if `iterations >= 5`, otherwise `decide` |
| `limit` | Sets `status = "iteration_limit"` and builds a summary of verified findings and unresolved work (no further tool calls). | `END` |

Final `status` values: `completed`, `model_error` (LLM exception, unreadable tool call or empty
reply — earlier tool evidence is kept in a partial answer), `iteration_limit`.

## 5. Tool contract (`agent/tools.py`, `agent/schemas.py`)

The LLM sees three tools. Arguments are validated with strict Pydantic models
(`extra="forbid"`, no type coercion) **before** the underlying function runs. Every tool result is
normalized to one shape:

```json
{"status": "success", "result": {...} | [...], "error": null}
{"status": "error",   "result": null, "error": {"code": "...", "message": "..."}}
```

| Tool | Input schema | Success `result` | Error codes |
|---|---|---|---|
| `predict_sales` | `date` (YYYY-MM-DD, real calendar date), `store_id`, `product_id` (`P` + 4 digits), `seasonality` (Spring/Summer/Autumn/Winter), `inventory_level`, `price`, `discount` (0–100), `competitor_pricing`, `holiday_promotion` (0/1) | `predicted_units_sold`, identifiers, model name/version, test MAE | `INVALID_INPUT`, `UNKNOWN_STORE`, `UNKNOWN_PRODUCT`, `TOOL_ERROR` |
| `search_sales_documents` | `query` (non-empty), `top_k` (> 0, default 5) | list of `{content, source, page, distance}`; `[]` when nothing is found | `INVALID_INPUT`, `TOOL_ERROR` |
| `query_business_graph` | `query_type` (6 values, default `stores_for_product`), `product_id` (`P` + 4 digits) and/or `store_id` (`S` + 3 digits) as the query type needs | default: `{product_id, stores: [{store_id, sales_count, total_units_sold}]}`; other types: `{query_type, <id>, rows: [...]}` | `INVALID_INPUT`, `UNKNOWN_PRODUCT`, `UNKNOWN_STORE`, `CONFIGURATION_ERROR`, `DATABASE_ERROR` |

Unexpected exceptions become `TOOL_ERROR` with a generic message, so internal details (hosts,
stack traces) are not passed to the LLM or the UI. Unknown tool names return `UNKNOWN_TOOL`.

## 6. The three tools

**ML — `predict_sales`.** Loads `artifacts/simple/sales_model.joblib` (a scikit-learn `Pipeline`
with `ColumnTransformer` → `LinearRegression`) and `model_metrics.json`. It validates IDs and
season against the training metadata, derives date features (year, month, day of week, day of
month, weekend flag), predicts one day of units sold and clamps negatives to 0. Test MAE 68.76,
RMSE 87.80, R² 0.34 (from `model_metrics.json`).

**RAG — `search_sales_documents`.** Opens the persistent ChromaDB collection `sales_documents`
and embeds the query with `all-MiniLM-L6-v2`. It returns the nearest chunks with source file, page and
distance. Documents are ingested by `rag/ingest_documents.py` (800-character chunks, 120 overlap).
The current corpus is one synthetic document, `rag/documents/sales_policy.txt`.

**Knowledge graph — `query_business_graph`.** Reads `NEO4J_*` settings from `.env` / environment,
opens a READ session on the named database and runs the fixed Cypher query for the requested
`query_type`, with the store/product ID as a bound parameter (no query text comes from the LLM). The
default `stores_for_product` returns the stores linked to the product via `(:Store)-[:SELLS]->(:Product)`
with `sales_count` and `total_units_sold`; the other five types return `rows`. `graph/seed.py` builds Store, Product, Category, Region
and Promotion nodes with `SELLS`, `SOLD_IN`, `SOLD_AS`, `RUNS_PROMOTION` and `APPLIES_TO`
relationships from the cleaned CSV.

## 7. Configuration

| Variable | Used by | Default |
|---|---|---|
| `LLM_PROVIDER` | `agent/llm.py` | `ollama` |
| `OLLAMA_MODEL` | `agent/llm.py` (server fixed at `http://127.0.0.1:11434`) | `qwen3:4b-instruct` |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | `agent/llm.py` when `LLM_PROVIDER=openai` | model `gpt-5.4-mini` |
| `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE` | `graph/config.py` | none (all required) |

Shell environment variables override values in `.env`.

## 8. Logging

After each run `agent/logger.py` appends one JSON line per decision to `logs/agent_execution.jsonl`:
`run_id`, `iteration`, `action` (`call_tools` / `respond` / `model_error`), `reason` and, for tool
steps, every call's arguments and output. Values of `OPENAI_API_KEY` and `NEO4J_PASSWORD`, any
`sk-...` key pattern and credential-named fields are replaced with `[redacted]`.
