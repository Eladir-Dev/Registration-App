"""Backend domain modules for TriTerminal.

Set the REST API base before importing modules that read it at import time.
"""

import os
from pathlib import Path


def _load_api_base_url():
    if os.getenv("API_BASE_URL"):
        return

    for directory in Path(__file__).resolve().parents:
        env_file = directory / ".env"
        if env_file.is_file():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and line.startswith("API_BASE_URL="):
                    os.environ["API_BASE_URL"] = line.split("=", 1)[1].strip().strip("\"'")
                    return


_load_api_base_url()
API_BASE_URL = os.getenv("API_BASE_URL")

if not API_BASE_URL:
    raise RuntimeError("API_BASE_URL is not set in the .env file or environment.")

os.environ.setdefault("API_BASE_URL", API_BASE_URL)
