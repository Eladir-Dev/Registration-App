"""
======================General descriptions======================
Creation Date: 25/nov/2026
File: room.py
Created by: Bryan Rivera Rivera
Contributors:
    - Bryan Rivera Rivera
-----------------------------------------------------------------
Description:
This script contains the Room class and its methods to
interface with the backend application for the room table.

The class provides functionality to create, retrieve, update,
and delete room records through HTTP requests. Each room is
associated with an area through its foreign key.
======================Modification Info==========================
Last modification date: 06/dec/2026
Last modified by: Bryan Rivera Rivera
-----------------------------------------------------------------
Last modifications:
    * Removed automatic save from the constructor.
    * Added an explicit create() class method.
    * Added backend JSON response validation.
    * Added primary key validation after POST requests.
    * Cleared the primary key after successful deletion.
    * Updated local JSON data after deletion.
================================================================
"""

# ==================== Imports ==================== #

import os
import requests
from rich.console import Console


# ==================== Room Class ==================== #

class Room:
    """
    Represents a room within an event area.

    This class manages room information and communicates
    with the backend API to perform CRUD operations.

    Attributes:
        id_pk: Primary key of the room.
        area_fk: Foreign key of the associated area.
        type: Type of room.
        description: Additional information about the room.
        url: Backend API endpoint for room management.
        json: Dictionary representation of the room data.
    """

    # Class-level session shares the TCP connection pool
    # across all Room instances.
    _session = requests.Session()

    @classmethod
    def get_all(cls):
        """Retrieve all room records from the backend."""
        base_url = os.getenv(
            "API_BASE_URL",
            "http://localhost:8000"
        ).rstrip("/")
        url = f"{base_url}/rooms"
        response = cls._session.get(url, timeout=120)
        response.raise_for_status()
        records = response.json()
        if not isinstance(records, list):
            raise ValueError("The rooms endpoint did not return a list.")
        return records

    def __init__(self, area_fk, room_type,
                 description=None, id_pk=None):
        """
        Initializes a Room object without sending an HTTP
        request to the backend.

        :param area_fk: ID of the associated area.
        :param room_type: Type of room.
        :param description: Optional room description.
        :param id_pk: Primary key of an existing room.
        """

        # Initialize room attributes according to the ERD.
        self.id_pk = id_pk
        self.area_fk = area_fk
        self.type = room_type
        self.description = description

        # Retrieve the backend URL from the environment.
        # Default to localhost if no URL is configured.
        base_url = os.getenv(
            "API_BASE_URL",
            "http://localhost:8000"
        ).rstrip("/")

        # Backend endpoint for room management.
        self.url = f"{base_url}/rooms"

        # Generate the dictionary representation.
        self.json = self.to_json()

    @classmethod
    def create(cls, area_fk, room_type, description=None):
        """
        Creates a new room and saves it to the backend.

        :param area_fk: ID of the associated area.
        :param room_type: Type of room.
        :param description: Optional room description.
        :return: Newly created Room object.
        """

        # Initialize the room without sending a request.
        room = cls(
            area_fk=area_fk,
            room_type=room_type,
            description=description
        )

        # Explicitly save the new room to the backend.
        room.save()

        return room

    def __str__(self):
        """
        Returns a formatted string representation of
        the room information using the Rich library.

        :return: Formatted room data as a string.
        """

        console = Console(color_system="truecolor")

        # Capture the formatted JSON output instead of
        # printing it directly to the console.
        with console.capture() as capture:
            console.print_json(data=self.to_json())

        return capture.get()

    def to_json(self):
        """
        Converts the room attributes into a dictionary
        that can be serialized as JSON when communicating
        with the backend API.

        :return: Dictionary containing the room data.
        """

        return {
            "id_pk": self.id_pk,
            "area_fk": self.area_fk,
            "type": self.type,
            "description": self.description
        }

    def refresh(self):
        """
        Retrieves the latest room information from the
        backend and updates the local object attributes.

        Uses an HTTP GET request to retrieve the record
        associated with the room's primary key.

        :return: Updated room record from the backend.
        :raises ValueError: If the primary key is missing.
        :raises requests.exceptions.RequestException:
            If the HTTP request fails.
        """

        # A room must have an ID before it can be retrieved.
        if self.id_pk is None:
            raise ValueError(
                "Cannot refresh a room without an ID."
            )

        # Request the room record from the backend.
        response = self._session.get(
            f"{self.url}/{self.id_pk}",
            timeout=120
        )

        # Raise an exception if the HTTP request fails.
        response.raise_for_status()

        # Convert the response into a Python dictionary.
        record = response.json()

        # Update local attributes with the backend data.
        self.area_fk = record.get("area_fk")
        self.type = record.get("type")
        self.description = record.get("description")

        # Update the local dictionary representation.
        self.json = self.to_json()

        return record

    def save(self):
        """
        Saves the room information to the backend.

        If id_pk is None, an HTTP POST request is used
        to create a new room record.

        If id_pk already exists, an HTTP PUT request is
        used to update the corresponding room record.

        :return: Room record returned by the backend.
        :raises ValueError: If required attributes are
                            missing or invalid, or if the
                            backend response is invalid.
        :raises requests.exceptions.RequestException:
            If the HTTP request fails.
        """

        # Validate that the room has an associated area.
        if self.area_fk is None:
            raise ValueError("area_fk is required.")

        # Validate that the room type is a non-empty string.
        if not isinstance(self.type, str) or not self.type.strip():
            raise ValueError("Room type is required.")

        # Remove unnecessary leading and trailing spaces.
        self.type = self.type.strip()

        # Update the dictionary before sending the request.
        self.json = self.to_json()

        if self.id_pk is None:

            # Create a new room record using POST.
            response = self._session.post(
                self.url,
                json=self.json,
                timeout=120
            )

        else:

            # Update an existing room record using PUT.
            response = self._session.put(
                f"{self.url}/{self.id_pk}",
                json=self.json,
                timeout=120
            )

        # Verify that the request was successful.
        response.raise_for_status()

        # Allow successful updates with no response body.
        if self.id_pk is not None and response.status_code == 204:
            self.json = self.to_json()
            return self.json

        # Retrieve and validate the backend JSON response.
        try:
            record = response.json()

        except ValueError as exc:
            raise ValueError(
                "Backend returned an invalid JSON response."
            ) from exc

        # Verify that the response contains a valid record.
        if not isinstance(record, dict):
            raise ValueError(
                "Backend did not return a valid room record."
            )

        # Validate and store the primary key generated
        # by the backend when creating a new room.
        if self.id_pk is None:

            room_id = record.get("id_pk")

            if room_id is None:
                raise ValueError(
                    "Backend response is missing the room ID."
                )

            self.id_pk = room_id

        # Synchronize the local dictionary representation.
        self.json = self.to_json()

        return record

    def delete(self):
        """
        Deletes the room record from the backend using
        its primary key.

        An HTTP DELETE request is sent to the endpoint
        corresponding to the specified room.

        The backend is responsible for enforcing foreign
        key constraints and handling participants that
        may still be assigned to the room.

        After successful deletion, the local primary key
        is cleared and the JSON representation is updated.

        :return: True if the deletion is successful.
        :raises ValueError: If the primary key is missing.
        :raises requests.exceptions.RequestException:
            If the HTTP request fails.
        """

        # A room must have an ID before it can be deleted.
        if self.id_pk is None:
            raise ValueError(
                "Cannot delete a room without an ID."
            )

        # Send the deletion request to the backend.
        response = self._session.delete(
            f"{self.url}/{self.id_pk}",
            timeout=120
        )

        # Verify that the deletion was successful.
        response.raise_for_status()

        # Clear the primary key after successful deletion.
        self.id_pk = None

        # Update the local dictionary representation.
        self.json = self.to_json()

        return True
