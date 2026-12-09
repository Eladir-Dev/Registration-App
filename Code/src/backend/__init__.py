"""Backend domain modules for TriTerminal.

Set the REST API base before importing modules that read it at import time.
"""

import os
from pathlib import Path


def _load_backend_environment():
    for directory in Path(__file__).resolve().parents:
        env_file = directory / ".env"
        if env_file.is_file():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                if key in {"API_BASE_URL", "USER_ENCRYPTION_KEY"} and not os.getenv(key):
                    os.environ[key] = value.strip().strip("\"'")


_load_backend_environment()
API_BASE_URL = os.getenv("API_BASE_URL")

if not API_BASE_URL:
    raise RuntimeError("API_BASE_URL is not set in the .env file or environment.")

os.environ.setdefault("API_BASE_URL", API_BASE_URL)
