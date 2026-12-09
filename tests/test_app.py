"""Streamlit UI tests for app.py using streamlit.testing.v1.AppTest (headless).

The agent is replaced with a mock so the UI can be tested without an LLM.
"""

from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from conftest import ROOT

APP = str(ROOT / "app.py")
TIMEOUT = 60

FORECAST_TURN = {
    "answer": "Estimated **149.09** units for P0001 at S001 on 2024-02-01.",
    "status": "completed",
    "tool_results": [{"tool": "predict_sales", "output": {"status": "success", "result": {
        "store_id": "S001", "product_id": "P0001", "date": "2024-02-01", "predicted_units_sold": 149.09}}}],
}
POLICY_TURN = {
    "answer": "Include actual sales, forecasted sales and performance differences.",
    "status": "completed",
    "tool_results": [{"tool": "search_sales_documents", "output": {"status": "success", "result": [
        {"source": "sales_policy.txt", "page": 1, "content": "Sales reports should include actual sales."}]}}],
}
GRAPH_TURN = {
    "answer": "S001 sold P0001.",
    "status": "completed",
    "tool_results": [{"tool": "query_business_graph", "output": {"status": "success", "result": {
        "product_id": "P0001", "stores": [{"store_id": "S001", "sales_count": 731, "total_units_sold": 100371}]}}}],
}
ERROR_TURN = {
    "answer": "The store database is unavailable.",
    "status": "completed",
    "tool_results": [{"tool": "query_business_graph", "output": {"status": "error", "result": None, "error": {
        "code": "DATABASE_ERROR", "message": "Unable to query the configured sales database."}}}],
}


def start(result=None, **kwargs):
    agent = patch("agent.workflow.run_sales_agent", return_value=result, **kwargs)
    run = agent.start()
    app = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    return app, run, agent


@pytest.fixture
def stop_patches():
    patches = []
    yield patches
    for item in patches:
        item.stop()


def ask(result, question, stop_patches, **kwargs):
    app, run, agent = start(result, **kwargs)
    stop_patches.append(agent)
    app.chat_input[0].set_value(question).run()
    return app, run


def test_app_starts(stop_patches, record_property):
    """UI-01 | Open the app | No exception; title, intro caption, chat input, New chat and 3 starter buttons shown"""
    app, _, agent = start()
    stop_patches.append(agent)
    assert not app.exception
    assert app.title[0].value == "Sales Forecasting Assistant"
    assert "Forecast daily sales" in app.caption[0].value
    assert len(app.chat_input) == 1
    assert [button.label for button in app.button] == [
        "New chat", "Forecast sales", "Check reporting policy", "Find selling stores"]
    record_property("actual", f"{len(app.button)} buttons, chat input present, no exception")


def test_user_message_and_assistant_reply(stop_patches, record_property):
    """UI-02 | Type a question in the chat input | Agent called with the question; user and assistant messages displayed"""
    app, run = ask(POLICY_TURN, "What should a monthly sales report include?", stop_patches)
    assert not app.exception
    assert run.call_args.args[0] == "What should a monthly sales report include?"
    # AppTest keeps one stale element from the pre-rerun pass, so check the rendered turn itself.
    assert [message.name for message in app.chat_message][:2] == ["user", "assistant"]
    assert app.chat_message[0].text[0].value == "What should a monthly sales report include?"
    assert app.chat_message[1].markdown[0].value == POLICY_TURN["answer"]
    record_property("actual", "user + assistant messages rendered")


def test_forecast_result_card(stop_patches, record_property):
    """UI-03 | Display of a predict_sales result | Metric 'Estimated units sold' = 149.09 with store/product/date caption"""
    app, _ = ask(FORECAST_TURN, "Forecast P0001", stop_patches)
    assert app.metric[0].label == "Estimated units sold"
    assert app.metric[0].value == "149.09"
    assert any("Store S001 · Product P0001 · 2024-02-01" in item.value for item in app.caption)
    record_property("actual", f"metric={app.metric[0].value}")


