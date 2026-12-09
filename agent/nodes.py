import json
import re

from langchain_core.messages import ToolMessage
from langchain_core.runnables import Runnable

from .state import MAX_ITERATIONS, SalesAgentState, ToolExecution
from .tools import run_tool


def decide(state: SalesAgentState, model: Runnable) -> dict:
    iteration = state["iterations"] + 1
    try:
        decision = model.invoke(state["messages"])
    except Exception as error:
        return model_failure(state, iteration, type(error).__name__)

    if decision.invalid_tool_calls or any(not call.get("id") for call in decision.tool_calls):
        return model_failure(state, iteration, "INVALID_TOOL_CALL")
    if decision.tool_calls:
        return {"iterations": iteration, "messages": [decision]}
    if not decision.text.strip():
        return model_failure(state, iteration, "EMPTY_MODEL_RESPONSE")

    return {
        "iterations": iteration,
        "messages": [decision],
        "status": "completed",
        "answer": decision.text,
        "trace": [{"iteration": iteration, "action": "respond", "reason": "model_response", "calls": []}],
    }


def execute_tools(state: SalesAgentState) -> dict:
    decision = state["messages"][-1]
    calls: list[ToolExecution] = []
    messages = []
    errors = []
    for call in decision.tool_calls:
        name, arguments = call["name"], call["args"]
        output = run_tool(name, arguments)
        execution: ToolExecution = {"call_id": call["id"], "tool": name, "arguments": arguments, "output": output}
        calls.append(execution)
        if output["status"] == "error":
            errors.append({"tool": name, **output["error"]})
        messages.append(ToolMessage(
            content=json.dumps(output, ensure_ascii=False), name=name, tool_call_id=call["id"],
            status="error" if output["status"] == "error" else "success",
        ))

    return {
        "messages": messages,
        "tool_results": calls,
        "errors": errors,
        "trace": [{
            "iteration": state["iterations"], "action": "call_tools", "calls": calls,
            "reason": "iteration_limit" if state["iterations"] >= MAX_ITERATIONS else "return_to_model",
        }],
    }


def model_failure(state: SalesAgentState, iteration: int, code: str) -> dict:
    return {
        "iterations": iteration,
        "status": "model_error",
        "answer": partial_answer(state, "model_error"),
        "errors": [{"code": code, "message": "The model could not complete this decision."}],
        "trace": [{"iteration": iteration, "action": "model_error", "reason": code, "calls": []}],
    }


def end_at_limit(state: SalesAgentState) -> dict:
    return {"status": "iteration_limit", "answer": partial_answer(state, "iteration_limit")}


def partial_answer(state: SalesAgentState, reason: str) -> str:
    arabic = bool(re.search(r"[\u0600-\u06ff]", state["question"]))
    if reason == "iteration_limit":
        notice = (
            f"وصلت لحد {MAX_ITERATIONS} قرارات قبل ما أكمّل الطلب."
            if arabic else f"I reached the {MAX_ITERATIONS}-decision limit before completing the request."
        )
    else:
        notice = "الموديل توقف قبل ما يكمّل الطلب." if arabic else "The model stopped before completing the request."

    findings = []
    pending = []
    for execution in state["tool_results"]:
        if execution["output"]["status"] != "success":
            code = execution["output"]["error"]["code"]
            pending.append(f"{execution['tool']} ({code})")
            continue
        result = execution["output"]["result"]
        if execution["tool"] == "predict_sales":
            label = "توقع المبيعات" if arabic else "Sales estimate"
            units = "وحدة" if arabic else "units"
            findings.append(
                f"{label} · {result['store_id']} / {result['product_id']} · "
                f"{result['date']} · {result['predicted_units_sold']} {units}"
            )
        elif execution["tool"] == "search_sales_documents" and result:
            passage = result[0]
            page = "صفحة" if arabic else "page"
            findings.append(f"{passage['content']} ({passage['source']}, {page} {passage['page']})")
        elif execution["tool"] == "search_sales_documents":
            pending.append("البحث ما رجّعش مقطع داعم" if arabic else "The document search returned no supporting passage")
        elif execution["tool"] == "query_business_graph" and "rows" in result:
            rows = "; ".join(", ".join(f"{key}={value}" for key, value in row.items()) for row in result["rows"])
            if rows:
                label = "نتائج قاعدة المعرفة" if arabic else "Knowledge graph results"
                findings.append(f"{label} · {result['query_type']} · {rows}")
        elif execution["tool"] == "query_business_graph":
            stores = ", ".join(f"{row['store_id']} ({row['total_units_sold']})" for row in result["stores"])
            if stores:
                label = "الفروع وإجمالي الوحدات المباعة" if arabic else "Stores and total units sold"
                findings.append(f"{label} · {result['product_id']} · {stores}")

    header = "النتائج اللي اتأكدت منها" if arabic else "Verified findings"
    unresolved = (
        "لسه ما اتأكدناش من اكتمال الإجابة على الطلب" if arabic else "Completeness remains unresolved for the request"
    )
    unresolved = f"{unresolved}\n> {state['question']}"
    if pending:
        open_tools = "الأخطاء أو النتائج الناقصة أثناء التشغيل" if arabic else "Tool errors or empty results during the run"
        unresolved += f"\n\n{open_tools}\n- " + "\n- ".join(dict.fromkeys(pending))
    if not findings:
        empty = "مفيش نتيجة مؤكدة لحد دلوقتي." if arabic else "No tool findings were confirmed."
        return f"{notice}\n\n{empty}\n\n{unresolved}"
    evidence = "\n".join(f"- {finding}" for finding in dict.fromkeys(findings))
    return f"{notice}\n\n{header}\n{evidence}\n\n{unresolved}"
