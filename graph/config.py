import os
from pathlib import Path

from dotenv import dotenv_values


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"


def connection_settings():
    names = ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE")
    # Shell settings override .env, and password characters are interpreted literally.
    file_values = dotenv_values(ENV_FILE, interpolate=False)
    values = {name: os.environ.get(name, file_values.get(name) or "") for name in names}
    missing = [name for name, value in values.items() if not value.strip()]
    if missing:
        raise ValueError(f"Set these values in .env or in the environment: {', '.join(missing)}")

    database = values["NEO4J_DATABASE"].strip()
    if database.lower() == "system":
        raise ValueError("NEO4J_DATABASE must name the sales database.")

    return values["NEO4J_URI"].strip(), (
        values["NEO4J_USERNAME"].strip(),
        values["NEO4J_PASSWORD"],
    ), database
