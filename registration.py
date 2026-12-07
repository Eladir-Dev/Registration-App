"""
======================General descriptions======================
Creation Date: 03/dec/2026
File: registration.py
Created by: Bryan Rivera Rivera
Contributors:
    - Bryan Rivera Rivera
-----------------------------------------------------------------
Description:
This script handles participant registration and attendance.

It provides functions to search for participants by name
or email and register their check-in and check-out.

Search functions retrieve participant records from the
backend and return sorted lists of Participant objects.
======================Modification Info==========================
Last modification date: 06/dec/2026
Last modified by: Bryan Rivera Rivera
-----------------------------------------------------------------
Last modifications:
    * Added a default localhost API URL.
    * Normalized the API base URL.
    * Simplified participant endpoint construction.
================================================================
"""

# ==================== Imports ==================== #

import os
import requests
from participant import Participant


# ==================== Configuration ==================== #

# Retrieve the backend URL from the environment.
# Default to localhost if no URL is configured.
BASE_URL = (
    os.getenv("API_BASE_URL") or "http://localhost:8000"
).rstrip("/")

# Shared HTTP session for connection pooling.
_session = requests.Session()


# ==================== Search Functions ==================== #

def _get_participants():
    """
    Retrieves participant records from the backend and
    converts them into Participant objects.

    :return: List of Participant objects.
    :raises requests.exceptions.RequestException:
        If the HTTP request fails.
    """

    # Construct the participant API endpoint.
    url = f"{BASE_URL}/participants"

    # Retrieve participant records from the backend.
    response = _session.get(url, timeout=120)
    response.raise_for_status()

    records = response.json()

    participants = []

    # Convert each record into a Participant object.
    for record in records:

        participant = Participant(
            id_pk=record["id_pk"],
            event_fk=record["event_fk"],
            name=record["name"],
            email=record["email"],
            phone=record.get("phone"),
            user_fk=record.get("user_fk"),
            room_fk=record.get("room_fk"),
            checkin=record.get("checkin"),
            checkout=record.get("checkout"),
            extra_info=record.get("extra_info")
        )

        participants.append(participant)

    return participants


def search_by_name(name: str) -> list[Participant]:
    """
    Searches for participants whose names contain
    the provided search string.

    The search is case-insensitive and supports
    partial matches.

    :param name: Participant name or partial name.
    :return: List of matching Participant objects,
             sorted alphabetically by name.
    """

    name = name.strip().casefold()

    # Return an empty list if no search term is provided.
    if not name:
        return []

    participants = _get_participants()

    results = []

    # Find participants matching the search string.
    for participant in participants:

        if name in participant.name.casefold():
            results.append(participant)

    # Sort matching participants alphabetically by name.
    results.sort(
        key=lambda participant: participant.name.casefold()
    )

    return results


def search_by_email(email: str) -> list[Participant]:
    """
    Searches for participants whose email addresses
    contain the provided search string.

    The search is case-insensitive and supports
    partial matches.

    :param email: Participant email or partial email.
    :return: List of matching Participant objects,
             sorted alphabetically by email.
    """

    email = email.strip().casefold()

    # Return an empty list if no search term is provided.
    if not email:
        return []

    participants = _get_participants()

    results = []

    # Find participants matching the search string.
    for participant in participants:

        if email in participant.email.casefold():
            results.append(participant)

    # Sort matching participants alphabetically by email.
    results.sort(
        key=lambda participant: participant.email.casefold()
    )

    return results


# ==================== Attendance Functions ==================== #

def check_in(participant: Participant) -> bool:
    """
    Registers the arrival of an existing participant.

    Uses the mark_checkin method implemented in
    the Participant class.

    :param participant: Participant object.
    :return: True if the check-in is successful.
             False if the HTTP request fails.
    :raises ValueError: If the participant has no ID
                        or has already checked in.
    """

    if participant.id_pk is None:
        raise ValueError("Participant ID is required.")

    try:

        # Retrieve the latest participant information.
        participant.refresh()

        if participant.checkin is not None:
            raise ValueError(
                "Participant has already checked in."
            )

        # Register participant arrival.
        participant.mark_checkin()

        return True

    except requests.exceptions.RequestException:
        return False


def check_out(participant: Participant) -> bool:
    """
    Registers the departure of an existing participant.

    Uses the mark_checkout method implemented in
    the Participant class.

    :param participant: Participant object.
    :return: True if the check-out is successful.
             False if the HTTP request fails.
    :raises ValueError: If the participant has no ID,
                        has not checked in, or has
                        already checked out.
    """

    if participant.id_pk is None:
        raise ValueError("Participant ID is required.")

    try:

        # Retrieve the latest participant information.
        participant.refresh()

        if participant.checkin is None:
            raise ValueError(
                "Participant must check in first."
            )

        if participant.checkout is not None:
            raise ValueError(
                "Participant has already checked out."
            )

        # Register participant departure.
        participant.mark_checkout()

        return True

    except requests.exceptions.RequestException:
        return False
