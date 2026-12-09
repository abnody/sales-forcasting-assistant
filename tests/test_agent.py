"""Agent / LangGraph tests: agent.workflow.run_sales_agent and agent.llm.

Deterministic tests replace the LLM with a scripted model, so the routing, tool execution,
error handling and the 5-iteration cap are tested without any API. ML and RAG tool calls run
the real tools; the Neo4j driver is mocked.

Tests marked ``live_llm`` call the real local Ollama model. They are opt-in
(RUN_LIVE_LLM=1) because an LLM is non-deterministic and slower.
"""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, ToolMessage
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from neo4j.exceptions import ServiceUnavailable

from agent import llm, tools
from agent.state import MAX_ITERATIONS
from agent.workflow import run_sales_agent
from conftest import (
    FAKE_NEO4J_SETTINGS, POLICY_QUESTION, ROOT, VALID_FORECAST, fake_neo4j_driver, live_llm_enabled,
    neo4j_blocker,
    ollama_available, scripted_model, tool_call,
)
from graph import query as graph_query

GRAPH_RESULT = {"product_id": "P0001", "stores": [{"store_id": "S001", "sales_count": 731, "total_units_sold": 100371}]}


def mocked_graph(factory=None):
    factory = factory or fake_neo4j_driver(GRAPH_RESULT)
    return (patch.object(graph_query, "connection_settings", return_value=FAKE_NEO4J_SETTINGS),
            patch.object(graph_query.GraphDatabase, "driver", factory))


def tool_messages(model):
    messages = model.bind_tools.return_value.invoke.call_args.args[0]
    return [message for message in messages if isinstance(message, ToolMessage)]


def test_tool_registry():
    """AGENT-01 | Tools bound to the LLM | Exactly predict_sales, search_sales_documents, query_business_graph with argument schemas"""
    assert [tool.name for tool in tools.SALES_TOOLS] == [
        "predict_sales", "search_sales_documents", "query_business_graph"]
    assert all(tool.args_schema is not None for tool in tools.SALES_TOOLS)


def test_ml_question_routes_to_predict_sales(record_property):
    """AGENT-02 | Forecast question; model selects predict_sales (real ML tool) then answers | One predict_sales call with a real estimate; status=completed after 2 decisions"""
    model = scripted_model(
        tool_call("predict_sales", VALID_FORECAST),
        AIMessage(content="Estimated sales: about 149 units for P0001 at S001 on 2024-02-01."),
    )
    state = run_sales_agent("Forecast P0001 at S001 on 2024-02-01 ...", model=model)
    assert state["status"] == "completed"
    assert state["iterations"] == 2
    assert [run["tool"] for run in state["tool_results"]] == ["predict_sales"]
    output = state["tool_results"][0]["output"]
    assert output["status"] == "success"
    assert json.loads(tool_messages(model)[0].content) == output
    record_property("actual", f"predict_sales -> {output['result']['predicted_units_sold']} units; completed")


def test_rag_question_routes_to_document_search(record_property):
    """AGENT-03 | Policy question; model selects search_sales_documents (real ChromaDB) then answers with a citation | Real passage from sales_policy.txt passed back to the model; status=completed"""
    model = scripted_model(
        tool_call("search_sales_documents", {"query": POLICY_QUESTION, "top_k": 2}),
        AIMessage(content="Actual sales, forecasted sales and performance differences (sales_policy.txt, page 1)."),
    )
    state = run_sales_agent(POLICY_QUESTION, model=model)
    output = state["tool_results"][0]["output"]
    assert state["status"] == "completed"
    assert output["status"] == "success"
    assert output["result"][0]["source"] == "sales_policy.txt"
    assert "sales_policy.txt" in state["answer"]
    record_property("actual", f"{len(output['result'])} passage(s) from sales_policy.txt; completed")


def test_graph_question_routes_to_business_graph(record_property):
    """AGENT-04 | "Which stores sold P0001?"; model selects query_business_graph (Neo4j driver mocked) | Store totals passed back to the model; status=completed"""
    model = scripted_model(
        tool_call("query_business_graph", {"product_id": "P0001"}),
        AIMessage(content="S001 sold 100,371 units of P0001."),
    )
    settings, driver = mocked_graph()
    with settings, driver:
        state = run_sales_agent("Which stores sold product P0001?", model=model)
    output = state["tool_results"][0]["output"]
    assert state["status"] == "completed"
    assert output == {"status": "success", "result": GRAPH_RESULT, "error": None}
    record_property("actual", "query_business_graph -> S001; completed")


