from collections.abc import Sequence
from functools import partial
from pathlib import Path
from typing import Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from .llm import bind_sales_tools, create_chat_model
from .logger import append_trace
from .nodes import decide, end_at_limit, execute_tools
from .prompts import AGENT_WORKFLOW_PROMPT, SALES_ASSISTANT_PROMPT
from .state import MAX_ITERATIONS, SalesAgentState


def _after_decision(state: SalesAgentState) -> Literal["tools", "__end__"]:
    return "tools" if state["status"] == "running" else END


def _after_tools(state: SalesAgentState) -> Literal["decide", "limit"]:
    return "limit" if state["iterations"] >= MAX_ITERATIONS else "decide"


def build_sales_agent(model: BaseChatModel | None = None):
    provider = create_chat_model() if model is None else model
    tool_model = bind_sales_tools(provider)
    graph = StateGraph(SalesAgentState)
    graph.add_node("decide", partial(decide, model=tool_model))
    graph.add_node("tools", execute_tools)
    graph.add_node("limit", end_at_limit)
    graph.add_edge(START, "decide")
    graph.add_conditional_edges("decide", _after_decision)
    graph.add_conditional_edges("tools", _after_tools)
    graph.add_edge("limit", END)
    return graph.compile()


def run_sales_agent(
    question: str,
    *,
    model: BaseChatModel | None = None,
    history: Sequence[AnyMessage] = (),
    log_path: Path | None = None,
) -> SalesAgentState:
    """Run one conversation turn and return the answer, evidence, and decision trace."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("The sales question must be a non-empty string.")

    state: SalesAgentState = {
        "question": question.strip(),
        "messages": [SystemMessage(content=SALES_ASSISTANT_PROMPT + AGENT_WORKFLOW_PROMPT),
                     *history, HumanMessage(content=question.strip())],
        "tool_results": [], "errors": [], "trace": [], "iterations": 0, "status": "running", "answer": "",
    }
    result = build_sales_agent(model).invoke(state)
    if log_path is not None:
        append_trace(log_path, result["trace"])
    return result
