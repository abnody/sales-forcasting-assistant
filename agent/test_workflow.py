import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent.state import MAX_ITERATIONS
from agent.workflow import run_sales_agent


def tool_choice(name, arguments, number):
    return AIMessage(content="", tool_calls=[{"name": name, "args": arguments, "id": f"call-{number}"}])


def scripted_model(*decisions):
    model = Mock()
    model.bind_tools.return_value.invoke.side_effect = decisions
    return model


POLICY = {"content": "Include actual and forecasted sales.", "source": "sales_policy.txt", "page": 1}


class SalesWorkflowTests(unittest.TestCase):
    def test_uses_multiple_tools_and_stops_when_model_answers(self):
        model = scripted_model(
            tool_choice("search_sales_documents", {"query": "Monthly reporting policy"}, 1),
            tool_choice("query_business_graph", {"product_id": "P0001"}, 2),
            AIMessage(content="Include actual and forecasted sales (sales_policy.txt, page 1). S001 sold P0001."),
        )
        outputs = [
            {"status": "success", "result": [POLICY], "error": None},
            {"status": "success", "result": {"product_id": "P0001", "stores": [
                {"store_id": "S001", "total_units_sold": 10}
            ]}, "error": None},
        ]
        with patch("agent.nodes.run_tool", side_effect=outputs) as call_tool:
            state = run_sales_agent("What should I report, and which stores sold P0001?", model=model)

        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["iterations"], 3)
        self.assertEqual(call_tool.call_count, 2)
        self.assertEqual([item["action"] for item in state["trace"]], ["call_tools", "call_tools", "respond"])
        messages = model.bind_tools.return_value.invoke.call_args.args[0]
        self.assertEqual([m.tool_call_id for m in messages if isinstance(m, ToolMessage)], ["call-1", "call-2"])
        self.assertEqual([json.loads(m.content) for m in messages if isinstance(m, ToolMessage)], outputs)
        self.assertIn("sales_policy.txt, page 1", state["answer"])

    def test_clarification_stops_early_without_using_a_tool(self):
        model = scripted_model(AIMessage(content="Which product and date should I use?"))
        history = [HumanMessage(content="Use store S001.")]
        with patch("agent.nodes.run_tool") as call_tool:
            state = run_sales_agent("Forecast sales.", model=model, history=history)
        call_tool.assert_not_called()
        self.assertEqual(state["iterations"], 1)
        self.assertEqual(state["answer"], "Which product and date should I use?")
        self.assertIn("Use store S001.", [message.content for message in state["messages"]])

    def test_invalid_tool_arguments_return_an_error_to_the_model(self):
        model = scripted_model(
            tool_choice("query_business_graph", {"product_id": 123}, 1),
            AIMessage(content="Please provide the product ID as text."),
        )
        state = run_sales_agent("Which stores sold item 123?", model=model)
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["iterations"], 2)
        self.assertEqual(state["errors"][0]["code"], "INVALID_INPUT")
        messages = model.bind_tools.return_value.invoke.call_args.args[0]
        self.assertEqual(messages[-1].status, "error")

    def test_fifth_decision_keeps_findings_and_logs_unresolved_work(self):
        model = scripted_model(
            tool_choice("search_sales_documents", {"query": "Reporting"}, 1),
            *(tool_choice("query_business_graph", {"product_id": "P9999"}, step)
              for step in range(2, MAX_ITERATIONS + 1)),
        )
        question = "What should I report, and which stores sold P9999?"
        failure = {"status": "error", "result": None, "error": {
            "code": "UNKNOWN_PRODUCT", "message": "No product found for ID P9999."
        }}
        responses = [{"status": "success", "result": [POLICY], "error": None}] + [failure] * (MAX_ITERATIONS - 1)
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "trace.jsonl"
            with patch("agent.nodes.run_tool", side_effect=responses):
                state = run_sales_agent(question, model=model, log_path=log)
            rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

        self.assertEqual(model.bind_tools.return_value.invoke.call_count, MAX_ITERATIONS)
        self.assertEqual(state["status"], "iteration_limit")
        self.assertIn("sales_policy.txt, page 1", state["answer"])
        self.assertIn("UNKNOWN_PRODUCT", state["answer"])
        self.assertIn(question, state["answer"])
        self.assertEqual([row["iteration"] for row in rows], list(range(1, MAX_ITERATIONS + 1)))
        self.assertEqual(rows[-1]["reason"], "iteration_limit")
        self.assertEqual(rows[-1]["calls"][0]["output"], failure)

    def test_model_failure_keeps_prior_evidence_and_hides_exception_details(self):
        model = scripted_model(
            tool_choice("search_sales_documents", {"query": "Reporting"}, 1),
            RuntimeError("private provider error detail"),
        )
        with patch("agent.nodes.run_tool", return_value={"status": "success", "result": [POLICY], "error": None}):
            state = run_sales_agent("What should I report?", model=model)
        self.assertEqual(state["status"], "model_error")
        self.assertEqual(state["iterations"], 2)
        self.assertIn("sales_policy.txt, page 1", state["answer"])
        self.assertNotIn("private provider error detail", str(state["errors"]))

    def test_trace_redacts_configured_credentials(self):
        password = "test-password-canary"
        key = "sk-test-abcdefghijklmnop"
        model = scripted_model(
            tool_choice("search_sales_documents", {"query": f"Query with {password} and {key}"}, 1),
            AIMessage(content="No findings."),
        )
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "trace.jsonl"
            with patch.dict(os.environ, {"NEO4J_PASSWORD": password}):
                with patch("agent.nodes.run_tool", return_value={"status": "success", "result": [], "error": None}):
                    run_sales_agent("Find a policy.", model=model, log_path=log)
            text = log.read_text(encoding="utf-8")
        self.assertNotIn(password, text)
        self.assertNotIn(key, text)
        self.assertIn("[redacted]", text)


if __name__ == "__main__":
    unittest.main()