def test_document_sources(stop_patches, record_property):
    """UI-04 | Display of a search_sales_documents result | Expander labelled with source and page, containing the passage"""
    app, _ = ask(POLICY_TURN, "Report contents?", stop_patches)
    assert app.expander[0].label == "sales_policy.txt · Page 1"
    assert app.expander[0].text[0].value == "Sales reports should include actual sales."
    record_property("actual", app.expander[0].label)


def test_graph_table(stop_patches, record_property):
    """UI-05 | Display of a query_business_graph result | Dataframe of stores with units sold"""
    app, _ = ask(GRAPH_TURN, "Which stores sold P0001?", stop_patches)
    frame = app.dataframe[0].value
    assert list(frame["store_id"]) == ["S001"]
    assert int(frame["total_units_sold"][0]) == 100371
    record_property("actual", "dataframe with S001 / 100371")


def test_tool_error_is_shown(stop_patches, record_property):
    """UI-06 | A tool returns an error | Error message shown as a warning; app does not crash"""
    app, _ = ask(ERROR_TURN, "Which stores sold P0001?", stop_patches)
    assert not app.exception
    assert app.warning[0].value == "Unable to query the configured sales database."
    record_property("actual", f"warning: {app.warning[0].value}")


def test_empty_results_are_explained(stop_patches, record_property):
    """UI-07 | Search with no passages and graph with no stores | Captions 'No supporting passages found.' and 'No stores found for this product.'"""
    empty = {"answer": "Nothing found.", "status": "completed", "tool_results": [
        {"tool": "search_sales_documents", "output": {"status": "success", "result": []}},
        {"tool": "query_business_graph", "output": {"status": "success", "result": {"product_id": "P0020", "stores": []}}},
    ]}
    app, _ = ask(empty, "Anything?", stop_patches)
    captions = [item.value for item in app.caption]
    assert "No supporting passages found." in captions
    assert "No stores found for this product." in captions
    record_property("actual", "both empty-state captions shown")


def test_chat_history(stop_patches, record_property):
    """UI-08 | Two questions in a row | Both turns stay visible (4 messages) and the second call receives the first turn as history"""
    app, run = ask(POLICY_TURN, "First question", stop_patches)
    app.chat_input[0].set_value("Second question").run()
    assert len(app.chat_message) == 4
    history = run.call_args.kwargs["history"]
    assert [message.content for message in history] == ["First question", POLICY_TURN["answer"]]
    record_property("actual", f"{len(app.chat_message)} messages; history={len(history)} messages")


def test_new_chat_clears_history(stop_patches, record_property):
    """UI-09 | Click New chat after a conversation | Messages cleared; starter buttons shown again"""
    app, _ = ask(POLICY_TURN, "First question", stop_patches)
    app.button(key="new_chat").click().run()
    assert not app.chat_message
    assert len(app.button) == 4
    record_property("actual", "0 messages, starters back")


def test_starter_button(stop_patches, record_property):
    """UI-10 | Click the 'Forecast sales' starter button | Starter prompt sent to the agent"""
    app, run, agent = start(FORECAST_TURN)
    stop_patches.append(agent)
    app.button[1].click().run()
    assert run.call_args.args[0] == "Forecast daily sales for product P0001 at store S001."
    record_property("actual", run.call_args.args[0])


def test_model_error_turn(stop_patches, record_property):
    """UI-11 | Agent returns status=model_error | Warning "The model couldn't finish this request." shown; failed turn excluded from the next history"""
    failed = {"answer": "The model stopped before completing the request.", "status": "model_error", "tool_results": []}
    app, run = ask(failed, "Forecast P0001", stop_patches)
    assert "The model couldn't finish this request." in [item.value for item in app.warning]
    app.chat_input[0].set_value("Try again").run()
    assert run.call_args.kwargs["history"] == []
    record_property("actual", "warning shown; history=[] on retry")


def test_iteration_limit_turn(stop_patches, record_property):
    """UI-12 | Agent returns status=iteration_limit | Info box "The agent reached its decision limit." shown"""
    limited = {"answer": "I reached the 5-decision limit...", "status": "iteration_limit", "tool_results": []}
    app, _ = ask(limited, "Loop", stop_patches)
    assert app.info[0].value == "The agent reached its decision limit."
    record_property("actual", app.info[0].value)


