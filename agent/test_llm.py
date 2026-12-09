import json
import unittest
from unittest.mock import Mock, patch

import httpx
from langchain_openai import ChatOpenAI

from agent import llm, tools


FORECAST_INPUTS = {
    "date": "2022-01-01",
    "store_id": "S001",
    "product_id": "P0001",
    "seasonality": "Autumn",
    "inventory_level": 231,
    "price": 33.5,
    "discount": 20,
    "competitor_pricing": 29.69,
    "holiday_promotion": 1,
}


def tool_call(name, arguments):
    return {
        "id": "fc_test",
        "type": "function_call",
        "call_id": "call_test",
        "name": name,
        "arguments": json.dumps(arguments),
        "status": "completed",
    }


def assistant_message(text):
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "status": "completed",
        "content": [{"type": "output_text", "text": text, "annotations": []}],
    }


class SalesAssistantTests(unittest.TestCase):
    def converse(self, question, replies, backends=None):
        requests = []

        def respond(request):
            index = len(requests)
            requests.append(json.loads(request.content))
            return httpx.Response(200, json={
                "id": f"resp_test_{index}",
                "object": "response",
                "created_at": 1700000000,
                "status": "completed",
                "model": llm.DEFAULT_MODEL,
                "output": [replies[index]],
                "error": None,
            })

        replacements = {
            name: tools._TOOLS_BY_NAME[name].model_copy(update={"func": backend})
            for name, backend in (backends or {}).items()
        }
        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            model = ChatOpenAI(
                api_key="offline-test", model=llm.DEFAULT_MODEL, use_responses_api=True, http_client=client
            )
            with patch.object(llm, "create_chat_model", return_value=model):
                with patch.dict(tools._TOOLS_BY_NAME, replacements):
                    answer = llm.ask_sales_assistant(question)

        self.assertEqual(len(requests), len(replies))
        self.assertEqual(
            {item["name"] for item in requests[0]["tools"]},
            {"predict_sales", "search_sales_documents", "query_business_graph"},
        )
        return answer, requests

    def tool_output(self, requests):
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[1]["tool_choice"], "none")
        output, = (item for item in requests[1]["input"] if item["type"] == "function_call_output")
        self.assertEqual(output["call_id"], "call_test")
        return json.loads(output["output"])

    def test_forecast_returns_saved_model_estimate(self):
        answer, requests = self.converse(
            "Forecast P0001 at S001 on 2022-01-01 in Autumn with inventory 231, price 33.5, "
            "discount 20%, competitor price 29.69 and a holiday promotion.",
            [tool_call("predict_sales", FORECAST_INPUTS), assistant_message("Here is your sales estimate.")],
        )
        result = self.tool_output(requests)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["result"]["product_id"], "P0001")
        self.assertGreaterEqual(result["result"]["predicted_units_sold"], 0)
        self.assertIn("estimate", answer)

    def test_document_search_preserves_citation(self):
        question = "What should a monthly sales report include?"
        passage = {"content": "Include actual and forecasted sales.", "source": "sales_policy.txt", "page": 1}
        search = Mock(return_value={"status": "success", "result": [passage], "error": None})
        answer, requests = self.converse(
            question,
            [tool_call("search_sales_documents", {"query": question}),
             assistant_message("Include actual and forecasted sales (sales_policy.txt, page 1).")],
            {"search_sales_documents": search},
        )
        search.assert_called_once_with(query=question, top_k=5)
        self.assertEqual(self.tool_output(requests), {"status": "success", "result": [passage], "error": None})
        self.assertIn("sales_policy.txt, page 1", answer)

    def test_graph_query_preserves_selling_stores(self):
        result = {"product_id": "P0001", "stores": [{"store_id": "S001", "total_units_sold": 10}]}
        graph = Mock(return_value={"status": "success", "result": result, "error": None})
        _, requests = self.converse(
            "Which stores sold P0001?",
            [tool_call("query_business_graph", {"product_id": "P0001"}), assistant_message("S001 sold P0001.")],
            {"query_business_graph": graph},
        )
        graph.assert_called_once_with(query_type="stores_for_product", product_id="P0001", store_id=None)
        self.assertEqual(self.tool_output(requests)["result"], result)

    def test_clarification_uses_no_tool(self):
        with patch.object(llm, "run_tool") as dispatch:
            answer, _ = self.converse("Forecast my sales.", [assistant_message("Which store, product, and date?")])
        dispatch.assert_not_called()
        self.assertEqual(answer, "Which store, product, and date?")

    def test_invalid_arguments_are_returned_without_dispatching_backend(self):
        forecast = Mock()
        _, requests = self.converse(
            "Forecast sales with an invalid date value.",
            [tool_call("predict_sales", {**FORECAST_INPUTS, "date": 1}), assistant_message("Please provide a date.")],
            {"predict_sales": forecast},
        )
        forecast.assert_not_called()
        outcome = self.tool_output(requests)
        self.assertEqual(outcome["status"], "error")
        self.assertEqual(outcome["error"]["code"], "INVALID_INPUT")
        self.assertIn("date", outcome["error"]["message"])

    def test_tool_failure_returns_controlled_error(self):
        graph = Mock(side_effect=RuntimeError("internal connection details"))
        _, requests = self.converse(
            "Which stores sold P0001?",
            [tool_call("query_business_graph", {"product_id": "P0001"}), assistant_message("The graph is unavailable.")],
            {"query_business_graph": graph},
        )
        graph.assert_called_once_with(query_type="stores_for_product", product_id="P0001", store_id=None)
        outcome = self.tool_output(requests)
        self.assertEqual(outcome["error"]["code"], "TOOL_ERROR")
        self.assertIsNone(outcome["result"])
        self.assertNotIn("internal connection details", outcome["error"]["message"])


if __name__ == "__main__":
    unittest.main()
