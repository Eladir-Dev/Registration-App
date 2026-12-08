"""TriTerminal Flet entry point."""

import logging
import flet as ft

# Initialize API_BASE_URL before any domain module reads it at import time.
from backend import API_BASE_URL  # noqa: F401
from application import main as render_application
from auth_service import LocalAuthService

LOG_LEVEL = logging.INFO
logging.basicConfig(format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("app").setLevel(LOG_LEVEL)

async def main(page: ft.Page):
    """Start local development authentication before rendering the existing UI."""
    preferences = ft.SharedPreferences()
    auth_service = LocalAuthService(preferences)
    await auth_service.initialize()
    render_application(page, auth_service)


ft.run(main)
