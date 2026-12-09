import json
import os
from pathlib import Path
import re
from uuid import uuid4

from dotenv import dotenv_values

from .state import DecisionTrace


ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
CREDENTIAL_FIELDS = {"api_key", "openai_api_key", "neo4j_password", "password", "secret", "token", "authorization"}
OPENAI_KEY_PATTERN = re.compile(r"\bsk-[A-Za-z0-9_-]{12,}")


def _redact(value, secrets: list[str]):
    if isinstance(value, dict):
        return {
            key: "[redacted]" if key.lower() in CREDENTIAL_FIELDS else _redact(item, secrets)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item, secrets) for item in value]
    if isinstance(value, str):
        for secret in secrets:
            value = value.replace(secret, "[redacted]")
        return OPENAI_KEY_PATTERN.sub("[redacted]", value)
    return value


def append_trace(path: Path, trace: list[DecisionTrace]) -> None:
    local = dotenv_values(ENV_FILE, interpolate=False)
    credentials = (local.get("OPENAI_API_KEY"), os.environ.get("OPENAI_API_KEY"),
                   local.get("NEO4J_PASSWORD"), os.environ.get("NEO4J_PASSWORD"))
    secrets = sorted({value for value in credentials if value}, key=len, reverse=True)
    run_id = uuid4().hex
    rows = [{"run_id": run_id, **_redact(entry, secrets)} for entry in trace]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as log:
        log.write("".join(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in rows))