def test_multi_tool_request(record_property):
    """AGENT-05 | Combined request needing ML, RAG and Graph | Three tools run in sequence, one per decision; 4 decisions; trace call_tools x3 then respond"""
    model = scripted_model(
        tool_call("predict_sales", VALID_FORECAST, 1),
        tool_call("search_sales_documents", {"query": "monthly sales report contents"}, 2),
        tool_call("query_business_graph", {"product_id": "P0001"}, 3),
        AIMessage(content="Forecast, report contents and stores combined."),
    )
    settings, driver = mocked_graph()
    with settings, driver:
        state = run_sales_agent("Forecast P0001, tell me what a report needs, and which stores sold it.", model=model)
    assert state["status"] == "completed"
    assert state["iterations"] == 4
    assert [run["tool"] for run in state["tool_results"]] == [
        "predict_sales", "search_sales_documents", "query_business_graph"]
    assert all(run["output"]["status"] == "success" for run in state["tool_results"])
    assert [step["action"] for step in state["trace"]] == ["call_tools"] * 3 + ["respond"]
    assert [message.tool_call_id for message in tool_messages(model)] == ["call-1", "call-2", "call-3"]
    record_property("actual", "3 successful tool calls, 4 decisions, completed")


def test_missing_inputs_lead_to_clarification(record_property):
    """AGENT-06 | "Forecast my sales." without store/product/date; model asks a question | No tool executed; the clarifying question is returned after 1 decision"""
    model = scripted_model(AIMessage(content="Which store, product and date should I forecast?"))
    with patch("agent.nodes.run_tool") as dispatch:
        state = run_sales_agent("Forecast my sales.", model=model)
    dispatch.assert_not_called()
    assert state["iterations"] == 1
    assert state["tool_results"] == []
    assert state["answer"].endswith("?")
    record_property("actual", f"answer: {state['answer']}")


def test_invalid_tool_arguments_are_returned_to_model(record_property):
    """AGENT-07 | Model sends an invalid product ID ("Widget") to predict_sales | INVALID_INPUT returned to the model as an error ToolMessage; agent recovers and answers"""
    model = scripted_model(
        tool_call("predict_sales", {**VALID_FORECAST, "product_id": "Widget"}),
        AIMessage(content="Please give the product ID in the form P0001."),
    )
    state = run_sales_agent("Forecast sales for Widget.", model=model)
    assert state["status"] == "completed"
    assert state["errors"][0]["code"] == "INVALID_INPUT"
    assert tool_messages(model)[0].status == "error"
    record_property("actual", f"INVALID_INPUT -> {state['answer']}")


@pytest.mark.parametrize("question", ["", "   ", None])
def test_empty_question_is_rejected(question):
    """AGENT-08 | Empty, blank or missing user question | ValueError before any model call"""
    model = scripted_model()
    with pytest.raises(ValueError, match="non-empty"):
        run_sales_agent(question, model=model)
    model.bind_tools.return_value.invoke.assert_not_called()


def test_tool_database_failure_is_reported(record_property):
    """AGENT-09 | Neo4j unavailable while the agent calls query_business_graph | DATABASE_ERROR recorded in errors and sent to the model; agent still completes"""
    factory = fake_neo4j_driver(GRAPH_RESULT)
    factory.side_effect = ServiceUnavailable("connection refused")
    model = scripted_model(
        tool_call("query_business_graph", {"product_id": "P0001"}),
        AIMessage(content="The store database is unavailable right now."),
    )
    settings, driver = mocked_graph(factory)
    with settings, driver:
        state = run_sales_agent("Which stores sold P0001?", model=model)
    assert state["status"] == "completed"
    assert state["errors"] == [{"tool": "query_business_graph", "code": "DATABASE_ERROR",
                                "message": "Unable to query the configured sales database."}]
    record_property("actual", "DATABASE_ERROR captured; completed with explanation")


