from pathlib import Path

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

from agent.workflow import run_sales_agent


LOG_PATH = Path(__file__).with_name("logs") / "agent_execution.jsonl"
STARTERS = (
    ("Forecast sales", "Forecast daily sales for product P0001 at store S001."),
    ("Check reporting policy", "According to the sales policy, what should a monthly sales report include?"),
    ("Find selling stores", "Which stores sold product P0001?"),
)
GRAPH_CAPTIONS = {
    "products_for_store": "Historical sales by product",
    "store_regions": "Sales records by region",
    "product_categories": "Sales records by category",
    "promotion_stores": "Stores with holiday-promotion sales records",
    "product_promotions": "Promotions recorded for this product",
}


def show_evidence(executions):
    for execution in executions:
        output = execution["output"]
        if output["status"] == "error":
            st.warning(output["error"]["message"])
            continue

        result = output["result"]
        if execution["tool"] == "search_sales_documents":
            if not result:
                st.caption("No supporting passages found.")
            for passage in result:
                with st.expander(f"{passage['source']} · Page {passage['page']}"):
                    st.text(passage["content"])
        elif execution["tool"] == "predict_sales":
            with st.container(border=True):
                st.metric("Estimated units sold", result["predicted_units_sold"])
                st.caption(f"Store {result['store_id']} · Product {result['product_id']} · {result['date']}")
        elif execution["tool"] == "query_business_graph" and "rows" in result:
            if result["rows"]:
                st.caption(GRAPH_CAPTIONS.get(result["query_type"], "Knowledge graph results"))
                st.dataframe(result["rows"], hide_index=True)
            else:
                st.caption("No matching graph records found.")
        elif execution["tool"] == "query_business_graph":
            if result["stores"]:
                st.caption(f"Historical sales by store · {result['product_id']}")
                st.dataframe(
                    result["stores"],
                    hide_index=True,
                    column_config={
                        "store_id": "Store",
                        "sales_count": "Sales records",
                        "total_units_sold": "Units sold",
                    },
                )
            else:
                st.caption("No stores found for this product.")


def show_reply(turn):
    with st.chat_message("assistant"):
        st.markdown(turn["answer"])
        if turn["status"] == "model_error":
            st.warning("The model couldn't finish this request.")
        elif turn["status"] == "iteration_limit":
            st.info("The agent reached its decision limit.")
        show_evidence(turn["tool_results"])


st.set_page_config(page_title="Sales Forecasting Assistant")
turns = st.session_state.setdefault("turns", [])
title_area, actions = st.columns([4, 1], vertical_alignment="center")
title_area.title("Sales Forecasting Assistant")
if actions.button("New chat", key="new_chat", width="stretch"):
    turns.clear()
    st.rerun()
if not turns:
    st.caption("Forecast daily sales, look up sales policies, or find which stores sold a product.")

for turn in turns:
    with st.chat_message("user"):
        st.text(turn["question"])
    show_reply(turn)

starter = None
if not turns:
    for column, (label, prompt) in zip(st.columns(3), STARTERS):
        if column.button(label, width="stretch"):
            starter = prompt

question = st.chat_input("Ask a sales question") or starter
if question and question.strip():
    with st.chat_message("user"):
        st.text(question)
    history = [
        message
        for turn in turns if turn["status"] != "model_error"
        for message in (HumanMessage(content=turn["question"]), AIMessage(content=turn["answer"]))
    ]
    with st.spinner("Checking the available information…"):
        try:
            state = run_sales_agent(question, history=history, log_path=LOG_PATH)
        except ValueError as error:
            state = {"answer": str(error), "status": "model_error", "tool_results": []}
    turn = {"question": question, **{key: state[key] for key in ("answer", "status", "tool_results")}}
    turns.append(turn)
    st.rerun()
