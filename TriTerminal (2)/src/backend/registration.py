"""Participant search and attendance operations for the existing REST API."""

import os

import httpx2 as httpx

from backend.http_client import request_json
from backend.participant import Participant

BASE_URL = os.getenv("API_BASE_URL")


async def _get_participants() -> list[Participant]:
    if not BASE_URL:
        raise ValueError("API_BASE_URL is not configured.")
    records = await request_json("GET", f"{BASE_URL.rstrip('/')}/participants")
    return [
        Participant(
            id_pk=record["id_pk"],
            event_fk=record["event_fk"],
            name=record["name"],
            email=record["email"],
            phone=record.get("phone"),
            user_fk=record.get("user_fk"),
            room_fk=record.get("room_fk"),
            checkin=record.get("checkin"),
            checkout=record.get("checkout"),
            extra_info=record.get("extra_info"),
        )
        for record in records
    ]


async def search_by_name(name: str) -> list[Participant]:
    query = name.strip().casefold()
    if not query:
        return []
    matches = [p for p in await _get_participants() if query in p.name.casefold()]
    return sorted(matches, key=lambda p: p.name.casefold())


async def search_by_email(email: str) -> list[Participant]:
    query = email.strip().casefold()
    if not query:
        return []
    matches = [p for p in await _get_participants() if query in p.email.casefold()]
    return sorted(matches, key=lambda p: p.email.casefold())


async def check_in(participant: Participant) -> bool:
    if participant.id_pk is None:
        raise ValueError("Participant ID is required.")
    try:
        await participant.refresh()
        if participant.checkin is not None:
            raise ValueError("Participant has already checked in.")
        await participant.mark_checkin()
        return True
    except httpx.HTTPError:
        return False


async def check_out(participant: Participant) -> bool:
    if participant.id_pk is None:
        raise ValueError("Participant ID is required.")
    try:
        await participant.refresh()
        if participant.checkin is None:
            raise ValueError("Participant must check in first.")
        if participant.checkout is not None:
            raise ValueError("Participant has already checked out.")
        await participant.mark_checkout()
        return True
    except httpx.HTTPError:
        return False