def test_unexpected_tool_exception(record_property):
    """AGENT-10 | A tool raises an unexpected exception | TOOL_ERROR returned without exception details; workflow does not crash"""
    broken = tools._TOOLS_BY_NAME["predict_sales"].model_copy(
        update={"func": MagicMock(side_effect=RuntimeError("secret stack detail"))})
    model = scripted_model(tool_call("predict_sales", VALID_FORECAST), AIMessage(content="The forecast failed."))
    with patch.dict(tools._TOOLS_BY_NAME, {"predict_sales": broken}):
        state = run_sales_agent("Forecast P0001.", model=model)
    assert state["errors"][0]["code"] == "TOOL_ERROR"
    assert "secret stack detail" not in json.dumps(state["tool_results"])
    record_property("actual", "TOOL_ERROR, details hidden")


def test_unknown_tool_name(record_property):
    """AGENT-11 | Model asks for a tool that is not registered | UNKNOWN_TOOL error returned to the model"""
    model = scripted_model(tool_call("delete_database", {}), AIMessage(content="I can't do that."))
    state = run_sales_agent("Delete everything.", model=model)
    assert state["errors"][0]["code"] == "UNKNOWN_TOOL"
    record_property("actual", "UNKNOWN_TOOL")


def test_llm_api_failure(record_property):
    """AGENT-12 | LLM/API call fails (connection error) on the first decision | status=model_error; user-facing notice; no exception details exposed"""
    model = scripted_model(ConnectionError("api.example.invalid refused: key sk-should-not-leak"))
    state = run_sales_agent("Forecast P0001.", model=model)
    assert state["status"] == "model_error"
    assert state["answer"].startswith("The model stopped before completing the request.")
    assert state["errors"][0]["code"] == "ConnectionError"
    assert "sk-should-not-leak" not in json.dumps({k: state[k] for k in ("answer", "errors", "trace")})
    record_property("actual", f"model_error: {state['errors'][0]['code']}")


def test_llm_failure_after_tool_keeps_findings(record_property):
    """AGENT-13 | LLM fails after a successful forecast | status=model_error and the partial answer still contains the verified forecast"""
    model = scripted_model(tool_call("predict_sales", VALID_FORECAST), TimeoutError("timed out"))
    state = run_sales_agent("Forecast P0001 at S001.", model=model)
    assert state["status"] == "model_error"
    assert "Verified findings" in state["answer"]
    assert "S001 / P0001" in state["answer"]
    record_property("actual", "partial answer kept the forecast")


@pytest.mark.parametrize(
    ("decision", "code"),
    [
        (AIMessage(content="", invalid_tool_calls=[{"name": "predict_sales", "args": "{bad json",
                                                     "id": "c1", "error": "parse"}]), "INVALID_TOOL_CALL"),
        (AIMessage(content="   "), "EMPTY_MODEL_RESPONSE"),
    ],
    ids=["unreadable_tool_call", "empty_reply"],
)
def test_malformed_llm_output(record_property, decision, code):
    """AGENT-14 | LLM returns an unreadable tool call or an empty reply | status=model_error with a specific error code"""
    state = run_sales_agent("Forecast P0001.", model=scripted_model(decision))
    assert state["status"] == "model_error"
    assert state["errors"][0]["code"] == code
    record_property("actual", code)


def test_iteration_limit_is_five(record_property):
    """AGENT-15 | Model keeps requesting tools and never answers | Exactly 5 model decisions; status=iteration_limit; summary of findings returned"""
    decisions = [tool_call("predict_sales", VALID_FORECAST, step) for step in range(1, 10)]
    model = scripted_model(*decisions)
    state = run_sales_agent("Keep forecasting forever.", model=model)
    assert MAX_ITERATIONS == 5
    assert model.bind_tools.return_value.invoke.call_count == 5
    assert state["iterations"] == 5
    assert len(state["tool_results"]) == 5
    assert state["status"] == "iteration_limit"
    assert state["answer"].startswith("I reached the 5-decision limit")
    assert "Verified findings" in state["answer"]
    record_property("actual", f"{model.bind_tools.return_value.invoke.call_count} decisions, status=iteration_limit")


