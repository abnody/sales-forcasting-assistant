"""RAG tool tests: rag.retrieve.search_sales_documents.

Tests marked "real" query the persisted ChromaDB in artifacts/chroma_db with the
all-MiniLM-L6-v2 embedding model (downloaded once, then cached locally).
Failure scenarios replace ChromaDB with mocks.
"""

import json
from unittest.mock import MagicMock, patch

import pytest

from agent.tools import run_tool
from conftest import POLICY_QUESTION
from rag import retrieve
from rag.retrieve import search_sales_documents

PASSAGE_KEYS = {"content", "source", "page", "distance"}


@pytest.fixture(scope="module")
def policy_search():
    return search_sales_documents(POLICY_QUESTION, top_k=3)


def test_relevant_document_is_found(policy_search, record_property):
    """RAG-01 | Real search: "What should a monthly sales report include?" | status=success; top passage from sales_policy.txt mentions actual sales, forecasted sales and performance differences"""
    assert policy_search["status"] == "success", policy_search
    assert policy_search["error"] is None
    top = policy_search["result"][0]
    assert top["source"] == "sales_policy.txt"
    assert top["page"] == 1
    text = top["content"].lower()
    for phrase in ("actual sales", "forecasted sales", "performance differences"):
        assert phrase in text
    record_property("actual", f"{top['source']} p.{top['page']}, distance={top['distance']:.3f}")


def test_result_structure_and_source_metadata(policy_search, record_property):
    """RAG-02 | Structure of a real search result | Every passage has content, source, page and numeric distance; JSON-serializable; at most top_k passages"""
    passages = policy_search["result"]
    assert 1 <= len(passages) <= 3
    for passage in passages:
        assert set(passage) == PASSAGE_KEYS
        assert passage["content"].strip()
        assert isinstance(passage["distance"], float)
    json.dumps(policy_search, allow_nan=False)
    record_property("actual", f"{len(passages)} passage(s), keys={sorted(passages[0])}")


def test_synthetic_label_is_retrievable(policy_search, record_property):
    """RAG-03 | Retrieved policy keeps its "synthetic data" label | Passage text contains 'SYNTHETIC DATA - FOR TESTING ONLY'"""
    assert "SYNTHETIC DATA - FOR TESTING ONLY" in policy_search["result"][0]["content"]
    record_property("actual", "label present in retrieved passage")


def test_unrelated_query_scores_lower(policy_search, record_property):
    """RAG-04 | Real search with an unrelated question ("weather forecast for Paris") | Still returns a well-formed result, but with a larger distance than the relevant question (no relevance threshold exists)"""
    unrelated = search_sales_documents("What is the weather forecast for Paris tomorrow?", top_k=1)
    assert unrelated["status"] == "success"
    assert unrelated["result"][0]["distance"] > policy_search["result"][0]["distance"]
    record_property(
        "actual",
        f"unrelated distance={unrelated['result'][0]['distance']:.3f} > "
        f"relevant distance={policy_search['result'][0]['distance']:.3f}",
    )


@pytest.mark.parametrize("query", ["", "   ", None, 42])
def test_empty_or_invalid_query(record_property, query):
    """RAG-05 | Empty, blank or non-string query | status=error 'Query must be a non-empty string.'; ChromaDB not opened"""
    with patch.object(retrieve.chromadb, "PersistentClient") as client:
        response = search_sales_documents(query)
    client.assert_not_called()
    assert response == {"status": "error", "result": [], "error": "Query must be a non-empty string."}
    record_property("actual", f"query={query!r} -> error")


@pytest.mark.parametrize("top_k", [0, -1, True, "3", 2.5])
def test_invalid_top_k(record_property, top_k):
    """RAG-06 | top_k that is not a positive integer | status=error 'top_k must be a positive integer.'"""
    response = search_sales_documents(POLICY_QUESTION, top_k=top_k)
    assert response["status"] == "error"
    assert response["error"] == "top_k must be a positive integer."
    record_property("actual", f"top_k={top_k!r} -> error")


def _mock_collection(count=1, documents=None, metadatas=None, distances=None):
    collection = MagicMock()
    collection.count.return_value = count
    collection.query.return_value = {
        "documents": [documents or []], "metadatas": [metadatas or []], "distances": [distances or []]
    }
    client = MagicMock()
    client.get_collection.return_value = collection
    return client, collection


