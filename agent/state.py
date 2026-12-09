from operator import add
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


MAX_ITERATIONS = 5


class ToolExecution(TypedDict):
    call_id: str
    tool: str
    arguments: dict
    output: dict


class DecisionTrace(TypedDict):
    iteration: int
    action: Literal["call_tools", "respond", "model_error"]
    reason: str
    calls: list[ToolExecution]


class SalesAgentState(TypedDict):
    question: str
    messages: Annotated[list[AnyMessage], add_messages]
    tool_results: Annotated[list[ToolExecution], add]
    errors: Annotated[list[dict], add]
    trace: Annotated[list[DecisionTrace], add]
    iterations: int
    status: Literal["running", "completed", "iteration_limit", "model_error"]
    answer: str