def test_final_answer_after_tools(record_property):
    """AGENT-16 | Final response after tool execution | The model's final text is returned unchanged and the trace ends with 'respond'"""
    final = "Expected units: 149 (estimate)."
    model = scripted_model(tool_call("predict_sales", VALID_FORECAST), AIMessage(content=final))
    state = run_sales_agent("Forecast P0001.", model=model)
    assert state["answer"] == final
    assert state["trace"][-1] == {"iteration": 2, "action": "respond", "reason": "model_response", "calls": []}
    record_property("actual", f"answer={final!r}")


def test_execution_log_written_and_redacted(record_property):
    """AGENT-17 | Iteration log (JSONL) for a run that used a credential-like value | One row per decision with iteration, action, tool input/output; secrets redacted"""
    secret = "sk-test-abcdefghijklmnopqrstu"
    model = scripted_model(
        tool_call("search_sales_documents", {"query": f"report {secret}"}),
        AIMessage(content="Done."),
    )
    with tempfile.TemporaryDirectory() as folder:
        log = Path(folder) / "agent_execution.jsonl"
        with patch("agent.nodes.run_tool", return_value={"status": "success", "result": [], "error": None}):
            run_sales_agent("Find the report policy.", model=model, log_path=log)
        rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert [row["iteration"] for row in rows] == [1, 2]
    assert [row["action"] for row in rows] == ["call_tools", "respond"]
    assert rows[0]["calls"][0]["tool"] == "search_sales_documents"
    assert secret not in json.dumps(rows)
    record_property("actual", f"{len(rows)} rows; secret redacted")


# ------------------------------------- agent + real Neo4j (scripted LLM)

@pytest.mark.neo4j
@pytest.mark.parametrize(
    "arguments",
    [{"product_id": "P0001"}, {"query_type": "products_for_store", "store_id": "S001"},
     {"query_type": "store_regions", "store_id": "S001"}, {"query_type": "product_categories", "product_id": "P0001"},
     {"query_type": "promotion_stores"}],
    ids=["stores_for_product", "products_for_store", "store_regions", "product_categories", "promotion_stores"],
)
def test_agent_with_real_neo4j(record_property, arguments):
    """AGENT-19 | Agent workflow + real Neo4j (scripted LLM picks the graph query) | Live graph result reaches the model as a success ToolMessage; status=completed"""
    blocker = neo4j_blocker()
    if blocker:
        pytest.skip(blocker)
    model = scripted_model(tool_call("query_business_graph", arguments), AIMessage(content="Here are the records."))
    state = run_sales_agent("Graph question", model=model)
    output = state["tool_results"][0]["output"]
    assert output["status"] == "success", output
    assert json.loads(tool_messages(model)[0].content) == output
    assert state["status"] == "completed"
    rows = output["result"].get("rows", output["result"].get("stores"))
    assert rows
    record_property("actual", f"{len(rows)} live rows; first={rows[0]}")


def test_partial_answer_includes_graph_rows(record_property):
    """AGENT-20 | LLM fails after a graph query that returned rows (new query types) | model_error partial answer lists the graph rows instead of crashing"""
    rows = {"status": "success", "error": None, "result": {
        "query_type": "store_regions", "store_id": "S001", "rows": [{"region": "East", "sales_count": 3675}]}}
    model = scripted_model(tool_call("query_business_graph", {"query_type": "store_regions", "store_id": "S001"}),
                           RuntimeError("model down"))
    with patch("agent.nodes.run_tool", return_value=rows):
        state = run_sales_agent("Which region does S001 operate in?", model=model)
    assert state["status"] == "model_error"
    assert "Knowledge graph results · store_regions · region=East, sales_count=3675" in state["answer"]
    record_property("actual", "partial answer lists region=East, sales_count=3675")


# ------------------------------------------------------------ LLM configuration

def _configured(values):
    """Environment containing only ``values`` for the LLM settings, with .env ignored."""
    def context():
        env = patch.dict(os.environ, values)
        env.start()
        for name in ("LLM_PROVIDER", "OPENAI_API_KEY", "OPENAI_MODEL", "OLLAMA_MODEL"):
            if name not in values:
                os.environ.pop(name, None)
        return env
    return context


