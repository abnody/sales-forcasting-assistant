"""pytest plugin that records every test outcome for reports/test_results.md.

Each M7 test has a docstring of the form
    "<TEST-ID> | <scenario> | <expected result>"
and may record what it actually observed with ``record_property("actual", ...)``.
The hooks below store that, together with the real pytest outcome, in
reports/test_results.json; tests/build_report.py turns it into Markdown.
Skips whose reason starts with "BLOCKED" are reported as BLOCKED, other skips as NOT EXECUTED.
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RESULTS_FILE = ROOT / "reports" / "test_results.json"
_results: list[dict] = []

COMPONENTS = {
    "test_ml.py": "ML",
    "test_rag.py": "RAG",
    "test_graph.py": "Graph (mocked unit)",
    "test_graph_neo4j.py": "Graph (live Neo4j)",
    "test_agent.py": "Agent",
    "test_app.py": "Streamlit UI",
    "agent/test_app.py": "Streamlit UI (existing team test)",
    "agent/test_llm.py": "LLM (existing M5 test)",
    "agent/test_workflow.py": "LangGraph (existing M6 test)",
}


def _component(item):
    path = Path(str(item.fspath)).resolve().relative_to(ROOT).as_posix()
    return COMPONENTS.get(path) or COMPONENTS.get(Path(path).name, "Other")


def _describe(item):
    doc = (getattr(item, "obj", None).__doc__ or "").strip() if getattr(item, "obj", None) else ""
    parts = [part.strip() for part in " ".join(doc.split()).split("|")]
    if len(parts) >= 3 and parts[0]:
        return parts[0], parts[1], parts[2]
    readable = item.name.removeprefix("test_").replace("_", " ")
    return "", readable, "Assertions in the test pass"


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" or (report.when == "setup" and not report.passed):
        test_id, scenario, expected = _describe(item)
        properties = dict(item.user_properties)
        if report.passed:
            status, actual = "PASSED", properties.get("actual", "Matched the expected result")
        elif report.skipped:
            reason = report.longrepr[2] if isinstance(report.longrepr, tuple) else str(report.longrepr)
            reason = reason.removeprefix("Skipped: ")
            status = "BLOCKED" if reason.startswith("BLOCKED") else "NOT EXECUTED"
            actual = reason
        else:
            status = "FAILED"
            message = getattr(report.longrepr, "reprcrash", None)
            actual = message.message if message else str(report.longrepr)[:300]
            actual = " ".join(actual.split())[:300]
        _results.append({
            "nodeid": item.nodeid,
            "file": Path(str(item.fspath)).name,
            "component": _component(item),
            "test_id": test_id,
            "scenario": scenario,
            "expected": expected,
            "actual": actual,
            "status": status,
            "duration_s": round(report.duration, 2),
        })


def pytest_sessionfinish(session, exitstatus):
    if not _results or os.environ.get("QA_NO_RESULTS_FILE") == "1":
        return
    RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "live_llm_enabled": os.environ.get("RUN_LIVE_LLM") == "1",
        "pytest_exit_status": int(exitstatus),
        "results": _results,
    }
    RESULTS_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
