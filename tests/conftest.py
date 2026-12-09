"""Shared fixtures and result recording for the M7 QA suite.

Result recording for the test report lives in tests/qa_report_plugin.py
(loaded for every test, including the existing agent/ tests, via pytest.ini).
"""

import os
import socket
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from langchain_core.messages import AIMessage

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))



# --------------------------------------------------------------------------- data

VALID_FORECAST = {
    "date": "2024-02-01",
    "store_id": "S001",
    "product_id": "P0001",
    "seasonality": "Winter",
    "inventory_level": 300.0,
    "price": 50.0,
    "discount": 10.0,
    "competitor_pricing": 55.0,
    "holiday_promotion": 1,
}

POLICY_QUESTION = "What should a monthly sales report include?"


@pytest.fixture
def forecast_inputs():
    return dict(VALID_FORECAST)


# ----------------------------------------------------------------- agent helpers

def tool_call(name, arguments, number=1):
    """An AIMessage in which the model selects one tool."""
    return AIMessage(content="", tool_calls=[{"name": name, "args": arguments, "id": f"call-{number}"}])


def scripted_model(*decisions):
    """A stand-in chat model whose bound-tools runnable returns the given decisions in order.

    An Exception instance in ``decisions`` is raised instead of returned (LLM/API failure).
    """
    model = MagicMock()
    model.bind_tools.return_value.invoke.side_effect = decisions
    return model


def fake_neo4j_driver(record_data=None, *, missing=False, error=None):
    """Patchable replacement for ``GraphDatabase.driver`` that never opens a socket."""
    record = None if missing else MagicMock(data=MagicMock(return_value=record_data))
    session = MagicMock()
    session.run.return_value.single.return_value = record
    if error is not None:
        session.run.side_effect = error
    session.__enter__.return_value = session
    driver = MagicMock()
    driver.session.return_value = session
    driver.__enter__.return_value = driver
    factory = MagicMock(return_value=driver)
    factory.session = session  # exposed so tests can inspect the Cypher call
    return factory


FAKE_NEO4J_SETTINGS = ("bolt://neo4j.invalid:7687", ("neo4j", "unit-test-password"), "sales")


# ------------------------------------------------------------- service probes

def port_open(host: str, port: int, timeout: float = 1.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def neo4j_blocker():
    """Return a 'BLOCKED: ...' reason when the configured Neo4j cannot be used, else None."""
    from urllib.parse import urlparse
    from graph import config as graph_config
    try:
        uri, _, _ = graph_config.connection_settings()
    except ValueError as error:
        return f"BLOCKED: Neo4j is not configured ({error})"
    parsed = urlparse(uri)
    if not port_open(parsed.hostname or "localhost", parsed.port or 7687):
        return f"BLOCKED: Neo4j is not reachable at {parsed.hostname}:{parsed.port or 7687}"
    return None


def ollama_available() -> bool:
    return port_open("127.0.0.1", 11434)


def live_llm_enabled() -> bool:
    return os.environ.get("RUN_LIVE_LLM") == "1"
