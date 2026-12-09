"""Build reports/test_results.md from reports/test_results.json (written by tests/conftest.py).

Usage (from the project root, after running pytest):
    python tests/build_report.py
"""

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "reports" / "test_results.json"
TARGET = ROOT / "reports" / "test_results.md"
ORDER = ["ML", "RAG", "Graph (mocked unit)", "Graph (live Neo4j)", "Agent", "Streamlit UI", "Streamlit UI (existing team test)",
         "LLM (existing M5 test)", "LangGraph (existing M6 test)"]
PREFIXES = {"Streamlit UI (existing team test)": "EX-UI", "LLM (existing M5 test)": "EX-LLM",
            "LangGraph (existing M6 test)": "EX-WF"}
STATUSES = ["PASSED", "FAILED", "NOT EXECUTED", "BLOCKED"]


def cell(text) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def main() -> None:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    results = data["results"]
    counts = Counter(row["status"] for row in results)

    # Give un-numbered tests (the team's existing unittest classes) stable IDs.
    numbered = Counter()
    for row in results:
        if not row["test_id"]:
            prefix = PREFIXES.get(row["component"], "EX")
            numbered[prefix] += 1
            row["test_id"] = f"{prefix}-{numbered[prefix]:02d}"

    lines = [
        "# Test Results — Sales Forecasting Assistant",
        "",
        f"Generated automatically from an actual pytest run on {data['generated_at']} "
        f"(Python {data['python']}, live LLM tests {'enabled' if data['live_llm_enabled'] else 'disabled'}, "
        f"pytest exit status {data['pytest_exit_status']}).",
        "The raw console output of the same run is in [`logs/pytest.log`](../logs/pytest.log).",
        "",
        "## Summary",
        "",
        "| Total | Passed | Failed | Skipped (not executed) | Blocked |",
        "|---:|---:|---:|---:|---:|",
        f"| {len(results)} | {counts['PASSED']} | {counts['FAILED']} | {counts['NOT EXECUTED']} | {counts['BLOCKED']} |",
        "",
        "Each pytest parametrized case counts as one test. **BLOCKED** means the test was written but could "
        "not run because an external service (Neo4j) is unavailable; it is *not* counted as passed.",
        "",
        "### By component",
        "",
        "| Component | Total | Passed | Failed | Skipped | Blocked |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for component in ORDER:
        rows = [row for row in results if row["component"] == component]
        if rows:
            c = Counter(row["status"] for row in rows)
            lines.append(f"| {component} | {len(rows)} | {c['PASSED']} | {c['FAILED']} | {c['NOT EXECUTED']} | {c['BLOCKED']} |")

    lines += ["", "## Detailed results", "",
              "| Test ID | Component | Test Scenario | Expected Result | Actual Result | Status |",
              "|---|---|---|---|---|---|"]
    for component in ORDER:
        for row in (r for r in results if r["component"] == component):
            case = row["nodeid"].split("[", 1)[1].rstrip("]") if "[" in row["nodeid"] else ""
            test_id = f"{row['test_id']} [{case}]" if case else row["test_id"]
            lines.append(
                f"| {cell(test_id)} | {cell(row['component'])} | {cell(row['scenario'])} | "
                f"{cell(row['expected'])} | {cell(row['actual'])} | **{row['status']}** |"
            )

    lines += ["", "## Pytest node IDs", "", "<details><summary>Show all node IDs with durations</summary>", "",
              "| Node ID | Status | Duration (s) |", "|---|---|---:|"]
    lines += [f"| `{row['nodeid']}` | {row['status']} | {row['duration_s']} |" for row in results]
    lines += ["", "</details>", ""]
    TARGET.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {TARGET.relative_to(ROOT)}: " + ", ".join(f"{s.lower()}={counts[s]}" for s in STATUSES))


if __name__ == "__main__":
    main()