def test_llm_provider_configuration(record_property):
    """AGENT-18 | LLM provider selection from environment variables | ollama -> ChatOllama; openai with key -> ChatOpenAI; openai without key or unknown provider -> ValueError"""
    cases = [
        ({"LLM_PROVIDER": "ollama"}, ChatOllama),
        ({"LLM_PROVIDER": "openai", "OPENAI_API_KEY": "sk-unit-test-not-real"}, ChatOpenAI),
        ({"LLM_PROVIDER": "openai"}, "OPENAI_API_KEY"),
        ({"LLM_PROVIDER": "gemini"}, "LLM_PROVIDER"),
    ]
    with patch.object(llm, "dotenv_values", return_value={}):
        for values, expected in cases:
            env = _configured(values)()
            try:
                if isinstance(expected, str):
                    with pytest.raises(ValueError, match=expected):
                        llm.create_chat_model()
                else:
                    assert isinstance(llm.create_chat_model(), expected)
            finally:
                env.stop()
    record_property("actual", "ollama/openai selected correctly; invalid configs raise ValueError")


# ------------------------------------------------------------ live LLM (Ollama)

LIVE_LOG = ROOT / "logs" / "agent_execution.jsonl"


def _require_live_llm():
    if not live_llm_enabled():
        pytest.skip("Not executed by default: set RUN_LIVE_LLM=1 to call the local Ollama model")
    if not ollama_available():
        pytest.skip("BLOCKED: Ollama is not reachable at 127.0.0.1:11434")


def _live(question):
    with patch.dict(os.environ, {"LLM_PROVIDER": "ollama"}):
        return run_sales_agent(question, log_path=LIVE_LOG)


@pytest.mark.live_llm
def test_live_llm_selects_ml_tool(record_property):
    """AGENT-LIVE-01 | Real Ollama model, complete forecast request | Model selects predict_sales and the run completes with a successful forecast"""
    _require_live_llm()
    state = _live(
        "Forecast daily units sold for product P0001 at store S001 on 2024-02-01. Season Winter, "
        "inventory 300, price 50, discount 10, competitor price 55, holiday promotion yes (1)."
    )
    used = [run["tool"] for run in state["tool_results"]]
    assert "predict_sales" in used, state["answer"]
    assert any(run["output"]["status"] == "success" for run in state["tool_results"] if run["tool"] == "predict_sales")
    assert state["status"] == "completed"
    record_property("actual", f"tools={used}, iterations={state['iterations']}, status={state['status']}")


@pytest.mark.live_llm
def test_live_llm_selects_rag_tool(record_property):
    """AGENT-LIVE-02 | Real Ollama model: "What should a monthly sales report include?" | Model selects search_sales_documents and the answer is based on sales_policy.txt"""
    _require_live_llm()
    state = _live(POLICY_QUESTION)
    used = [run["tool"] for run in state["tool_results"]]
    assert "search_sales_documents" in used, state["answer"]
    assert state["status"] == "completed"
    assert "actual" in state["answer"].lower()
    record_property("actual", f"tools={used}, iterations={state['iterations']}")


@pytest.mark.live_llm
def test_live_llm_asks_for_missing_inputs(record_property):
    """AGENT-LIVE-03 | Real Ollama model: "Forecast sales for next week." (no store/product/inputs) | No successful forecast is invented; the model asks for the missing inputs"""
    _require_live_llm()
    state = _live("Forecast sales for next week.")
    forecasts = [run for run in state["tool_results"]
                 if run["tool"] == "predict_sales" and run["output"]["status"] == "success"]
    assert forecasts == []
    assert state["status"] == "completed"
    record_property("actual", f"no forecast invented; answer starts: {state['answer'][:90]!r}")


@pytest.mark.live_llm
def test_live_llm_multi_tool(record_property):
    """AGENT-LIVE-04 | Real Ollama model: forecast + reporting-policy question in one message | Both predict_sales and search_sales_documents are used within 5 decisions"""
    _require_live_llm()
    state = _live(
        "Forecast units sold for product P0001 at store S001 on 2024-02-01 (Winter, inventory 300, price 50, "
        "discount 10, competitor price 55, holiday promotion 1). Also, according to the sales policy, "
        "what should a monthly sales report include?"
    )
    used = {run["tool"] for run in state["tool_results"]}
    assert {"predict_sales", "search_sales_documents"} <= used, state["answer"]
    assert state["iterations"] <= MAX_ITERATIONS
    record_property("actual", f"tools={sorted(used)}, iterations={state['iterations']}, status={state['status']}")