def test_empty_collection_returns_no_results(record_property):
    """RAG-07 | Vector collection exists but holds no documents | status=no_results, empty result; agent layer maps it to success with []"""
    client, collection = _mock_collection(count=0)
    with patch.object(retrieve.chromadb, "PersistentClient", return_value=client), \
         patch.object(retrieve, "get_embedding_function"):
        response = search_sales_documents(POLICY_QUESTION)
        through_agent = run_tool("search_sales_documents", {"query": POLICY_QUESTION})
    collection.query.assert_not_called()
    assert response == {"status": "no_results", "result": [], "error": None}
    assert through_agent == {"status": "success", "result": [], "error": None}
    record_property("actual", "no_results -> agent sees success with []")


def test_query_without_matches_returns_no_results(record_property):
    """RAG-08 | ChromaDB query returns no documents | status=no_results"""
    client, _ = _mock_collection(count=3)
    with patch.object(retrieve.chromadb, "PersistentClient", return_value=client), \
         patch.object(retrieve, "get_embedding_function"):
        response = search_sales_documents(POLICY_QUESTION, top_k=10)
    assert response["status"] == "no_results"
    _, kwargs = client.get_collection.return_value.query.call_args
    assert kwargs["n_results"] == 3  # top_k capped at the collection size
    record_property("actual", "no_results; n_results capped to collection size 3")


def test_missing_metadata_defaults_to_unknown(record_property):
    """RAG-09 | Stored chunk without source/page metadata | Passage returned with source='Unknown' and page='Unknown'"""
    client, _ = _mock_collection(count=1, documents=["text"], metadatas=[None], distances=[0.4])
    with patch.object(retrieve.chromadb, "PersistentClient", return_value=client), \
         patch.object(retrieve, "get_embedding_function"):
        response = search_sales_documents("anything")
    assert response["result"] == [{"content": "text", "source": "Unknown", "page": "Unknown", "distance": 0.4}]
    record_property("actual", "source/page = Unknown")


@pytest.mark.parametrize(
    "failure",
    [
        {"PersistentClient": RuntimeError("database file is locked")},
        {"get_collection": ValueError("Collection sales_documents does not exist.")},
        {"query": RuntimeError("embedding model unavailable")},
    ],
    ids=["client", "collection", "query"],
)
def test_vector_database_unavailable(record_property, failure):
    """RAG-10 | Vector database unavailable (client, collection or query fails) | status=error with result=[]; agent layer returns TOOL_ERROR without internal details"""
    client, collection = _mock_collection(count=1)
    (stage, error), = failure.items()
    factory = MagicMock(return_value=client)
    if stage == "PersistentClient":
        factory.side_effect = error
    elif stage == "get_collection":
        client.get_collection.side_effect = error
    else:
        collection.query.side_effect = error
    with patch.object(retrieve.chromadb, "PersistentClient", factory), \
         patch.object(retrieve, "get_embedding_function"):
        response = search_sales_documents(POLICY_QUESTION)
        through_agent = run_tool("search_sales_documents", {"query": POLICY_QUESTION})
    assert response["status"] == "error"
    assert response["result"] == []
    assert str(error) in response["error"]
    assert through_agent["error"]["code"] == "TOOL_ERROR"
    assert str(error) not in through_agent["error"]["message"]
    record_property("actual", f"{stage} failure -> error; agent sees TOOL_ERROR")


def test_tool_layer_success(record_property):
    """RAG-11 | Real search through the agent tool layer | {status: success, result: [passages with source/page], error: null}"""
    output = run_tool("search_sales_documents", {"query": POLICY_QUESTION, "top_k": 2})
    assert output["status"] == "success"
    assert output["result"][0]["source"] == "sales_policy.txt"
    record_property("actual", f"{len(output['result'])} passage(s) from {output['result'][0]['source']}")


@pytest.mark.parametrize("arguments", [{}, {"query": ""}, {"query": "ok", "top_k": 0}, {"query": "ok", "extra": 1}])
def test_tool_layer_rejects_invalid_arguments(record_property, arguments):
    """RAG-12 | Invalid search arguments from the LLM (missing/empty query, top_k=0, unknown field) | INVALID_INPUT error"""
    output = run_tool("search_sales_documents", arguments)
    assert output["status"] == "error"
    assert output["error"]["code"] == "INVALID_INPUT"
    record_property("actual", f"{arguments} -> INVALID_INPUT")
