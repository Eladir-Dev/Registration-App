"""Read-only event queries for screens that browse backend events."""

import datetime

from backend import API_BASE_URL
from backend.http_client import request_json


def _parse_timestamp(value, field_name):
    """Return an ISO timestamp's date and time, or empty values for null fields."""
    if value is None or value == "":
        return None, None
    try:
        timestamp = datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError) as error:
        raise ValueError(f"Invalid {field_name} timestamp: {value!r}") from error
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=datetime.timezone.utc)
    timestamp = timestamp.astimezone()
    return timestamp.strftime("%Y-%m-%d"), timestamp.strftime("%I:%M %p")


def _join_values(first, second):
    values = [str(value) for value in (first, second) if value]
    return " – ".join(values) if values else None


def map_event_record(record: dict) -> dict:
    """Map one backend event, omitting absent values rather than inventing them."""
    if not isinstance(record, dict):
        raise ValueError("The events response contains an invalid record.")

    start_date, start_time = _parse_timestamp(record.get("start_time"), "start_time")
    end_date, end_time = _parse_timestamp(record.get("end_time"), "end_time")
    name = record.get("name")
    if not isinstance(name, str) or not name.strip():
        name = "Unnamed Event"

    return {
        "id": record.get("id_pk"),
        "name": name,
        "date": start_date,
        "end_date": end_date,
        "time": _join_values(start_time, end_time),
        "location": record.get("location"),
    }


async def fetch_events(user_fk: int | str) -> list[dict]:
    """Fetch only events owned by the supplied backend user ID."""
    if user_fk is None:
        raise ValueError("A user ID is required to fetch events.")

    url = f"{API_BASE_URL.rstrip('/')}/events"
    records = await request_json("GET", url)
    if not isinstance(records, list):
        raise ValueError("The events endpoint returned an unexpected response.")
    if any(not isinstance(record, dict) for record in records):
        raise ValueError("The events response contains an invalid record.")

    owner_id = str(user_fk)
    return [
        map_event_record(record)
        for record in records
        if str(record.get("user_fk")) == owner_id
    ]


async def create_event(
    user_fk: int,
    name: str,
    start_time: str,
    end_time: str | None,
    created_date: str,
    location: str | None = None,
) -> dict:
    """Create an event linked to the supplied backend user ID."""
    payload = {
        "user_fk": user_fk,
        "name": name,
        "start_time": start_time,
        "end_time": end_time,
        "created_date": created_date,
        "location": location,
    }
    record = await request_json(
        "POST",
        f"{API_BASE_URL.rstrip('/')}/events",
        json=payload,
    )
    if not isinstance(record, dict) or record.get("id_pk") is None:
        raise RuntimeError(
            "The backend did not return a created event record with an ID. "
            "The create request may have succeeded; reconcile it before retrying."
        )
    return record
