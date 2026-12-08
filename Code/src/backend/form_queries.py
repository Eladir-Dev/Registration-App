"""Read-only form summaries with privacy-safe decoding for the admin UI.

Live retrieval is intentionally gated in the controller until the Render API
validates administrator authorization. Raw registration fields never leave this
module's sanitizer and are never returned to a screen.
"""

import json
import logging

from backend import API_BASE_URL
from backend.http_client import request_json

logger = logging.getLogger("app.backend.form_queries")
MAX_JSON_DECODE_PASSES = 5


def decode_form_data(value, max_iterations=MAX_JSON_DECODE_PASSES):
    """Decode repeatedly-encoded JSON only up to a bounded number of passes.

    Returns a dictionary when decoding succeeds, otherwise None. The original
    registration contents are not logged or included in exception messages.
    """
    if isinstance(value, dict):
        return value
    current = value
    for _ in range(max(0, max_iterations)):
        if not isinstance(current, str):
            return None
        try:
            current = json.loads(current)
        except (json.JSONDecodeError, TypeError, ValueError):
            return None
        if isinstance(current, dict):
            return current
    return None


def sanitize_form_record(record):
    """Return display-safe identifiers and status, never raw form or drive data."""
    if not isinstance(record, dict):
        raise ValueError("The forms response contains an invalid record.")

    # Read all backend fields while deliberately excluding personal payload,
    # source link, and user identifier from the display model.
    form_id = record.get("id_pk")
    event_id = record.get("event_fk")
    _user_fk = record.get("user_fk")
    decoded_data = decode_form_data(record.get("data"))
    _drive_url = record.get("drive_url")

    if decoded_data is None:
        status = "Needs review · invalid or unavailable data"
    elif not _drive_url:
        status = "Needs review · source link unavailable"
    else:
        status = "Ready for review"

    return {"id_pk": form_id, "event_fk": event_id, "status": status}


async def fetch_form_summaries():
    """Read GET /forms and immediately reduce records to safe summaries.

    Call only after the backend enforces authenticated administrator access.
    """
    try:
        records = await request_json("GET", f"{API_BASE_URL.rstrip('/')}/forms")
        if not isinstance(records, list):
            raise ValueError("The forms endpoint returned an unexpected response.")
        return [sanitize_form_record(record) for record in records]
    except Exception:
        logger.exception("Unable to retrieve or sanitize the forms response")
        raise
