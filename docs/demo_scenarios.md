# Demo Scenarios — Sales Forecasting Assistant

Practical scenarios for presenting the project. Each one was run against the real application
(Streamlit + Ollama `qwen3:4b-instruct`) on 2026-12-09, and the linked screenshot shows that run.
LLM wording varies between runs; the **tool selection** and **tool results** are what to point out.

**Before the demo**

```powershell
ollama list                     # qwen3:4b-instruct must be listed
python -m streamlit run app.py  # opens http://localhost:8501
```

The first RAG question after starting the app takes longer (~15–25 s), because the embedding
model loads on first use. Ask one warm-up question before presenting.

---

## 1. ML prediction

| | |
|---|---|
| **Question** | `Forecast daily units sold for product P0001 at store S001 on 2024-02-01. Season Winter, inventory 300, price 50, discount 10, competitor price 55, holiday promotion 1.` |
| **Expected tool** | `predict_sales` (1 tool call, 2 decisions) |
| **Expected behavior** | The answer states the estimate (149.09 units) and repeats store, product and date. A metric card "Estimated units sold" appears under the answer. |
| **What to demonstrate** | The number comes from the saved model, not the LLM. The card shows the tool's exact value, and the LLM should call it an estimate (MAE ≈ 69 units). |
| **Screenshot** | [`screenshots/ml_prediction.png`](screenshots/ml_prediction.png) |

Note: the **Forecast sales** starter button sends only "Forecast daily sales for product P0001 at
store S001." That message omits the date and business inputs, so the prompt instructs the model to
ask for them (scenario 5). This starter was not part of the captured runs.

## 2. RAG question answering

| | |
|---|---|
| **Question** | `What should a monthly sales report include?` (or the **Check reporting policy** starter) |
| **Expected tool** | `search_sales_documents` |
| **Expected behavior** | The answer lists actual sales, forecasted sales and performance differences, and cites `sales_policy.txt`, page 1. An expander "sales_policy.txt · Page 1" shows the retrieved passage. |
| **What to demonstrate** | Open the expander to show the source text. Point out the "SYNTHETIC DATA - FOR TESTING ONLY" label, which the assistant mentions. |
| **Screenshot** | [`screenshots/rag_search.png`](screenshots/rag_search.png) |

## 3. Knowledge-graph queries (live Neo4j)

Requires Neo4j running and seeded (`python -m graph.seed`). All three questions below were run against
the live database; the numbers match `data/processed/cleaned_sales.csv` (checked by `tests/test_graph_neo4j.py`).

| Question | Expected tool call | Expected result | Screenshot |
|---|---|---|---|
| `Which stores sold product P0001?` (or the **Find selling stores** starter) | `query_business_graph(query_type="stores_for_product", product_id="P0001")` | Table of S001–S005, 731 records each; units S001 100,371 · S002 105,999 · S003 94,620 · S004 101,270 · S005 95,801 | [`graph_stores_for_product.png`](screenshots/graph_stores_for_product.png) |
| `Which region does store S001 operate in?` | `query_type="store_regions", store_id="S001"` | Four regions with record counts: East 3,675 · South 3,663 · West 3,645 · North 3,637 | [`graph_store_regions.png`](screenshots/graph_store_regions.png) |
| `Which stores participated in holiday promotions?` | `query_type="promotion_stores"` | All five stores with promotion records: S001 7,232 · S002 7,313 · S003 7,246 · S004 7,266 · S005 7,296 | [`graph_promotion_stores.png`](screenshots/graph_promotion_stores.png) |

Other questions the graph tool answers: `Which products are sold by store S001?` (20 products) and
`Which category does product P0001 belong to?` (5 categories with counts: Groceries 763 first).

**What to demonstrate:** the LLM picks the `query_type` itself; the table under the answer is the exact
database result. Explain that in this dataset a store's region and a product's category vary between
rows, so the graph reports several with counts instead of a single value. Store IDs have three digits
(`S001`); `S0001` is rejected as invalid.

## 4. Multi-tool request

| | |
|---|---|
| **Question** | `Forecast daily units sold for product P0001 at store S001 on 2024-02-01. Season Winter, inventory 300, price 50, discount 10, competitor price 55, holiday promotion 1. Also, according to the sales policy, what should a monthly sales report include?` |
| **Expected tools** | `predict_sales` and `search_sales_documents`, chosen dynamically, at most 5 decisions |
| **Expected behavior** | One answer with two sections (forecast + report contents), a metric card and a source expander. |
| **What to demonstrate** | The LLM chose two different tools for one message. Show `logs/agent_execution.jsonl` to display the iterations and tool inputs/outputs for that run. |
| **Screenshot** | [`screenshots/multi_tool.png`](screenshots/multi_tool.png) |

## 5. Error handling and clarification

| Case | Question | Expected behavior | Screenshot |
|---|---|---|---|
| Missing inputs | `Forecast sales for next week.` | No tool call; the assistant asks for date, store, product, season (Spring/Summer/Autumn/Winter), inventory, price, discount, competitor price and promotion flag | [`missing_inputs_clarification.png`](screenshots/missing_inputs_clarification.png) |
| Invalid ID | `Forecast units sold for product P0999 at store S001 on 2024-02-01. Season Winter, inventory 300, price 50, discount 10, competitor price 55, holiday promotion 0.` | `predict_sales` returns `UNKNOWN_PRODUCT`; the assistant asks for a valid ID; a warning shows "Unknown product ID" | [`invalid_product_error.png`](screenshots/invalid_product_error.png) |
| Database unavailable | `Which stores sold product P0001?` with Neo4j unreachable (captured from a second app instance with `NEO4J_URI=bolt://127.0.0.1:7699`) | `DATABASE_ERROR`; the assistant explains it and a warning shows "Unable to query the configured sales database." | [`graph_database_unavailable.png`](screenshots/graph_database_unavailable.png) |
| Iteration limit | Not reproducible on demand with a real LLM | Shown by automated test AGENT-15 (`python -m pytest tests/test_agent.py -k iteration_limit -v`): exactly 5 decisions, then a summary | — |
| LLM unavailable | Stop Ollama (`ollama stop` / quit the tray app), then ask anything | The assistant shows "The model stopped before completing the request." plus a warning box | not captured |

## 6. Chat history and New chat

1. Ask `What should a monthly sales report include?`
2. Follow up with `Which of those items does the forecast tool help with?` The assistant uses the
   previous turn ("forecasted sales") — see [`chat_history.png`](screenshots/chat_history.png).
3. Click **New chat**. The conversation clears and the starter buttons return — see
   [`new_chat_reset.png`](screenshots/new_chat_reset.png).

## 7. Showing the tests

```powershell
python -m pytest                       # all tests except the live LLM ones (live Neo4j tests run if Neo4j is up)
$env:RUN_LIVE_LLM = "1"; python -m pytest; Remove-Item Env:RUN_LIVE_LLM   # full run: 168 tests, about 2.5 minutes
python -m pytest tests/test_graph_neo4j.py -v   # live graph checks only
python tests/build_report.py           # regenerates reports/test_results.md
```
