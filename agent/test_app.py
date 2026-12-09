import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class ChatAppTests(unittest.TestCase):
    def test_shows_citations_and_retains_history(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        result = {
            "answer": "Include actual sales.",
            "status": "completed",
            "tool_results": [{
                "tool": "search_sales_documents",
                "output": {"status": "success", "result": [{
                    "source": "sales_policy.txt", "page": 1, "content": "Include actual sales."
                }]},
            }],
        }
        with patch("agent.workflow.run_sales_agent", return_value=result) as run:
            app = AppTest.from_file(str(app_path)).run()
            app.chat_input[0].set_value("What goes in the report?").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.expander[0].label, "sales_policy.txt · Page 1")
            app.chat_input[0].set_value("What else?").run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.chat_message), 4)
            self.assertEqual(len(run.call_args.kwargs["history"]), 2)
            app.button(key="new_chat").click().run()
            self.assertFalse(app.chat_message)
            self.assertEqual(len(app.button), 4)

    def test_starter_submits_a_policy_question(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        result = {"answer": "The model stopped.", "status": "model_error", "tool_results": []}
        with patch("agent.workflow.run_sales_agent", return_value=result) as run:
            app = AppTest.from_file(str(app_path)).run()
            self.assertEqual(app.button(key="new_chat").label, "New chat")
            app.button[2].click().run()
            self.assertFalse(app.exception)
            self.assertIn("monthly sales report", run.call_args.args[0])
            self.assertTrue(app.warning)
