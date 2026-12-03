"""TriTerminal Flet entry point."""

import logging
import flet as ft
from application import main

LOG_LEVEL = logging.INFO
logging.basicConfig(format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("app").setLevel(LOG_LEVEL)

ft.run(main)
