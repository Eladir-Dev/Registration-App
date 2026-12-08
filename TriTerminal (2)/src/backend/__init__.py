"""Backend domain modules for TriTerminal.

Set the REST API base before importing modules that read it at import time.
"""

import os

API_BASE_URL = "https://reg-app-backend.onrender.com"
os.environ.setdefault("API_BASE_URL", API_BASE_URL)