GRAPH_QUESTIONS = [
    ("Which stores sold product P0001?", "stores_for_product"),
    ("Which products are sold by store S001?", "products_for_store"),
    ("Which region does store S001 operate in?", "store_regions"),
    ("Which category does product P0001 belong to?", "product_categories"),
    ("Which stores participated in holiday promotions?", "promotion_stores"),
]


def _graph_query_type(run):
    return run["arguments"].get("query_type", "stores_for_product")


@pytest.mark.live_llm
@pytest.mark.neo4j
@pytest.mark.parametrize(("question", "query_type"), GRAPH_QUESTIONS, ids=[q for _, q in GRAPH_QUESTIONS])
def test_live_llm_graph_tool(record_property, question, query_type):
    """AGENT-LIVE-05 | Real Ollama model + real Neo4j: graph questions (stores for P0001, products of S001, regions of S001, categories of P0001, holiday-promotion stores) | Model calls query_business_graph with the matching query_type and gets a successful live result"""
    _require_live_llm()
    blocker = neo4j_blocker()
    if blocker:
        pytest.skip(blocker)
    state = _live(question)
    graph_runs = [run for run in state["tool_results"] if run["tool"] == "query_business_graph"]
    assert graph_runs, f"no graph call; answer={state['answer'][:200]}"
    chosen = [_graph_query_type(run) for run in graph_runs]
    assert query_type in chosen, f"query types used: {chosen}"
    matching = [run for run in graph_runs if _graph_query_type(run) == query_type]
    assert matching[-1]["output"]["status"] == "success", matching[-1]["output"]
    assert state["status"] == "completed"
    record_property("actual", f"query_type={chosen}, iterations={state['iterations']}, status={state['status']}")


# ---------------------------------------- LLM tool selection (one decision, real Ollama)

SELECTION_CASES = [
    ("Forecast units sold for product P0002 at store S003 on 2024-03-10. Season Spring, inventory 250, "
     "price 40, discount 5, competitor price 42, holiday promotion 0.", "predict_sales"),
    ("What does the sales policy say about inventory management?", "search_sales_documents"),
    ("Which stores sold product P0005?", "query_business_graph"),
]


@pytest.mark.live_llm
@pytest.mark.parametrize(("question", "tool"), SELECTION_CASES, ids=[tool for _, tool in SELECTION_CASES])
def test_live_llm_first_decision_selects_tool(record_property, question, tool):
    """LLM-LIVE-01 | Real Ollama model, tools bound, one decision only (no workflow) | First response is a well-formed tool call to the expected tool with schema-valid arguments"""
    _require_live_llm()
    from langchain_core.messages import HumanMessage, SystemMessage
    from agent.prompts import SALES_ASSISTANT_PROMPT
    with patch.dict(os.environ, {"LLM_PROVIDER": "ollama"}):
        model = llm.bind_sales_tools(llm.create_chat_model())
    decision = model.invoke([SystemMessage(content=SALES_ASSISTANT_PROMPT), HumanMessage(content=question)])
    assert not decision.invalid_tool_calls
    names = [call["name"] for call in decision.tool_calls]
    assert names and names[0] == tool, f"tool calls: {names}; text: {decision.text[:200]}"
    schema = tools._TOOLS_BY_NAME[tool].args_schema
    schema.model_validate(decision.tool_calls[0]["args"])
    record_property("actual", f"{names[0]}({decision.tool_calls[0]['args']})")


@pytest.mark.live_llm
def test_live_llm_single_round_helper(record_property):
    """LLM-LIVE-02 | agent.llm.ask_sales_assistant (M5 one-round helper) with real Ollama and real RAG | Non-empty answer grounded in the policy (mentions actual/forecasted sales)"""
    _require_live_llm()
    with patch.dict(os.environ, {"LLM_PROVIDER": "ollama"}):
        answer = llm.ask_sales_assistant(POLICY_QUESTION)
    assert answer.strip()
    assert "forecast" in answer.lower() and "actual" in answer.lower()
    record_property("actual", answer[:120].replace("\n", " "))