def test_configuration_error_is_displayed(stop_patches, record_property):
    """UI-13 | Agent raises ValueError (e.g. missing OPENAI_API_KEY) | Error text shown as the assistant reply; no crash"""
    app, _ = ask(None, "Forecast", stop_patches, side_effect=ValueError("Set OPENAI_API_KEY in the project .env or the environment."))
    assert not app.exception
    assert "Set OPENAI_API_KEY" in " ".join(item.value for item in app.markdown)
    assert "The model couldn't finish this request." in [item.value for item in app.warning]
    record_property("actual", "ValueError text displayed with warning")


def test_blank_input_is_ignored(stop_patches, record_property):
    """UI-14 | Submit a whitespace-only message | Agent not called; no messages added"""
    app, run = ask(POLICY_TURN, "    ", stop_patches)
    run.assert_not_called()
    assert not app.chat_message
    record_property("actual", "agent not called")


def test_graph_rows_table(stop_patches, record_property):
    """UI-15 | Display of a new graph query type (store_regions rows) and of an empty rows result | Captioned dataframe of rows; 'No matching graph records found.' when rows is empty"""
    regions = {"answer": "S001 has records in 2 regions.", "status": "completed", "tool_results": [
        {"tool": "query_business_graph", "output": {"status": "success", "result": {
            "query_type": "store_regions", "store_id": "S001",
            "rows": [{"region": "East", "sales_count": 3675}, {"region": "South", "sales_count": 3663}]}}},
        {"tool": "query_business_graph", "output": {"status": "success", "result": {
            "query_type": "product_promotions", "product_id": "P0020", "rows": []}}},
    ]}
    app, _ = ask(regions, "Which region does S001 operate in?", stop_patches)
    assert not app.exception
    assert list(app.dataframe[0].value["region"]) == ["East", "South"]
    captions = [item.value for item in app.caption]
    assert "Sales records by region" in captions
    assert "No matching graph records found." in captions
    record_property("actual", "rows table + empty-state caption shown")


# ------------------------------------------- Streamlit + real agent (no mocks)

def _real_app():
    from conftest import live_llm_enabled, neo4j_blocker, ollama_available
    if not live_llm_enabled():
        pytest.skip("Not executed by default: set RUN_LIVE_LLM=1 to call the local Ollama model")
    if not ollama_available():
        pytest.skip("BLOCKED: Ollama is not reachable at 127.0.0.1:11434")
    return AppTest.from_file(APP, default_timeout=300).run(), neo4j_blocker


@pytest.mark.live_llm
def test_real_agent_forecast_in_ui(record_property):
    """UI-LIVE-01 | Streamlit app with the real agent, real Ollama and real model (nothing mocked) | Assistant reply plus the 'Estimated units sold' card from the real predict_sales result"""
    app, _ = _real_app()
    app.chat_input[0].set_value(
        "Forecast daily units sold for product P0001 at store S001 on 2024-02-01. Season Winter, "
        "inventory 300, price 50, discount 10, competitor price 55, holiday promotion 1.").run()
    assert not app.exception
    assert app.metric and app.metric[0].label == "Estimated units sold"
    assert float(app.metric[0].value) == pytest.approx(149.09)
    record_property("actual", f"metric={app.metric[0].value}")


@pytest.mark.live_llm
@pytest.mark.neo4j
def test_real_agent_graph_in_ui(record_property):
    """UI-LIVE-02 | Streamlit app with the real agent, real Ollama and real Neo4j: "Which stores sold product P0001?" | Store table with the live totals (S001 = 100371 units)"""
    app, blocker = _real_app()
    reason = blocker()
    if reason:
        pytest.skip(reason)
    app.chat_input[0].set_value("Which stores sold product P0001?").run()
    assert not app.exception
    frame = app.dataframe[0].value
    totals = dict(zip(frame["store_id"], frame["total_units_sold"]))
    assert int(totals["S001"]) == 100371
    record_property("actual", f"{len(totals)} stores; S001={totals['S001']}")
