import json

from langchain_core.tools import StructuredTool
from pydantic import ValidationError

from graph import query_business_graph
from ml import predict_sales
from rag.retrieve import search_sales_documents

from .schemas import (
    PredictSalesInput,
    QueryBusinessGraphInput,
    SearchSalesDocumentsInput,
    ToolError,
    ToolFailure,
    ToolSuccess,
)


SALES_TOOLS = (
    StructuredTool.from_function(
        func=predict_sales,
        args_schema=PredictSalesInput,
        description=(
            "Estimate daily units sold for one product at one store. "
            "Use when all required forecast inputs are available."
        ),
    ),
    StructuredTool.from_function(
        func=search_sales_documents,
        args_schema=SearchSalesDocumentsInput,
        description="Find passages about sales guidelines or policies with their source and page.",
    ),
    StructuredTool.from_function(
        func=query_business_graph,
        args_schema=QueryBusinessGraphInput,
        description=(
            "Query historical store/product relationships in the sales knowledge graph: stores that "
            "sold a product, products a store sold, regions and categories recorded for a store or "
            "product, and holiday-promotion participation of stores and products."
        ),
    ),
)

_TOOLS_BY_NAME = {tool.name: tool for tool in SALES_TOOLS}
_FORECAST_INPUT_ERRORS = {
    "Unknown store ID": "UNKNOWN_STORE",
    "Unknown product ID": "UNKNOWN_PRODUCT",
    "Invalid store-product combination": "INVALID_INPUT",
    "Invalid seasonality": "INVALID_INPUT",
}


def _failure(code: str, message: str) -> dict:
    return ToolFailure(error=ToolError(code=code, message=message)).model_dump()


def _normalize_result(tool_name: str, response: dict) -> ToolSuccess | ToolFailure:
    status = response.get("status")
    if status == "success":
        if tool_name == "predict_sales":
            return ToolSuccess(result={key: value for key, value in response.items() if key != "status"})
        return ToolSuccess(result=response["result"])

    if tool_name == "search_sales_documents" and status == "no_results":
        return ToolSuccess(result=[])

    if status != "error":
        raise ValueError("Unexpected tool status")

    if tool_name == "query_business_graph":
        return ToolFailure(error=ToolError.model_validate(response["error"]))

    message = response.get("message")
    if tool_name == "predict_sales" and message in _FORECAST_INPUT_ERRORS:
        return ToolFailure(error=ToolError(code=_FORECAST_INPUT_ERRORS[message], message=message))

    return ToolFailure(error=ToolError(code="TOOL_ERROR", message=f"{tool_name} could not complete the request."))


def run_tool(name: str, arguments: dict) -> dict:
    """Validate and run a registered tool, returning the common JSON response."""
    tool = _TOOLS_BY_NAME.get(name)
    if tool is None:
        return _failure("UNKNOWN_TOOL", "The requested tool is not registered.")
    if not isinstance(arguments, dict):
        return _failure("INVALID_INPUT", "Tool arguments must be a JSON object.")

    try:
        response = tool.invoke(arguments)
    except ValidationError as exc:
        details = exc.errors(include_url=False, include_context=False, include_input=False)
        message = ", ".join(
            f"{'.'.join(map(str, error['loc']))} ({error['msg']})" for error in details
        )
        return _failure("INVALID_INPUT", message)
    except Exception:
        return _failure("TOOL_ERROR", f"{name} could not complete the request.")

    try:
        payload = _normalize_result(name, response).model_dump()
        json.dumps(payload, allow_nan=False)
    except (AttributeError, KeyError, TypeError, ValueError):
        return _failure("INVALID_TOOL_RESPONSE", f"{name} returned an invalid result.")
    return payload
